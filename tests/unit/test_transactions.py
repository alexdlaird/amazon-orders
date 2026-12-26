# SPDX-License-Identifier: MIT

import datetime
import json
import os
from unittest.mock import patch

import responses
from bs4 import BeautifulSoup
from responses.matchers import header_matcher, json_params_matcher
from responses.registries import OrderedRegistry

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.transaction import Transaction
from amazonorders.exception import AmazonOrdersAuthRedirectError, AmazonOrdersEntityError, AmazonOrdersError
from amazonorders.session import AmazonSession
from amazonorders.transactions import AmazonTransactions, TransactionsPage
from tests.unittestcase import UnitTestCase


class TestTransactions(UnitTestCase):
    def setUp(self):
        super().setUp()

        self.amazon_session = AmazonSession("some-username@gmail.com",
                                            "some-password",
                                            config=self.test_config)

        self.amazon_transactions = AmazonTransactions(self.amazon_session)

    def test_get_transactions_unauthenticated(self):
        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions()

        self.assertEqual("Call AmazonSession.login() to authenticate first.", str(cm.exception))

    @responses.activate
    def test_get_transactions_session_expires(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        auth_redirect_response = self.given_authenticated_url_renders_login(method=responses.POST)
        signout_response = self.given_logout_response_success()

        # WHEN
        with self.assertRaises(AmazonOrdersAuthRedirectError) as cm:
            self.amazon_transactions.get_transactions(keep_paging=False)

        self.assertIn("Amazon redirected to login.", str(cm.exception))
        self.assertTrue(self.amazon_session.is_authenticated)
        self.assertEqual(1, auth_redirect_response.call_count)
        self.assertEqual(0, signout_response.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2024, 10, 11)
        days = 1
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(1, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.completed_date, datetime.date(2024, 10, 11))
        self.assertEqual(transaction.payment_method, "Visa ****1234")
        self.assertEqual(transaction.payment_method_last_4, "1234")
        self.assertEqual(transaction.grand_total, -45.19)
        self.assertFalse(transaction.is_refund)
        self.assertEqual(transaction.order_number, "123-4567890-1234567")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.ca/gp/css/summary/edit.html?orderID=123-4567890-1234567")
        self.assertEqual(transaction.seller, "AMZN Mktp CA")
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_get_transactions_by_order_id(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        order_id = "123-4567890-1234567"
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}?transactionTag={order_id}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(order_id=order_id, keep_paging=False)

        # THEN
        self.assertEqual(2, len(transactions))
        self.assertEqual(order_id, transactions[0].order_number)
        self.assertEqual(1, resp.call_count)
        self.assertIn(f"transactionTag={order_id}", resp.calls[0].request.url)

    def test_parse_transactions(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            html = f.read()

        # WHEN
        transactions = AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertEqual(2, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.payment_method, "Visa ****1234")
        self.assertEqual(transaction.payment_method_last_4, "1234")
        self.assertEqual(transaction.grand_total, -45.19)
        self.assertEqual(transaction.order_number, "123-4567890-1234567")
        self.assertEqual(transaction.seller, "AMZN Mktp CA")

    def test_parse_transactions_unparseable_date_raises(self):
        # GIVEN
        html = self.given_transactions_html_with_unparseable_date()

        # WHEN
        with self.assertRaises(AmazonOrdersEntityError) as cm:
            AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertIn("Transaction.completed_date (\"Not a date\") could not be parsed", str(cm.exception))
        self.assertIn("warn_on_missing_required_field=True", str(cm.exception))

    def test_parse_transactions_unparseable_date_logs_warning_when_configured(self):
        # GIVEN
        html = self.given_transactions_html_with_unparseable_date()
        config = AmazonOrdersConfig(data={
            "output_dir": self.test_output_dir,
            "cookie_jar_path": self.test_cookie_jar_path,
            "warn_on_missing_required_field": True
        })

        # WHEN
        with self.assertLogs("amazonorders.transactions", level="WARNING") as cm:
            transactions = AmazonTransactions.parse_transactions(html, config)

        # THEN
        self.assertEqual(1, len(transactions))
        self.assertEqual(datetime.date(2024, 10, 9), transactions[0].completed_date)
        self.assertIn("Transaction.completed_date (\"Not a date\") could not be parsed", cm.output[0])

    def test_parse_transactions_digital_order(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-digital-order.html"), "r",
                  encoding="utf-8") as f:
            html = f.read()

        # WHEN
        transactions = AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertEqual(2, len(transactions))
        digital, physical = transactions
        self.assertEqual(datetime.date(2026, 9, 15), digital.completed_date)
        self.assertEqual(-7.46, digital.grand_total)
        self.assertEqual("D01-1234567-1234567", digital.order_number)
        self.assertEqual("https://www.amazon.com/gp/css/order-details?orderID=D01-1234567-1234567",
                         digital.order_details_link)
        self.assertIsNone(digital.seller)
        self.assertEqual("111-1234567-1234567", physical.order_number)
        self.assertEqual("AMZN Mktp US", physical.seller)

    def test_parse_transactions_order_text_without_order_number(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-digital-order.html"), "r",
                  encoding="utf-8") as f:
            html = f.read().replace("Order #D01-1234567-1234567", "Order #pending")

        # WHEN
        with self.assertLogs("amazonorders.entity.transaction", level="WARNING") as logs:
            transactions = AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertEqual(2, len(transactions))
        self.assertIsNone(transactions[0].order_number)
        self.assertEqual("111-1234567-1234567", transactions[1].order_number)
        self.assertEqual(1, len(logs.records))
        self.assertIn("not an Order number: 'Order #pending'", logs.output[0])

    def test_parse_transactions_zero_transactions(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-zero-transactions.html"),
                  "r", encoding="utf-8") as f:
            html = f.read()

        # WHEN
        transactions = AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertEqual([], transactions)

    def test_parse_transactions_embedded_data(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-nextjs.html"), "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        transactions, next_page_data = TransactionsPage(self.test_config).parse_page(parsed)

        # THEN
        self.assertEqual(20, len(transactions))
        self.assertEqual(self.given_embedded_next_page_data(), next_page_data)
        transaction = transactions[0]
        self.assertEqual(datetime.date(2026, 3, 16), transaction.completed_date)
        self.assertEqual("Visa Card ****7986", transaction.payment_method)
        self.assertEqual("7986", transaction.payment_method_last_4)
        self.assertEqual(-45.68, transaction.grand_total)
        self.assertEqual("112-2951294-1503648", transaction.order_number)
        self.assertEqual("AMZN Mktp US", transaction.seller)
        self.assertEqual(4, len([t for t in transactions if t.is_refund]))
        self.assertIsNone(transactions[13].seller)

    @responses.activate
    def test_get_transactions_embedded_data_next_page(self):
        # GIVEN
        next_page_data = self.given_embedded_next_page_data()
        responses.add(responses.POST, self.test_config.constants.TRANSACTION_DATA_URL,
                      body=self.given_embedded_next_page_body(), status=200,
                      match=[json_params_matcher({"type": "GetTransactions",
                                                  "locale": "en_US",
                                                  "exclusiveStartKey": "REDACTED",
                                                  "widgetName": "ViewTransactions"}),
                             header_matcher({"x-amzn-upx-token": "REDACTED",
                                             "Accept": "application/json"})])

        # WHEN
        transactions, next_page_data = TransactionsPage(self.test_config).get_page(
            self.amazon_session, self.test_config.constants.TRANSACTION_HISTORY_URL, next_page_data)

        # THEN
        self.assertEqual(20, len(transactions))
        self.assertEqual(self.given_embedded_next_page_data(), next_page_data)
        self.assertEqual(datetime.date(2026, 2, 14), transactions[0].completed_date)

    @responses.activate
    def test_get_transactions_embedded_data_last_page(self):
        # GIVEN
        body = json.loads(self.given_embedded_next_page_body())
        del body["displayResponse"]["lastEvaluatedKey"]
        responses.add(responses.POST, self.test_config.constants.TRANSACTION_DATA_URL, json=body, status=200)

        # WHEN
        transactions, next_page_data = TransactionsPage(self.test_config).get_page(
            self.amazon_session, self.test_config.constants.TRANSACTION_HISTORY_URL,
            self.given_embedded_next_page_data())

        # THEN
        self.assertEqual(20, len(transactions))
        self.assertIsNone(next_page_data)

    def test_parse_transactions_unparseable(self):
        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            AmazonTransactions.parse_transactions("<html></html>", self.test_config)

        # THEN
        self.assertIn("Could not parse Transaction history", str(cm.exception))

    @responses.activate
    def test_get_transactions_page_errors_with_meta(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        resp = responses.add(
            responses.POST,
            f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
            status=503,
        )
        next_page_data = {"some": "meta"}

        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions_page(cursor={"next_page_data": next_page_data, "min_date": None,
                                                                   "order_id": None})

        # THEN
        self.assertEqual(1, resp.call_count)
        self.assertEqual(cm.exception.meta, next_page_data)

    @responses.activate
    def test_get_transactions_invalid_page(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "500.html"), "r", encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions(keep_paging=False)

        # THEN
        self.assertEqual(1, resp.call_count)
        self.assertIn("Could not parse Transaction history.", str(cm.exception))

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_refunded_empty_order_link(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 2, 28)
        days = 30
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-refunded.html"),
                  "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(19, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.completed_date, datetime.date(2025, 2, 28))
        self.assertEqual(transaction.payment_method, "WELLS FARGO BANK NATIONAL ASSOCIATION ***863")
        self.assertEqual(transaction.payment_method_last_4, "863")
        self.assertEqual(transaction.grand_total, 55.96)
        self.assertTrue(transaction.is_refund)
        self.assertEqual(transaction.order_number, "0000000019080621061")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/your-account/order-details?orderID=0000000019080621061")
        self.assertIsNone(transaction.seller)
        self.assertEqual(1, resp.call_count)

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_paginated(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        resp1, resp2 = self.given_two_transaction_pages_exist()

        # WHEN
        transactions = self.amazon_transactions.get_transactions()

        # THEN
        self.assertEqual(40, len(transactions))
        self.assertEqual(1, resp1.call_count)
        self.assertEqual(1, resp2.call_count)

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_page_limit_stops_at_page_boundary(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        resp1, resp2 = self.given_two_transaction_pages_exist()

        # WHEN
        page = self.amazon_transactions.get_transactions_page(limit=5)

        # THEN
        self.assertEqual(20, len(page.items))
        self.assertTrue(page.has_more)
        self.assertEqual("2024-05-27", page.cursor["min_date"])
        self.assertIsNone(page.cursor["order_id"])
        self.assertIsNotNone(page.cursor["next_page_data"])
        self.assertEqual(1, resp1.call_count)
        self.assertEqual(0, resp2.call_count)

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_page_cursor_is_json_safe_and_resumes(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        _, resp2 = self.given_two_transaction_pages_exist()
        first_page = self.amazon_transactions.get_transactions_page(limit=5)
        cursor = json.loads(json.dumps(first_page.cursor))

        # WHEN
        page = self.amazon_transactions.get_transactions_page(cursor=cursor)

        # THEN
        self.assertEqual(20, len(page.items))
        self.assertFalse(page.has_more)
        self.assertIsNone(page.cursor)
        self.assertEqual(1, resp2.call_count)

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_page_without_limit_fetches_every_page(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        self.given_two_transaction_pages_exist()

        # WHEN
        page = self.amazon_transactions.get_transactions_page()

        # THEN
        self.assertEqual(40, len(page.items))
        self.assertIsNone(page.cursor)

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_reports_progress_per_page(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        self.given_two_transaction_pages_exist()
        counts = []

        # WHEN
        self.amazon_transactions.get_transactions(progress=counts.append)

        # THEN
        self.assertEqual([20, 40], counts)

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_page_reports_progress_per_batch(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        self.amazon_session.is_authenticated = True
        self.given_two_transaction_pages_exist()
        counts = []

        # WHEN
        self.amazon_transactions.get_transactions_page(limit=5, progress=counts.append)

        # THEN
        self.assertEqual([20], counts)

    def test_get_transactions_page_unauthenticated(self):
        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            self.amazon_transactions.get_transactions_page()

        # THEN
        self.assertEqual("Call AmazonSession.login() to authenticate first.", str(cm.exception))

    @responses.activate(registry=OrderedRegistry)
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_with_custom_transactions_page(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 5, 27)
        config = AmazonOrdersConfig(data={
            "output_dir": self.test_output_dir,
            "cookie_jar_path": self.test_cookie_jar_path,
            "transactions_page_class": "tests.unit.test_transactions.TokenPagedTransactionsPage"
        })
        amazon_session = AmazonSession("some-username@gmail.com", "some-password", config=config)
        amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-with-next-page.html"),
                  "r",
                  encoding="utf-8") as f:
            first_page_resp = responses.add(responses.POST, config.constants.TRANSACTION_HISTORY_URL, body=f.read())
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-in-progress.html"),
                  "r",
                  encoding="utf-8") as f:
            api_resp = responses.add(responses.POST,
                                     f"{config.constants.BASE_URL}{TokenPagedTransactionsPage.API_ROUTE}",
                                     body=f.read(),
                                     match=[json_params_matcher({"token": "the-token"})])

        # WHEN
        transactions = AmazonTransactions(amazon_session).get_transactions()

        # THEN
        self.assertEqual(40, len(transactions))
        self.assertEqual(1, first_page_resp.call_count)
        self.assertEqual(1, api_resp.call_count)

    def test_parse_transactions_with_custom_transactions_page(self):
        # GIVEN
        self.test_config.transactions_page_cls = TokenPagedTransactionsPage
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-with-next-page.html"), "r",
                  encoding="utf-8") as f:
            html = f.read()

        # WHEN
        with patch.object(TokenPagedTransactionsPage, "parse_page", autospec=True,
                          side_effect=TokenPagedTransactionsPage.parse_page) as parse_page:
            transactions = AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertEqual(20, len(transactions))
        self.assertEqual(1, parse_page.call_count)

    def test_parse_transactions_with_custom_transaction_class(self):
        # GIVEN
        self.test_config.transaction_cls = CustomTransaction
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            html = f.read()

        # WHEN
        transactions = AmazonTransactions.parse_transactions(html, self.test_config)

        # THEN
        self.assertEqual(2, len(transactions))
        self.assertTrue(all(isinstance(transaction, CustomTransaction) for transaction in transactions))

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_with_pending(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 2, 13)
        days = 30
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-in-progress.html"),
                  "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(20, len(transactions))
        transaction = transactions[0]
        self.assertEqual(transaction.completed_date, datetime.date(2025, 2, 12))
        self.assertEqual(transaction.payment_method, "Prime Visa ****1111")
        self.assertEqual(transaction.payment_method_last_4, "1111")
        self.assertEqual(transaction.grand_total, -26.29)
        self.assertFalse(transaction.is_refund)
        self.assertEqual(transaction.order_number, "234-8832881-7100260")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/css/summary/edit.html?orderID=234-8832881-7100260")
        self.assertEqual(transaction.seller, "AMZN Mktp US")
        transaction = transactions[1]
        self.assertEqual(transaction.completed_date, datetime.date(2025, 2, 7))
        self.assertEqual(transaction.payment_method, "Prime Visa ****1111")
        self.assertEqual(transaction.payment_method_last_4, "1111")
        self.assertEqual(transaction.grand_total, 43.94)
        self.assertTrue(transaction.is_refund)
        self.assertEqual(transaction.order_number, "234-3017692-4601031")
        self.assertEqual(transaction.order_details_link,
                         "https://www.amazon.com/gp/css/summary/edit.html?orderID=234-3017692-4601031")
        self.assertEqual(transaction.seller, "AMZN Mktp US")
        self.assertEqual(1, resp.call_count)

    @responses.activate
    @patch("amazonorders.transactions.datetime", wraps=datetime)
    def test_get_transactions_grand_total_blank(self, mock_today):
        # GIVEN
        mock_today.date.today.return_value = datetime.date(2025, 2, 19)
        days = 30
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-grand-total-blank.html"),
                  "r",
                  encoding="utf-8") as f:
            resp = responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(days=days, keep_paging=False)

        # THEN
        self.assertEqual(19, len(transactions))
        self.assertEqual(1, resp.call_count)

    @responses.activate
    def test_get_transactions_zero_transactions(self):
        # GIVEN
        self.amazon_session.is_authenticated = True
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-zero-transactions.html"),
                  "r",
                  encoding="utf-8") as f:
            responses.add(
                responses.POST,
                f"{self.test_config.constants.TRANSACTION_HISTORY_URL}",
                body=f.read(),
                status=200,
            )

        # WHEN
        transactions = self.amazon_transactions.get_transactions(keep_paging=False)

        # THEN
        self.assertEqual(0, len(transactions))

    def test_parse_transaction_form_tag(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transaction-form-tag.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
            form_tag = parsed.select_one("form")

        # WHEN
        transactions, next_page_data = TransactionsPage(self.test_config)._parse_transaction_form_tag(form_tag)

        # THEN
        self.assertEqual(len(transactions), 2)
        self.assertEqual(
            next_page_data,
            {
                "ppw-widgetState": "the-ppw-widgetState",
                "ie": "UTF-8",
                'ppw-widgetEvent:DefaultNextPageNavigationEvent:{"nextPageKey":"key"}': "",
            },
        )

    def test_multi_order_nextjs_transaction_preserves_all_order_numbers(self):
        # GIVEN
        page = TransactionsPage(self.test_config)
        base_url = "https://www.amazon.com/gp/css/summary/edit.html?orderID="
        transaction_list = [
            {
                "formattedAmount": "-€40.00",
                "formattedDate": "Apr 14, 2026",
                "orderData": [
                    {
                        "orderDisplayString": "Order #100-0000001-0000001",
                        "orderDetailsUrl": f"{base_url}100-0000001-0000001",
                    },
                    {
                        "orderDisplayString": "Order #100-0000001-0000002",
                        "orderDetailsUrl": f"{base_url}100-0000001-0000002",
                    },
                    {
                        "orderDisplayString": "Order #100-0000001-0000003",
                        "orderDetailsUrl": f"{base_url}100-0000001-0000003",
                    },
                ],
                "statementDescriptor": "Order #100-0000001-0000002",
                "paymentMethodDisplayStringData": {
                    "paymentMethodName": "Mastercard/EuroCard",
                    "paymentMethodNumber": {"prefix": "••••", "lastDigits": "1111"},
                },
            }
        ]

        # WHEN
        transactions = page._parse_transaction_list(transaction_list)

        # THEN
        self.assertEqual(1, len(transactions))
        transaction = transactions[0]
        self.assertEqual("100-0000001-0000001", transaction.order_number)
        self.assertEqual(["100-0000001-0000001", "100-0000001-0000002", "100-0000001-0000003"],
                         transaction.order_numbers)
        self.assertIsNone(transaction.seller)

    def test_nextjs_transaction_parses_last_4_from_payment_method_name(self):
        # GIVEN
        page = TransactionsPage(self.test_config)
        transaction_list = [
            {
                "formattedAmount": "-$40.00",
                "formattedDate": "Dec 22, 2026",
                "orderData": [{"orderDisplayString": "Order #100-0000001-0000001"}],
                "paymentMethodDisplayStringData": {"paymentMethodName": "Visa •••• 1111"},
            }
        ]

        # WHEN
        transactions = page._parse_transaction_list(transaction_list)

        # THEN
        self.assertEqual(1, len(transactions))
        self.assertEqual("Visa •••• 1111", transactions[0].payment_method)
        self.assertEqual("1111", transactions[0].payment_method_last_4)

    def test_multi_order_html_transaction_parses_all_order_numbers_and_ignores_order_in_seller(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            html = f.read().replace("AMZN Mktp CA", "Order #100-0000001-0000002", 1)

        # WHEN
        transactions = self.amazon_transactions.parse_transactions(html, self.test_config)

        # THEN
        transaction = transactions[0]
        self.assertEqual(["123-4567890-1234567", "100-0000001-0000002"], transaction.order_numbers)
        self.assertEqual("123-4567890-1234567", transaction.order_number)
        self.assertIsNone(transaction.seller)

    def test_from_fields_order_number_only(self):
        # GIVEN
        order_number = "100-0000001-0000001"

        # WHEN
        transaction = Transaction.from_fields(self.test_config, datetime.date(2026, 4, 14), -20.0,
                                              order_number=order_number)

        # THEN
        self.assertEqual("100-0000001-0000001", transaction.order_number)
        self.assertEqual(["100-0000001-0000001"], transaction.order_numbers)

    def test_from_fields_order_numbers(self):
        # GIVEN
        order_numbers = ["100-0000001-0000001", "100-0000001-0000002"]

        # WHEN
        transaction = Transaction.from_fields(self.test_config, datetime.date(2026, 4, 14), -40.0,
                                              order_numbers=order_numbers)

        # THEN
        self.assertEqual("100-0000001-0000001", transaction.order_number)
        self.assertEqual(["100-0000001-0000001", "100-0000001-0000002"], transaction.order_numbers)

    def given_two_transaction_pages_exist(self):
        responses_added = []
        for html_file in ["transactions-with-next-page.html", "transactions-in-progress.html"]:
            with open(os.path.join(self.RESOURCES_DIR, "transactions", html_file), "r", encoding="utf-8") as f:
                responses_added.append(responses.add(responses.POST,
                                                     self.test_config.constants.TRANSACTION_HISTORY_URL,
                                                     body=f.read(),
                                                     status=200))
        return responses_added

    def given_embedded_next_page_data(self):
        return {"exclusiveStartKey": "REDACTED", "token": "REDACTED", "locale": "en_US",
                "widgetName": "ViewTransactions"}

    def given_embedded_next_page_body(self):
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "transactions-nextjs-next-page.json"), "r",
                  encoding="utf-8") as f:
            return f.read()

    def given_transactions_html_with_unparseable_date(self):
        with open(os.path.join(self.RESOURCES_DIR, "transactions", "get-transactions-snippet.html"), "r",
                  encoding="utf-8") as f:
            return f.read().replace("<span>October 11, 2024</span>", "<span>Not a date</span>")


class TokenPagedTransactionsPage(TransactionsPage):
    API_ROUTE = "/api/transactions"

    def get_page(self, amazon_session, url, next_page_data=None):
        if next_page_data and "token" in next_page_data:
            page_response = amazon_session.post(f"{self.config.constants.BASE_URL}{self.API_ROUTE}",
                                                json=next_page_data)
            amazon_session.check_response(page_response, meta=next_page_data)
            return self.parse_page(page_response.parsed)

        return super().get_page(amazon_session, url, next_page_data)

    def parse_page(self, parsed):
        transactions, next_page_data = super().parse_page(parsed)
        return transactions, {"token": "the-token"} if next_page_data else None


class CustomTransaction(Transaction):
    pass
