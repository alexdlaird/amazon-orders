# SPDX-License-Identifier: MIT

import csv
import io
import os
import re
from unittest.mock import patch

from amazonauth.util import select_one
from bs4 import BeautifulSoup

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.order import Order
from amazonorders.exception import AmazonOrdersEntityError
from amazonorders.orders import AmazonOrders
from amazonorders.output import OutputFormatter
from tests.unittestcase import UnitTestCase


class TestOrder(UnitTestCase):
    def test_skip_items_and_shipments(self):
        # GIVEN
        html = self.given_resource("orders", "order-history-2018-0.html")
        history = AmazonOrders.parse_orders(html, self.test_config)[3]
        tag = self.given_order_details_tag()
        details = Order(tag, self.test_config, full_details=True)
        self.assertTrue(history.items)
        self.assertTrue(history.shipments)
        self.assertNotIn("items_and_shipments_skipped", history.to_dict())

        # WHEN
        config = AmazonOrdersConfig(data={"skip_items_and_shipments": True})
        with patch.object(Order, "_parse_items") as items, patch.object(Order, "_parse_shipments") as shipments:
            summary = AmazonOrders.parse_orders(html, config)[3]
            direct = Order(tag, config, full_details=True)
            cloned = Order(tag, config, full_details=True, clone=summary)

        # THEN
        items.assert_not_called()
        shipments.assert_not_called()
        for original, result in [(history, summary), (details, direct)]:
            self.assertEqual(dict(original.to_dict(), items=[], shipments=[], items_and_shipments_skipped=True),
                             result.to_dict())
            self.assertEqual(original.parse_failures, result.parse_failures)
        self.assertIs(summary.recipient, cloned.recipient)
        self.assertEqual(history.grand_total, cloned.grand_total)
        self.assertEqual(details.payment_method_last_4, cloned.payment_method_last_4)
        self.assertIn("Items and shipments skipped", OutputFormatter(config).order_text(cloned))

    def test_clone_uses_current_items_and_shipments_setting(self):
        # GIVEN
        tag = self.given_order_details_tag()
        original = Order(tag, self.test_config, full_details=True)
        config = AmazonOrdersConfig(data={"skip_items_and_shipments": True})

        # WHEN
        skipped = Order(tag, config, clone=original)
        restored = Order(tag, self.test_config, full_details=True, clone=skipped)

        # THEN
        self.assertEqual([], skipped.items)
        self.assertEqual([], skipped.shipments)
        self.assertTrue(original.items)
        self.assertEqual(original.to_dict(), restored.to_dict())

    def test_skipped_items_and_shipments_in_mixed_csv(self):
        # GIVEN
        tag = self.given_order_details_tag()
        original = Order(tag, self.test_config, full_details=True)
        skipped = Order(tag, AmazonOrdersConfig(data={"skip_items_and_shipments": True}), full_details=True)

        # WHEN
        output = OutputFormatter(self.test_config).format([original, skipped], "csv")
        first, second = csv.DictReader(io.StringIO(output))

        # THEN
        self.assertEqual("", first["items_and_shipments_skipped"])
        self.assertEqual("True", second["items_and_shipments_skipped"])
        self.assertEqual("0", second["items_count"])
        self.assertEqual("0", second["shipments_count"])

    def test_order_currency_stripped(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-currency-stripped-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.subtotal, 1111.99)
        self.assertEqual(order.shipping_total, 2222.99)
        self.assertEqual(order.total_before_tax, 3333.99)
        self.assertEqual(order.estimated_tax, 4444.99)
        self.assertIsNone(order.refund_total)
        self.assertIsNone(order.subscription_discount)
        self.assertEqual(order.grand_total, 7777.99)

    def test_order_chargesummary_layout_grand_total_row_selected_by_label(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-old-summary-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
        tag = select_one(parsed, self.test_config.selectors.ORDER_DETAILS_ENTITY_SELECTOR)

        # WHEN
        order = Order(tag, self.test_config, full_details=True)

        # THEN
        self.assertEqual(45.50, order.grand_total)
        self.assertEqual(42.00, order.subtotal)
        self.assertEqual(42.00, order.total_before_tax)

    def test_order_promotion_applied(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-promotion-applied-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.promotion_applied, -0.05)

    def test_order_subscriptions_and_reward_points(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-subscriptions-and-reward-points-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.subscription_discount, -0.78)
        self.assertEqual(order.reward_points, -5.98)

    def test_order_subscription_frequency(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-114-8722141-6545058.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(-2.17, order.subscription_discount)
        self.assertEqual(["Every 6 months"], [item.subscription_frequency for item in order.items])

    def test_order_regex_label_skips_rows_containing_it_in_a_longer_label(self):
        # GIVEN
        self.test_config.selectors.FIELD_ORDER_TOTAL_BEFORE_TAX_LABELS = [re.compile(r"\btotal")]
        parsed = self.given_order_subscriptions_and_reward_points()

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(117.85, order.total_before_tax)

    def test_order_coupon_savings(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-coupon-savings.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.coupon_savings, -3.89)

    def test_order_free_shipping(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-111-6778632-7354601.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.free_shipping, -2.99)

    def test_order_coupon_savings_multiple(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-coupon-savings-multiple.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.coupon_savings, -1.29)

    def test_order_amazon_discount(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-amazon-discount-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.amazon_discount, -1.62)

    def test_order_gift_wrap(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-gift-wrap-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.gift_wrap, 3.99)

    def test_order_multibuy_discount(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-multibuy-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.multibuy_discount, -3.74)

    def test_order_gift_card(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-gift-card-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual(order.gift_card, -2.37)

    def test_order_payment_method_last_4_preserves_leading_zeros(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-amazon-discount-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read().replace("ending in 1234", "ending in 0123"),
                                   self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertEqual("0123", order.payment_method_last_4)

    def test_order_payment_method_last_4_none_when_absent(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-amazon-discount-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read().replace("ending in 1234", ""),
                                   self.test_config.bs4_parser)

        # WHEN
        order = Order(parsed, self.test_config, full_details=True)

        # THEN
        self.assertIsNone(order.payment_method_last_4)

    def test_order_missing_grand_total_raises_exception_by_default(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-missing-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN / THEN
        with self.assertRaises(AmazonOrdersEntityError) as context:
            Order(parsed, self.test_config, full_details=True)

        self.assertIn("Order.grand_total of Order", str(context.exception))
        self.assertIn("warn_on_missing_required_field=True", str(context.exception))

    def test_order_missing_grand_total_logs_warning_when_configured(self):
        # GIVEN
        config = AmazonOrdersConfig(data={
            "output_dir": self.test_output_dir,
            "cookie_jar_path": self.test_cookie_jar_path,
            "warn_on_missing_required_field": True
        })
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-missing-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), config.bs4_parser)

        # WHEN
        with patch("amazonorders.entity.order.logger") as mock_logger:
            order = Order(parsed, config, full_details=True)

        # THEN
        self.assertIsNone(order.grand_total)
        mock_logger.warning.assert_called_once()
        self.assertIn("Order.grand_total of Order", mock_logger.warning.call_args[0][0])

    def test_order_recipient_from_popover_inline_content(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-recipient-popover-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
        tag = select_one(parsed, self.test_config.selectors.ORDER_DETAILS_ENTITY_SELECTOR)

        # WHEN
        order = Order(tag, self.test_config, full_details=True)

        # THEN
        self.assertEqual("Alex Laird", order.recipient.name)
        self.assertIn("555 My Road", order.recipient.address)
        self.assertIn("Chicago, IL 60007", order.recipient.address)

    def test_order_recipient_parent_not_found_raises_exception_by_default(self):
        # GIVEN
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-old-summary-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)

        # WHEN / THEN
        with self.assertRaises(AmazonOrdersEntityError) as context:
            Order(parsed, self.test_config, full_details=True)

        self.assertIn("Order.recipient could not be parsed", str(context.exception))
        self.assertIn("warn_on_missing_required_field=True", str(context.exception))

    def test_order_recipient_parent_not_found_logs_warning_when_configured(self):
        # GIVEN
        config = AmazonOrdersConfig(data={
            "output_dir": self.test_output_dir,
            "cookie_jar_path": self.test_cookie_jar_path,
            "warn_on_missing_required_field": True
        })
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-old-summary-grand-total-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), config.bs4_parser)

        # WHEN
        with patch("amazonorders.entity.order.logger") as mock_logger:
            order = Order(parsed, config, full_details=True)

        # THEN
        self.assertIsNone(order.recipient)
        mock_logger.warning.assert_called_once()
        self.assertIn("Order.recipient could not be parsed", mock_logger.warning.call_args[0][0])

    def test_clone_keeps_the_parse_failures_of_the_fields_it_supplies(self):
        # GIVEN
        def _parse_grand_total(order):
            raise ValueError("unexpected markup")

        history_order = self.given_history_order(_parse_grand_total)

        # WHEN
        order = Order(self.given_order_details_tag(), self.test_config, full_details=True, clone=history_order)

        # THEN
        self.assertIsNone(order.grand_total)
        self.assertEqual(["grand_total"], order.parse_failures)
        self.assertIsNot(history_order.parse_failures, order.parse_failures)

    def test_clone_parse_failure_cleared_when_the_details_page_parses_it(self):
        # GIVEN
        def _parse_payment_method_last_4(order):
            raise ValueError("unexpected markup")

        history_order = self.given_history_order(_parse_payment_method_last_4)

        # WHEN
        order = Order(self.given_order_details_tag(), self.test_config, full_details=True, clone=history_order)

        # THEN
        self.assertEqual(["payment_method_last_4"], history_order.parse_failures)
        self.assertIsNotNone(order.payment_method_last_4)
        self.assertEqual([], order.parse_failures)

    def given_history_order(self, failing_parse_function):
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-history-2018-0.html"), "r",
                  encoding="utf-8") as f:
            with patch.object(Order, failing_parse_function.__name__, failing_parse_function):
                with self.assertLogs("amazonorders.entity.parsable", level="WARNING"):
                    return AmazonOrders.parse_orders(f.read(), self.test_config)[3]

    def given_order_details_tag(self):
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-details-112-0399923-3070642.html"), "r",
                  encoding="utf-8") as f:
            parsed = BeautifulSoup(f.read(), self.test_config.bs4_parser)
        return select_one(parsed, self.test_config.selectors.ORDER_DETAILS_ENTITY_SELECTOR)

    def given_order_subscriptions_and_reward_points(self):
        with open(os.path.join(self.RESOURCES_DIR, "orders", "order-subscriptions-and-reward-points-snippet.html"),
                  "r",
                  encoding="utf-8") as f:
            return BeautifulSoup(f.read(), self.test_config.bs4_parser)
