# SPDX-License-Identifier: MIT

import datetime
import json
import logging
from typing import Callable, Dict, List, Optional, Tuple, Any

from amazonauth.util import select, select_one
from bs4 import BeautifulSoup, Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.transaction import Transaction
from amazonorders.exception import AmazonOrdersEntityError, AmazonOrdersError
from amazonorders.paging import PagedResults
from amazonorders.session import AmazonSession

logger = logging.getLogger(__name__)


class TransactionsPage:
    """
    Fetches and parses one page of Transaction history. Extend and override with ``transactions_page_class`` in
    the config, for an Amazon site that structures its Transactions page differently (for instance, one that
    renders it from embedded data, or loads further pages from an API):

    .. code-block:: python

        from amazonorders.conf import AmazonOrdersConfig

        config = AmazonOrdersConfig(data={"transactions_page_class": "my_module.MyTransactionsPage"})

    :func:`get_page` is used when fetching Transactions with a session, and :func:`parse_page` when parsing an
    already-fetched page. Each Transaction is built with the
    :class:`~amazonorders.entity.transaction.Transaction` class in use (``transaction_class`` in the config).
    """

    def __init__(self,
                 config: AmazonOrdersConfig) -> None:
        #: The config to use.
        self.config: AmazonOrdersConfig = config

    def get_page(self,
                 amazon_session: AmazonSession,
                 url: str,
                 next_page_data: Optional[Dict[str, Any]] = None) \
            -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        """
        Fetch and parse a page of Transaction history.

        :param amazon_session: The authenticated session to fetch the page with.
        :param url: The Transaction history URL.
        :param next_page_data: The data to request the next page with, as returned for the previous page, or
            ``None`` for the first page.
        :return: The page's Transactions, and the data to request the next page with (``None`` if this is the
            last page).
        """
        if next_page_data and "exclusiveStartKey" in next_page_data:
            return self._get_data_page(amazon_session, next_page_data)

        return self._get_form_page(amazon_session, url, next_page_data)

    def parse_page(self,
                   parsed: Tag) -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        """
        Parse a page of Transaction history.

        :param parsed: The parsed Transaction history page.
        :return: The page's Transactions, and the data to request the next page with (``None`` if this is the
            last page).
        :raises AmazonOrdersError: If the page could not be parsed.
        """
        form_tag = select_one(parsed, self.config.selectors.TRANSACTION_HISTORY_FORM_SELECTOR)

        if not form_tag:
            data_tag = select_one(parsed, self.config.selectors.TRANSACTION_HISTORY_DATA_SELECTOR)
            if data_tag:
                return self._parse_transaction_data_tag(data_tag)

            container_tag = select_one(parsed, self.config.selectors.TRANSACTION_HISTORY_CONTAINER_SELECTOR)
            if container_tag and self.config.selectors.TRANSACTION_HISTORY_EMPTY_TEXT in container_tag.text:
                return [], None

            raise AmazonOrdersError("Could not parse Transaction history. Check if Amazon changed the HTML.")

        return self._parse_transaction_form_tag(form_tag)

    def _parse_transaction_data_tag(self,
                                    data_tag: Tag) -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        try:
            page_props = json.loads(data_tag.string or "")["props"]["pageProps"]
            state = page_props["state"]["transactionResponseState"]
            transaction_list = state["visibleTransactionResponse"]["transactionList"]
            next_page_data = None
            if state.get("hasMore") and state.get("lastEvaluatedPageKey"):
                next_page_data = {
                    "exclusiveStartKey": state["lastEvaluatedPageKey"],
                    "token": page_props["token"],
                    "locale": page_props["request"]["locale"],
                    "widgetName": page_props["request"].get("widgetName",
                                                            self.config.constants.TRANSACTION_DATA_WIDGET_NAME),
                }
        except (KeyError, TypeError, ValueError) as e:
            raise AmazonOrdersError("Could not parse Transaction history. Check if Amazon changed the HTML.") from e

        return self._parse_transaction_list(transaction_list), next_page_data

    def _get_form_page(self,
                       amazon_session: AmazonSession,
                       url: str,
                       next_page_data: Optional[Dict[str, Any]]) -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        page_response = amazon_session.post(url, data=next_page_data)
        amazon_session.check_response(page_response, meta=next_page_data)

        return self.parse_page(page_response.parsed)

    def _get_data_page(self,
                       amazon_session: AmazonSession,
                       next_page_data: Dict[str, Any]) -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        constants = self.config.constants
        page_response = amazon_session.post(
            constants.TRANSACTION_DATA_URL,
            json={
                "type": "GetTransactions",
                "locale": next_page_data["locale"],
                "exclusiveStartKey": next_page_data["exclusiveStartKey"],
                "widgetName": next_page_data["widgetName"],
            },
            headers={
                "Accept": "application/json",
                "Referer": constants.TRANSACTION_HISTORY_URL,
                "x-amzn-upx-token": next_page_data["token"],
            })
        amazon_session.check_response(page_response, meta=next_page_data)

        try:
            display_response = page_response.response.json()["displayResponse"]
            transaction_list = display_response["transactionsList"]
        except (KeyError, TypeError, ValueError) as e:
            raise AmazonOrdersError("Could not parse Transaction history. Check if Amazon changed the HTML.",
                                    meta=next_page_data) from e

        transactions = self._parse_transaction_list(transaction_list)
        last_key = display_response.get("lastEvaluatedKey")

        return transactions, {**next_page_data, "exclusiveStartKey": last_key} if last_key and transactions else None

    def _parse_transaction_list(self,
                                transaction_list: List[Dict[str, Any]]) -> List[Transaction]:
        config = self.config
        transactions = []
        for transaction_data in transaction_list:
            date_str = transaction_data.get("formattedDate")
            total_str = transaction_data.get("formattedAmount")
            date = config.constants.parse_date(date_str)
            grand_total = config.constants.parse_currency(total_str) if total_str else None
            if date is None or grand_total is None:
                err_msg = (f"Transaction.completed_date (\"{date_str}\") or Transaction.grand_total (\"{total_str}\") "
                           f"could not be parsed, but both are required. Check if Amazon changed the HTML")
                if not config.warn_on_missing_required_field:
                    raise AmazonOrdersEntityError(f"{err_msg} or set warn_on_missing_required_field=True in config.")

                logger.warning(f"{err_msg}.")
                continue

            order_data_list = transaction_data.get("orderData") or []
            order_data: Dict[str, Any] = next(iter(order_data_list), {})
            order_numbers: List[str] = []
            for entry in order_data_list:
                num = config.constants.parse_order_number((entry or {}).get("orderDisplayString") or "")
                if num and num not in order_numbers:
                    order_numbers.append(num)
            payment_method_data = transaction_data.get("paymentMethodDisplayStringData") or {}
            payment_method_name = payment_method_data.get("paymentMethodName")
            last_digits = (payment_method_data.get("paymentMethodNumber") or {}).get("lastDigits")
            payment_method = f"{payment_method_name} ****{last_digits}" if payment_method_name and last_digits \
                else payment_method_name
            order_number = order_numbers[0] if order_numbers else None
            seller = transaction_data.get("statementDescriptor")
            if seller and (seller in order_numbers or config.constants.parse_order_number(seller)):
                seller = None

            transactions.append(config.transaction_cls.from_fields(
                config,
                date,
                grand_total,
                payment_method=payment_method,
                payment_method_last_4=last_digits,
                order_number=order_number,
                order_numbers=order_numbers,
                order_details_link=order_data.get("orderDetailsUrl"),
                seller=seller))

        return transactions

    def _parse_transaction_form_tag(self,
                                    form_tag: Tag) -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        config = self.config
        transactions = []
        date_container_tags = select(form_tag, config.selectors.TRANSACTION_DATE_CONTAINERS_SELECTOR)
        for date_container_tag in date_container_tags:
            date_tag = select_one(date_container_tag, config.selectors.FIELD_TRANSACTION_COMPLETED_DATE_SELECTOR)
            if not date_tag:
                logger.warning("Could not find date tag in Transaction form.")
                continue

            date_str = date_tag.text
            date = config.constants.parse_date(date_str)
            if date is None:
                err_msg = (f"Transaction.completed_date (\"{date_str}\") could not be parsed, but it's required. "
                           f"Check if Amazon changed the HTML")
                if not config.warn_on_missing_required_field:
                    raise AmazonOrdersEntityError(f"{err_msg} or set warn_on_missing_required_field=True in config.")

                logger.warning(f"{err_msg}.")
                continue

            transactions_container_tag = date_container_tag.find_next_sibling(
                config.selectors.TRANSACTIONS_CONTAINER_SELECTOR)
            if not isinstance(transactions_container_tag, Tag):
                logger.warning("Could not find Transactions container tag in Transaction form.")
                continue

            transaction_tags = select(transactions_container_tag, config.selectors.TRANSACTIONS_SELECTOR)
            for transaction_tag in transaction_tags:
                transaction = config.transaction_cls(transaction_tag, config, date)
                transactions.append(transaction)

        form_state_input = select_one(form_tag, config.selectors.TRANSACTIONS_NEXT_PAGE_INPUT_STATE_SELECTOR)
        form_ie_input = select_one(form_tag, config.selectors.TRANSACTIONS_NEXT_PAGE_INPUT_IE_SELECTOR)
        next_page_input = select_one(form_tag, config.selectors.TRANSACTIONS_NEXT_PAGE_INPUT_SELECTOR)
        if not next_page_input or not form_state_input or not form_ie_input:
            return transactions, None

        next_page_data = {
            "ppw-widgetState": str(form_state_input["value"]),
            "ie": str(form_ie_input["value"]),
            str(next_page_input["name"]): "",
        }

        return transactions, next_page_data


