# SPDX-License-Identifier: MIT

from types import SimpleNamespace
from unittest.mock import Mock, call
from urllib.parse import parse_qs, urlsplit

import responses
from bs4 import BeautifulSoup

from amazonorders.exception import AmazonOrdersError
from amazonorders.orders import AmazonOrders
from amazonorders.session import AmazonSession
from tests.unittestcase import UnitTestCase

LINK = "/spr/returns/prep?orderId=example&rmaId=r&itemId=i&contractId=c"
PRODUCT = '<a href="/review/create?asins=B000000001">Review</a>'
CARD = "<span>$12.34 to your Visa ending in 0012</span>"
BALANCE = "<span>$12.34 to your Amazon Balance</span>"


class TestRefundStatus(UnitTestCase):
    def setUp(self):
        super().setUp()
        self.session = Mock(is_authenticated=True, debug=False)
        self.client = AmazonOrders(self.session, config=self.test_config)
        self.order = SimpleNamespace(order_number="example", full_details=True,
                                     items=[SimpleNamespace(asin="B000000001")])
        self.links(LINK)
        response = self.session.get.return_value
        response.response.status_code = 200
        response.parsed = BeautifulSoup(PRODUCT + CARD, "html.parser")

    def links(self, *urls):
        html = "".join(f'<a href="{url}">View return/refund status</a>' for url in urls)
        self.order.parsed = BeautifulSoup(html, "html.parser")

    def parse(self, html):
        return AmazonOrders.parse_refund_status(html, self.test_config, self.order)

    def test_explicit_card_and_product(self):
        status = self.parse(PRODUCT + CARD * 2)
        self.assertEqual({"asin": "B000000001", "amount": 12.34, "destination": "card",
                          "payment_method_last_4": "0012"}, status.to_dict())
        self.assertNotIn("0012", repr(status))
        self.session.get.assert_not_called()

    @responses.activate
    def test_multiple_returns_with_separate_refund_destinations(self):
        # Pair independent, anonymized status snippets with the two links for this offline test.
        session = AmazonSession(config=self.test_config)
        session.is_authenticated = True
        client = AmazonOrders(session)
        html = self.given_resource("orders", "order-multiple-returns-snippet.html")
        self.order.parsed = BeautifulSoup(html, self.test_config.bs4_parser)
        self.order.items.append(SimpleNamespace(asin="B000000002"))
        for index, destination in enumerate(("card", "balance"), start=1):
            url = (f"https://www.amazon.com/spr/returns/prep?orderId=example&contractId=contract{index}"
                   f"&rmaId=return{index}&itemId=item{index}")
            body = self.given_resource("orders", f"refund-status-{destination}-snippet.html")
            responses.add(responses.GET, url, body=body)

        card, balance = client.get_refund_statuses(self.order)

        self.assertEqual(2, len(responses.calls))
        self.assertEqual({"asin": "B000000001", "amount": 12.34, "destination": "card",
                          "payment_method_last_4": "0012"}, card.to_dict())
        self.assertEqual({"asin": "B000000002", "amount": 23.45, "destination": "amazon_balance",
                          "payment_method_last_4": None}, balance.to_dict())

    def test_balance_and_unrelated_product(self):
        status = self.parse(PRODUCT.replace("001", "002") + BALANCE)
        self.assertEqual({"amount": 12.34, "destination": "amazon_balance"}, status.to_dict(exclude_none=True))

    def test_no_guesses_for_split_unknown_or_ambiguous_data(self):
        for html in (CARD + BALANCE, CARD + CARD.replace("Visa", "Other"), CARD.replace("12.34", "12.3"),
                     "<span>Payment method Visa ending in 0012</span>", PRODUCT + PRODUCT.replace("001", "002")):
            with self.subTest(html=html):
                self.assertEqual({}, self.parse(html).to_dict(exclude_none=True))

    def test_one_request_per_item_even_for_equal_amounts(self):
        self.links(LINK, LINK + "&ref=other", LINK.replace("itemId=i", "itemId=j"))
        statuses = self.client.get_refund_statuses(self.order)
        self.assertEqual([12.34, 12.34], [status.amount for status in statuses])
        self.assertEqual(2, self.session.get.call_count)
        self.session.get.assert_any_call("https://www.amazon.com" + LINK, allow_redirects=False)
        self.assertEqual(2, self.session.check_response.call_count)

    def test_contract_links_from_order_without_item_ids(self):
        html = self.given_resource("orders", "order-subscriptions-and-reward-points-snippet.html")
        order = self.client.parse_order(html, self.test_config)
        selectors = self.test_config.selectors
        links = [tag for tag in order.parsed.select(selectors.REFUND_STATUS_LINK_SELECTOR)
                 if tag.get_text(strip=True) == selectors.REFUND_STATUS_LINK_TEXT]
        queries = [parse_qs(urlsplit(link["href"]).query, keep_blank_values=True) for link in links]
        self.assertEqual(2, len(queries))
        self.assertTrue(all("itemId" not in query for query in queries))
        self.assertTrue(any(query.get("rmaId") == [""] for query in queries))

        statuses = self.client.get_refund_statuses(order)

        self.assertEqual(2, len(statuses))
        self.assertEqual([call("https://www.amazon.com" + link["href"], allow_redirects=False) for link in links],
                         self.session.get.call_args_list)

    def test_contract_links_deduplicate_without_collapsing_items_or_returns(self):
        contract = LINK.replace("&itemId=i", "")
        other_return = contract.replace("rmaId=r", "rmaId=s")
        self.links(contract, contract + "&ref=other", LINK, other_return)

        self.client.get_refund_statuses(self.order)

        self.assertEqual([call("https://www.amazon.com" + url, allow_redirects=False)
                          for url in (contract, LINK, other_return)], self.session.get.call_args_list)

    def test_no_status_links_or_incomplete_order(self):
        self.order.parsed.a.string = "Return or replace items"
        self.assertEqual([], self.client.get_refund_statuses(self.order))
        self.order.full_details = False
        with self.assertRaises(AmazonOrdersError):
            self.client.get_refund_statuses(self.order)
        self.session.get.assert_not_called()

    def test_reject_all_links_before_first_request(self):
        for url in ("//example.org" + LINK, "http://www.amazon.com" + LINK, "https://user@www.amazon.com" + LINK,
                    "https://www.amazon.com:444" + LINK, LINK.replace("prep", "cart"), LINK + "&orderId=example",
                    LINK.replace("example", "different"), LINK.replace("itemId=i", "itemId="), LINK + "&itemId=j",
                    LINK.replace("&itemId=i", "").replace("contractId=c", "contractId="),
                    LINK.replace("&contractId=c", ""), LINK.replace("&itemId=i", "") + "&rmaId=",
                    LINK.replace("&rmaId=r", ""), LINK + "&contractId=c", LINK + "&rmaId=r"):
            with self.subTest(url=url):
                self.links(LINK, url)
                with self.assertRaises(AmazonOrdersError):
                    self.client.get_refund_statuses(self.order)
        self.session.get.assert_not_called()

    def test_return_id_can_be_blank(self):
        self.links(LINK.replace("rmaId=r", "rmaId="))
        self.assertEqual(1, len(self.client.get_refund_statuses(self.order)))

    def test_authentication_and_redirect(self):
        self.session.is_authenticated = False
        with self.assertRaises(AmazonOrdersError):
            self.client.get_refund_statuses(self.order)
        self.session.get.assert_not_called()
        self.session.is_authenticated = True
        self.session.get.return_value.response.status_code = 302
        with self.assertRaises(AmazonOrdersError):
            self.client.get_refund_statuses(self.order)
        self.session.get.assert_called_once()

    @responses.activate
    def test_full_order_with_status_page(self):
        session = AmazonSession(config=self.test_config)
        session.is_authenticated = True
        client = AmazonOrders(session)
        html = self.given_resource("orders", "order-details-112-2961628-4757846.html")
        order = client.parse_order(html, self.test_config)
        self.assertEqual(0, len(responses.calls))
        url = LINK.replace("example", order.order_number)
        # Older orders use the same caption for a returns cart. Never open that route.
        with self.assertRaises(AmazonOrdersError):
            client.get_refund_statuses(order)
        self.assertEqual(0, len(responses.calls))
        order.parsed.select_one('a[href*="/spr/returns/cart"]')["href"] = url
        responses.add(responses.GET, "https://www.amazon.com" + url,
                      body=PRODUCT.replace("B000000001", order.items[0].asin) + BALANCE)
        before = order.to_dict()
        status, = client.get_refund_statuses(order)
        self.assertEqual(order.items[0].asin, status.asin)
        self.assertEqual("amazon_balance", status.destination)
        self.assertEqual(before, order.to_dict())
        self.assertEqual(1, len(responses.calls))

    def test_response_failure_never_returns_partial_batch(self):
        self.links(LINK, LINK.replace("itemId=i", "itemId=j"))
        self.session.check_response.side_effect = [None, AmazonOrdersError("Unavailable")]
        with self.assertRaises(AmazonOrdersError):
            self.client.get_refund_statuses(self.order)
