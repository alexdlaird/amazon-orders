# SPDX-License-Identifier: MIT

import csv
import io
import json
from copy import copy, deepcopy
from datetime import date

import yaml
from amazonauth.util import select_one
from bs4 import BeautifulSoup

from amazonorders.entity.order import Order
from amazonorders.orders import AmazonOrders
from amazonorders.output import OutputFormatter
from tests.unittestcase import UnitTestCase


class TestRefund(UnitTestCase):
    def test_completed_refund_excludes_charge_and_subtotal_rows(self):
        # GIVEN
        html = self.given_resource("orders", "order-details-112-2961628-4757846.html")

        # WHEN
        order = AmazonOrders.parse_order(html, self.test_config)

        # THEN
        self.assertEqual(76.11, order.refund_total)
        self.assertEqual(1, len(order.refunds))
        self.assertEqual(date(2020, 11, 2), order.refunds[0].completed_date)
        self.assertEqual(76.11, order.refunds[0].amount)
        self.assertEqual([{"completed_date": "2020-11-02", "amount": 76.11}], order.to_dict()["refunds"])
        self.assertEqual("Return complete", order.shipments[0].delivery_status)

    def test_shipment_headings_and_aggregate_do_not_create_refunds(self):
        # GIVEN
        html = self.given_resource("orders", "order-subscriptions-and-reward-points-snippet.html")

        # WHEN
        order = AmazonOrders.parse_order(html, self.test_config)

        # THEN
        self.assertEqual(42.48, order.refund_total)
        self.assertIn("Refunded", [shipment.delivery_status for shipment in order.shipments])
        self.assertIn("Return complete", [shipment.delivery_status for shipment in order.shipments])
        self.assertEqual([], order.refunds)
        self.assertNotIn("refunds", order.parse_failures)
        self.assertNotIn("Refund completed", OutputFormatter(self.test_config).order_text(order))

    def test_only_details_parse_refunds_including_when_cloned(self):
        # GIVEN
        tag = self.given_details_with_rows("Refund: Completed December 1, 2024 - $1,200.35")

        # WHEN
        summary = Order(tag, self.test_config)
        details = Order(tag, self.test_config, full_details=True, clone=summary)

        # THEN
        self.assertEqual([], summary.refunds)
        self.assertEqual([1200.35], [row.amount for row in details.refunds])

    def test_partial_and_identical_refunds_keep_page_order_around_bad_rows(self):
        # GIVEN
        tag = self.given_details_with_rows(
            "Refund: Completed June 3, 2024 - $4.25",
            "Refund: Completed June 4, 2024 - -$2.00",
            "Refund: Completed June 4, 2024 - €2.00",
            "Refund: Pending June 4, 2024 - $5.00",
            "Refund: Completed June 31, 2024 - $1.00",
            "Refund: Completed June 3, 2024 - $4.25",
            "Refund: Completed June 4, 2024 - $1.00 and $2.00",
            "Refund: Completed June 4, 2024 - $3.00")

        # WHEN
        with self.assertLogs("amazonorders.entity.parsable", level="WARNING") as logs:
            order = Order(tag, self.test_config, full_details=True)

        # THEN
        self.assertTrue(any("Could not parse 4 completed refund" in entry for entry in logs.output))
        self.assertEqual(["refunds"], order.parse_failures)
        self.assertEqual([4.25, 4.25, 3.0], [row.amount for row in order.refunds])
        self.assertEqual(76.11, order.refund_total)

    def test_serialized_refunds_without_parsed_html(self):
        # GIVEN
        html = self.given_resource("orders", "order-details-112-2961628-4757846.html")
        order = AmazonOrders.parse_order(html, self.test_config)
        formatter = OutputFormatter(self.test_config)

        # WHEN
        restored = deepcopy(order)

        # THEN
        self.assertFalse(hasattr(restored, "parsed"))
        expected = [{"completed_date": "2020-11-02", "amount": 76.11}]
        self.assertEqual(expected, restored.to_dict(exclude_none=True)["refunds"])
        self.assertEqual(expected, json.loads(formatter.format([restored], "json"))[0]["refunds"])
        self.assertEqual(expected, yaml.safe_load(formatter.format([restored], "yaml"))[0]["refunds"])

    def test_text_and_csv_preserve_dates_and_amounts(self):
        # GIVEN
        tag = self.given_details_with_rows("Refund: Completed June 3, 2024 - $4.25",
                                           "Refund: Completed June 4, 2024 - $5.55")
        order = Order(tag, self.test_config, full_details=True)
        formatter = OutputFormatter(self.test_config)

        # WHEN
        text = formatter.order_text(order)
        row, = csv.DictReader(io.StringIO(formatter.format([order], "csv")))

        # THEN
        self.assertIn("Refund completed 2024-06-03: $4.25", text)
        self.assertEqual("2", row["refunds_count"])
        self.assertEqual("2024-06-03 $4.25; 2024-06-04 $5.55", row["refunds"])

    def test_csv_keeps_generic_list_format_for_other_refund_shapes(self):
        formatter = OutputFormatter(self.test_config)
        row = formatter._flatten_for_csv({"refunds": [{"title": "Example"}]})
        self.assertEqual("Example", row["refunds"])

    def given_details_with_rows(self, *texts):
        html = self.given_resource("orders", "order-details-112-2961628-4757846.html")
        parsed = BeautifulSoup(html, self.test_config.bs4_parser)
        row = parsed.find(string=lambda value: value and "Refund: Completed" in value).parent.parent
        for text in texts:
            replacement = copy(row)
            replacement.span.string = text
            row.insert_before(replacement)
        row.decompose()
        return select_one(parsed, self.test_config.selectors.ORDER_DETAILS_ENTITY_SELECTOR)