class AmazonTransactions:
    """
    Using an authenticated :class:`~amazonorders.session.AmazonSession`, can be used to query Amazon
    for Transaction details and history.
    """

    def __init__(self,
                 amazon_session: AmazonSession,
                 debug: Optional[bool] = None,
                 config: Optional[AmazonOrdersConfig] = None) -> None:
        if not debug:
            debug = amazon_session.debug
        if not config:
            config = amazon_session.config

        #: The session to use for requests.
        self.amazon_session: AmazonSession = amazon_session
        #: The config to use.
        self.config: AmazonOrdersConfig = config

        #: Setting logger to ``DEBUG`` will send output to ``stderr``.
        self.debug: bool = debug
        if self.debug:
            logger.setLevel(logging.DEBUG)

    @staticmethod
    def parse_transactions(html: str,
                           config: AmazonOrdersConfig) -> List[Transaction]:
        """
        Parse an already-fetched Amazon Transactions page into Transactions, without a session driving
        the fetch. Useful for parsing HTML obtained elsewhere (a browser, a proxy, a fixture) and for
        network-free testing. Only the Transactions on the given page are returned; paging is a fetch
        concern.

        :param html: The Transactions page HTML to parse.
        :param config: The config providing the selectors used for parsing.
        :return: A list of the parsed Transactions.
        """
        parsed = BeautifulSoup(html, config.bs4_parser)
        transactions, _ = config.transactions_page_cls(config).parse_page(parsed)

        return transactions

    def get_transactions(self,
                         days: int = 365,
                         keep_paging: bool = True,
                         order_id: Optional[str] = None,
                         progress: Optional[Callable[[int], None]] = None) -> List[Transaction]:
        """
        Get Amazon Transaction history for a given number of days, or for a single Order.

        :param days: The number of days worth of Transactions to get. Ignored when ``order_id`` is given.
        :param keep_paging: ``False`` if only one page should be fetched.
        :param order_id: If given, only Transactions for this Amazon Order ID are returned, and ``days`` doesn't
            apply.
        :param progress: Called after each page of history is fetched, with the number of Transactions found so far.
        :return: A list of the requested Transactions.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        min_date = None if order_id else datetime.date.today() - datetime.timedelta(days=days)
        transactions, _ = self._collect_transactions(order_id, min_date, None, keep_paging, None, progress)

        return transactions

    def get_transactions_page(self,
                              days: int = 365,
                              order_id: Optional[str] = None,
                              limit: Optional[int] = None,
                              cursor: Optional[Dict[str, Any]] = None,
                              progress: Optional[Callable[[int], None]] = None) -> PagedResults[Transaction]:
        """
        Get a batch of Amazon Transaction history for a given number of days, or for a single Order, with a cursor
        to fetch the next batch.

        :param days: The number of days worth of Transactions to get. Ignored when ``order_id`` or ``cursor`` is
            given.
        :param order_id: If given, only Transactions for this Amazon Order ID are returned, as in
            :func:`get_transactions`. Ignored when ``cursor`` is given.
        :param limit: Stop fetching Transaction pages once at least this many Transactions are collected. Whole pages
            are fetched, so the batch can hold up to a page more than ``limit``. ``None`` fetches every page.
        :param cursor: The :attr:`~amazonorders.paging.PagedResults.cursor` of the previous batch, to fetch the
            next one. The ``days`` window or ``order_id`` it was fetched with carries over.
        :param progress: Called after each page of history is fetched, with the number of Transactions found so far
            in this batch.
        :return: The batch of Transactions, and the cursor for the next one.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        next_page_data = None
        if cursor:
            order_id = cursor["order_id"]
            min_date = datetime.date.fromisoformat(cursor["min_date"]) if cursor["min_date"] else None
            next_page_data = cursor["next_page_data"]
        else:
            min_date = None if order_id else datetime.date.today() - datetime.timedelta(days=days)

        transactions, next_page_data = self._collect_transactions(order_id, min_date, next_page_data, True, limit,
                                                                  progress)
        next_cursor = {
            "next_page_data": next_page_data,
            "min_date": min_date.isoformat() if min_date else None,
            "order_id": order_id,
        } if next_page_data else None

        return PagedResults(transactions, next_cursor)

    def _collect_transactions(self,
                              order_id: Optional[str],
                              min_date: Optional[datetime.date],
                              next_page_data: Optional[Dict[str, Any]],
                              keep_paging: bool,
                              limit: Optional[int],
                              progress: Optional[Callable[[int], None]]
                              ) -> Tuple[List[Transaction], Optional[Dict[str, Any]]]:
        """
        Fetch Transaction pages until the history ends, a Transaction is older than ``min_date``, ``keep_paging``
        is ``False`` after the first page, or at least ``limit`` Transactions are collected.

        :return: The Transactions, and the data to request the next page with (``None`` if there is none).
        """
        url = self.config.constants.TRANSACTION_HISTORY_URL
        if order_id:
            url = f"{url}?transactionTag={order_id}"

        transactions_page = self.config.transactions_page_cls(self.config)
        transactions: List[Transaction] = []
        first_page = True
        while first_page or (keep_paging and next_page_data and (limit is None or len(transactions) < limit)):
            first_page = False

            loaded_transactions, next_page_data = transactions_page.get_page(self.amazon_session, url, next_page_data)

            for transaction in loaded_transactions:
                if min_date is None or transaction.completed_date >= min_date:
                    transactions.append(transaction)
                else:
                    next_page_data = None
                    break

            if progress:
                progress(len(transactions))

        return transactions, next_page_data
