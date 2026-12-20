# SPDX-License-Identifier: MIT

import csv
import io
import json
import logging
from typing import TYPE_CHECKING, Any, Dict, List, Sequence

import yaml

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.family_member import FamilyMember
from amazonorders.entity.gift_card_activity import GiftCardActivity
from amazonorders.entity.invoice import Invoice
from amazonorders.entity.order import Order
from amazonorders.entity.order_search_result import OrderSearchResult
from amazonorders.entity.parsable import Parsable
from amazonorders.entity.prime_payment import PrimePayment
from amazonorders.entity.transaction import Transaction
from amazonorders.exception import AmazonOrdersError

if TYPE_CHECKING:  # pragma: no cover
    from amazonorders.gift_cards import GiftCards

logger = logging.getLogger(__name__)


class OutputFormatter:
    """
    A class that renders entities for output. Extend and override with ``output_class`` in the config:

    .. code-block:: python

        from amazonorders.conf import AmazonOrdersConfig

        config = AmazonOrdersConfig(data={"output_class": "my_module.MyOutputFormatter"})

    ``json``, ``yaml``, and ``csv`` are built from
    :func:`~amazonorders.entity.parsable.Parsable.to_dict`, so any
    :class:`~amazonorders.entity.parsable.Parsable` can be rendered in them, nested entities included.
    ``text`` is rendered by this class's per-entity methods, falling back to the entity's own ``__str__``.

    ``csv`` renders one row per entity, since a spreadsheet cannot nest: a nested entity becomes
    ``parent_child`` columns (e.g. ``recipient_name``), and a list becomes a ``<field>_count`` column
    alongside its values joined by :attr:`CSV_LIST_DELIMITER`. Columns are the union of the fields
    present, so an empty result has no columns and renders as an empty document, where ``json`` and
    ``yaml`` render as an empty list.
    """

    TEXT_FORMAT = "text"
    JSON_FORMAT = "json"
    YAML_FORMAT = "yaml"
    CSV_FORMAT = "csv"
    DUMP_FORMATS = [JSON_FORMAT, YAML_FORMAT]
    #: The formats accepted by the CLI's ``--output`` option.
    OUTPUT_FORMATS = [TEXT_FORMAT] + DUMP_FORMATS + [CSV_FORMAT]
    #: Joins a list's values within a single CSV column.
    CSV_LIST_DELIMITER = "; "
    #: Fields tried, in order, to summarize a nested entity in a CSV column.
    CSV_SUMMARY_FIELDS = ["title", "name"]

    def __init__(self,
                 config: AmazonOrdersConfig) -> None:
        #: The config to use.
        self.config: AmazonOrdersConfig = config

    def format(self,
               entities: Sequence[Parsable],
               output_format: str) -> str:
        """
        Render the given entities in the given format.

        :param entities: The entities to render.
        :param output_format: One of :attr:`OUTPUT_FORMATS`.
        :return: The rendered output.
        :raises AmazonOrdersError: If the format isn't one of :attr:`OUTPUT_FORMATS`.
        """
        if output_format not in self.OUTPUT_FORMATS:
            raise AmazonOrdersError(f"\"{output_format}\" isn't an output format. Supported formats: "
                                    f"{', '.join(self.OUTPUT_FORMATS)}.")

        if output_format == self.TEXT_FORMAT:
            return "\n".join(f"{self.text(entity)}\n" for entity in entities)

        serialized = [entity.to_dict() for entity in entities]
        if output_format in self.DUMP_FORMATS:
            return self._dump(serialized, output_format)

        return self._csv(serialized)

    def format_gift_cards(self,
                          gift_cards: "GiftCards",
                          output_format: str) -> str:
        """
        Render the Gift Card balance and activity in the given format. ``csv`` renders one row per GiftCardActivity,
        without the balance, since a spreadsheet cannot nest.

        :param gift_cards: The Gift Cards to render.
        :param output_format: One of :attr:`OUTPUT_FORMATS`.
        :return: The rendered output.
        :raises AmazonOrdersError: If the format isn't one of :attr:`OUTPUT_FORMATS`.
        """
        if output_format == self.TEXT_FORMAT:
            balance = "" if gift_cards.balance is None else self.config.constants.format_currency(gift_cards.balance)
            return f"Gift Card Balance: {balance}\n\n{self.format(gift_cards.items, output_format)}"
        elif output_format in self.DUMP_FORMATS:
            return self._dump(gift_cards.to_dict(), output_format)

        return self.format(gift_cards.items, output_format)

    def text(self,
             entity: Parsable) -> str:
        """
        Render a single entity as human-readable text.

        :param entity: The entity to render.
        :return: The entity as text.
        """
        if isinstance(entity, Order):
            return self.order_text(entity)
        elif isinstance(entity, Transaction):
            return self.transaction_text(entity)
        elif isinstance(entity, GiftCardActivity):
            return self.gift_card_activity_text(entity)
        elif isinstance(entity, Invoice):
            return self.invoice_text(entity)
        elif isinstance(entity, FamilyMember):
            return self.family_member_text(entity)
        elif isinstance(entity, PrimePayment):
            return self.prime_payment_text(entity)
        elif isinstance(entity, OrderSearchResult):
            return self.order_search_result_text(entity)

        return str(entity)

    def order_text(self,
                   order: Order) -> str:
        """
        Render an Order as human-readable text.

        :param order: The Order to render.
        :return: The Order as text.
        """
        order_str = """-----------------------------------------------------------------------
Order #{order_number}
-----------------------------------------------------------------------""".format(
            order_number=order.order_number)

        order_str += f"\n  Shipments: {order.shipments}"
        order_str += f"\n  Order Details Link: {order.order_details_link}"
        if order.grand_total is not None:
            order_str += f"\n  Grand Total: {self.config.constants.format_currency(order.grand_total)}"
        order_str += f"\n  Order Placed Date: {order.order_placed_date}"
        if order.recipient:
            order_str += f"\n  {order.recipient}"
        else:
            order_str += "\n  Recipient: None"

        if order.payment_method:
            order_str += f"\n  Payment Method: {order.payment_method}"
        if order.payment_method_last_4:
            order_str += f"\n  Payment Method Last 4: {order.payment_method_last_4}"
        if order.subtotal:
            order_str += f"\n  Subtotal: {self.config.constants.format_currency(order.subtotal)}"
        if order.shipping_total:
            order_str += f"\n  Shipping Total: {self.config.constants.format_currency(order.shipping_total)}"
        if order.free_shipping:
            order_str += f"\n  Free Shipping: {self.config.constants.format_currency(order.free_shipping)}"
        if order.subscription_discount:
            order_str += ("\n  Subscription Discount: "
                          f"{self.config.constants.format_currency(order.subscription_discount)}")
        if order.total_before_tax:
            order_str += f"\n  Total Before Tax: {self.config.constants.format_currency(order.total_before_tax)}"
        if order.estimated_tax:
            order_str += f"\n  Estimated Tax: {self.config.constants.format_currency(order.estimated_tax)}"
        for refund in order.refunds:
            amount = self.config.constants.format_currency(refund.amount)
            order_str += f"\n  Refund completed {refund.completed_date}: {amount}"
        if order.refund_total:
            order_str += f"\n  Refund Total: {self.config.constants.format_currency(order.refund_total)}"

        order_str += "\n-----------------------------------------------------------------------"

        return order_str

    def transaction_text(self,
                         transaction: Transaction) -> str:
        """
        Render a Transaction as human-readable text.

        :param transaction: The Transaction to render.
        :return: The Transaction as text.
        """
        transaction_str = f"Transaction: {transaction.completed_date}"
        transaction_str += f"\n  Order #{transaction.order_number}"
        if transaction.grand_total is not None:
            transaction_str += f"\n  Grand Total: {self.config.constants.format_currency(transaction.grand_total)}"
        transaction_str += f"\n  Order Details Link: {transaction.order_details_link}"

        return transaction_str

    def gift_card_activity_text(self,
                                activity: GiftCardActivity) -> str:
        """
        Render a GiftCardActivity as human-readable text.

        :param activity: The GiftCardActivity to render.
        :return: The GiftCardActivity as text.
        """
        activity_str = f"Gift Card Activity: {activity.activity_date}"
        activity_str += f"\n  Description: {activity.description}"
        if activity.amount is not None:
            activity_str += f"\n  Amount: {self.config.constants.format_currency(activity.amount)}"
        if activity.closing_balance is not None:
            activity_str += f"\n  Closing Balance: {self.config.constants.format_currency(activity.closing_balance)}"
        if activity.order_number:
            activity_str += f"\n  Order #{activity.order_number}"

        return activity_str

    def invoice_text(self,
                     invoice: Invoice) -> str:
        """
        Render an Invoice as human-readable text.

        :param invoice: The Invoice to render.
        :return: The Invoice as text.
        """
        invoice_str = f"Invoice: {invoice.name}"
        invoice_str += f"\n  Order #{invoice.order_number}"
        invoice_str += f"\n  Format: {invoice.format}"
        if invoice.is_credit_note:
            invoice_str += "\n  Credit Note: True"
        invoice_str += f"\n  Link: {invoice.link}"

        return invoice_str

    def family_member_text(self,
                           family_member: FamilyMember) -> str:
        """
        Render a FamilyMember as human-readable text.

        :param family_member: The FamilyMember to render.
        :return: The FamilyMember as text.
        """
        family_member_str = f"Family Member: {family_member.name}"
        family_member_str += f"\n  ID: {family_member.id}"

        return family_member_str

    def prime_payment_text(self,
                           payment: PrimePayment) -> str:
        """
        Render a PrimePayment as human-readable text.

        :param payment: The PrimePayment to render.
        :return: The PrimePayment as text.
        """
        payment_str = f"Prime Payment: {payment.payment_date}"
        if payment.order_number:
            payment_str += f"\n  Order #{payment.order_number}"
        if payment.grand_total is not None:
            payment_str += f"\n  Grand Total: {self.config.constants.format_currency(payment.grand_total)}"
        if payment.order_details_link:
            payment_str += f"\n  Order Details Link: {payment.order_details_link}"
        if payment.receipt_link:
            payment_str += f"\n  Receipt Link: {payment.receipt_link}"

        return payment_str

    def order_search_result_text(self,
                                 result: OrderSearchResult) -> str:
        """
        Render an OrderSearchResult as human-readable text.

        :param result: The OrderSearchResult to render.
        :return: The OrderSearchResult as text.
        """
        item = result.item
        result_str = f"Order #{result.order_number}: {item.title}"
        result_str += f"\n  Order Placed Date: {result.order_placed_date}"
        if item.quantity:
            result_str += f"\n  Quantity: {item.quantity}"
        if item.link:
            result_str += f"\n  Link: {item.link}"
        if result.order_details_link:
            result_str += f"\n  Order Details Link: {result.order_details_link}"

        return result_str

    def _dump(self,
              serialized: Any,
              output_format: str) -> str:
        if output_format == self.JSON_FORMAT:
            return f"{json.dumps(serialized, indent=2)}\n"

        return yaml.safe_dump(serialized, sort_keys=False, allow_unicode=True, default_flow_style=False)

    def _csv(self,
             entities: List[Dict[str, Any]]) -> str:
        if not entities:
            return ""

        rows = [self._flatten_for_csv(entity) for entity in entities]
        columns: List[str] = []
        for row in rows:
            columns += [column for column in row if column not in columns]

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

        return output.getvalue()

    def _flatten_for_csv(self,
                         entity: Dict[str, Any]) -> Dict[str, Any]:
        row: Dict[str, Any] = {}
        for field, value in entity.items():
            if isinstance(value, dict):
                for nested_field, nested_value in self._flatten_for_csv(value).items():
                    row[f"{field}_{nested_field}"] = nested_value
            elif isinstance(value, list):
                row[f"{field}_count"] = len(value)
                if field == "refunds" and all(isinstance(item, dict) and "completed_date" in item
                                              and isinstance(item.get("amount"), (int, float)) for item in value):
                    row[field] = self.CSV_LIST_DELIMITER.join(
                        f"{refund['completed_date']} {self.config.constants.format_currency(refund['amount'])}"
                        for refund in value)
                else:
                    row[field] = self.CSV_LIST_DELIMITER.join(self._csv_summary(item) for item in value)
            elif isinstance(value, str):
                row[field] = self._single_line(value)
            else:
                row[field] = value

        return row

    def _csv_summary(self,
                     item: Any) -> str:
        if isinstance(item, dict):
            for field in self.CSV_SUMMARY_FIELDS:
                if item.get(field):
                    return self._single_line(str(item[field]))

            return ""

        return self._single_line(str(item))

    def _single_line(self,
                     value: str) -> str:
        return " ".join(value.split())
