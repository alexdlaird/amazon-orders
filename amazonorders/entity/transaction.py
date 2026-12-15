# SPDX-License-Identifier: MIT

import logging
import re
from datetime import date
from typing import List, Optional, Type, TypeVar, Union

from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable
from amazonorders.exception import AmazonOrdersEntityError

logger = logging.getLogger(__name__)

TransactionEntity = TypeVar("TransactionEntity", bound="Transaction")


class Transaction(Parsable):
    """
    An Amazon Transaction.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig,
                 completed_date: date) -> None:
        super().__init__(parsed, config)

        #: The Transaction completed date.
        self.completed_date: date = completed_date
        #: The Transaction payment method.
        self.payment_method: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_TRANSACTION_PAYMENT_METHOD_SELECTOR
        )
        #: The Transaction payment method's last digits, parsed from :attr:`payment_method`.
        #: ``None`` if no masked digits.
        self.payment_method_last_4: Optional[str] = self.safe_parse(self._parse_payment_method_last_4)
        #: The Transaction grand total, negative for a charge and positive for a refund.
        self.grand_total: float = self.safe_parse(self._parse_grand_total)
        #: The Transaction was a refund or not.
        self.is_refund: bool = self.grand_total > 0
        #: The Transaction Order number, or ``None`` when the row carries no Order number.
        self.order_number: Optional[str] = self.safe_parse(self._parse_order_number)
        #: All Order numbers covered by this Transaction, in order of appearance.
        self.order_numbers: List[str] = self.safe_parse(self._parse_order_numbers) or []
        #: The Transaction Order details link.
        self.order_details_link: Optional[str] = self.safe_parse(self._parse_order_details_link)
        #: The Transaction seller name, or ``None`` when the row carries none.
        self.seller: Optional[str] = self.safe_parse(self._parse_seller)

    @classmethod
    def from_fields(cls: Type[TransactionEntity],
                    config: AmazonOrdersConfig,
                    completed_date: date,
                    grand_total: float,
                    payment_method: Optional[str] = None,
                    payment_method_last_4: Optional[str] = None,
                    order_number: Optional[str] = None,
                    order_details_link: Optional[str] = None,
                    seller: Optional[str] = None,
                    order_numbers: Optional[List[str]] = None) -> TransactionEntity:
        """
        Build a Transaction from values already read off the page, for an Amazon site that renders its
        Transactions as data rather than HTML (for instance, as embedded JSON). :attr:`is_refund`, and a
        missing :attr:`payment_method_last_4` or :attr:`order_details_link`, are derived the same way as when parsing
        HTML.

        :param config: The config to use.
        :param completed_date: The Transaction completed date.
        :param grand_total: The Transaction grand total.
        :param payment_method: The Transaction payment method, with any masked digits (e.g. ``Visa ****1234``).
        :param payment_method_last_4: The payment method's last digits, if the page gives them separately from
            :attr:`payment_method`.
        :param order_number: The Transaction Order number.
        :param order_details_link: The Transaction Order details link.
        :param seller: The Transaction seller name.
        :return: The Transaction.
        """
        transaction = cls.__new__(cls)
        Parsable.__init__(transaction, None, config)  # type: ignore[arg-type]

        transaction.completed_date = completed_date
        transaction.payment_method = payment_method
        transaction.payment_method_last_4 = payment_method_last_4 or transaction._parse_payment_method_last_4()
        transaction.grand_total = grand_total
        transaction.is_refund = grand_total > 0
        nums: List[str] = []
        for raw_num in (order_numbers or []):
            if raw_num and raw_num not in nums:
                nums.append(raw_num)
        if order_number and order_number not in nums:
            nums.insert(0, order_number)
        transaction.order_numbers = nums
        transaction.order_number = order_number or (nums[0] if nums else None)
        transaction.order_details_link = order_details_link or transaction._order_details_link_fallback()
        transaction.seller = seller

        return transaction

    def __repr__(self) -> str:
        return f"<Transaction {self.completed_date}: \"Order #{self.order_number}, Grand Total: {self.grand_total}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Transaction {self.completed_date}: Order #{self.order_number}, Grand Total: {self.grand_total}"

    def _parse_grand_total(self) -> Union[float, int, None]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_GRAND_TOTAL_SELECTOR)

        value = self.to_currency(value)

        if value is None:  # pragma: no cover
            err_msg = ("Transaction.grand_total could not be parsed, but it's required. "
                       "Check if Amazon changed the HTML")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersEntityError(f"{err_msg} or set warn_on_missing_required_field=True in config.")
            else:
                logger.warning(f"{err_msg}.")

        return value

    def _parse_order_numbers(self) -> List[str]:
        from amazonauth.util import select

        nums: List[str] = [self.order_number] if self.order_number else []
        selectors = [self.config.selectors.FIELD_TRANSACTION_ORDER_NUMBER_SELECTOR]
        seller_sel = self.config.selectors.FIELD_TRANSACTION_SELLER_NAME_SELECTOR
        if seller_sel and seller_sel not in selectors:
            selectors.append(seller_sel)
        for sel in selectors:
            for tag in select(self.parsed, sel):
                parsed_num = self.config.constants.parse_order_number(tag.text.strip())
                if parsed_num and parsed_num not in nums:
                    nums.append(parsed_num)
        return nums

    def _parse_order_number(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_ORDER_NUMBER_SELECTOR)

        if value is None:  # pragma: no cover
            err_msg = ("Transaction.order_number could not be parsed, but it's required. "
                       "Check if Amazon changed the HTML")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersEntityError(f"{err_msg} or set warn_on_missing_required_field=True in config.")
            else:
                logger.warning(f"{err_msg}.")

                return None

        order_number = self.config.constants.parse_order_number(value)
        if not order_number:
            logger.warning(f"Transaction.order_number found but not an Order number: {value!r}. "
                           f"Check if Amazon changed the HTML.")

            return None

        return order_number

    def _parse_seller(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_SELLER_NAME_SELECTOR)

        if value and (
            value == self.order_number
            or value in self.order_numbers
            or self.config.constants.parse_order_number(value)
        ):
            return None

        return value

    def _parse_order_details_link(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_TRANSACTION_ORDER_LINK_SELECTOR, attr_name="href")

        if not value:
            value = self._order_details_link_fallback()

        return value

    def _order_details_link_fallback(self) -> Optional[str]:
        if not self.order_number:
            return None

        constants = self.config.constants
        return f"{constants.ORDER_DETAILS_URL}?{constants.ORDER_ID_QUERY_PARAM}={self.order_number}"

    def _parse_payment_method_last_4(self) -> Optional[str]:
        if not self.payment_method:
            return None

        match = re.search(r"\*+(\d+)$", self.payment_method)

        return match.group(1) if match else None
