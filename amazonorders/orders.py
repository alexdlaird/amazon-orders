# SPDX-License-Identifier: MIT

import asyncio
import concurrent.futures
import datetime
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit

from amazonauth.util import AmazonSessionResponse, select, select_one
from bs4 import BeautifulSoup, Tag

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.family_member import FamilyMember
from amazonorders.entity.invoice import Invoice
from amazonorders.entity.order import Order
from amazonorders.entity.order_search_result import OrderSearchResult
from amazonorders.entity.refund_status import RefundStatus
from amazonorders.entity.tracking import Tracking
from amazonorders.exception import (
    AmazonOrdersEncryptedPageError,
    AmazonOrdersError,
    AmazonOrdersNotFoundError,
    AmazonOrdersUnavailableError,
)
from amazonorders.paging import PagedResults
from amazonorders.session import AmazonSession

logger = logging.getLogger(__name__)


class Orders(PagedResults[Order]):
    """
    A batch of the Amazon Order history, with the Amazon Household members whose Orders the account can view and the
    cursor to fetch the next batch, from :func:`~amazonorders.orders.AmazonOrders.get_orders_page`.
    """

    def __init__(self,
                 items: List[Order],
                 cursor: Optional[Dict[str, Any]],
                 household_members: List[FamilyMember]) -> None:
        super().__init__(items, cursor)

        #: The Amazon Household members whose Orders the account can view, such as linked Teen accounts, from the
        #: Order history's member filter. Pass a member's :attr:`~amazonorders.entity.family_member.FamilyMember.id`
        #: as ``family_member_id`` to get their Orders. Empty if the account has none.
        self.household_members: List[FamilyMember] = household_members

    def to_dict(self,
                exclude_none: bool = False) -> Dict[str, Any]:
        """
        Serialize the batch to a ``dict`` of primitives, suitable for JSON, as
        :func:`~amazonorders.paging.PagedResults.to_dict` does, with the ``household_members``.

        :param exclude_none: Passed to each Order's and FamilyMember's ``to_dict``.
        :return: The ``household_members``, ``items``, ``cursor``, and ``has_more``.
        """
        return {
            "household_members": [member.to_dict(exclude_none=exclude_none) for member in self.household_members],
            **super().to_dict(exclude_none=exclude_none),
        }


class AmazonOrders:
    """
    Using an authenticated :class:`~amazonorders.session.AmazonSession`, can be used to query Amazon
    for Order details and history.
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

    @classmethod
    def parse_orders(cls,
                     html: str,
                     config: AmazonOrdersConfig,
                     start_index: int = 0) -> List[Order]:
        """
        Parse an already-fetched Amazon Order history page into Orders, without a session driving the
        fetch. Useful for parsing HTML obtained elsewhere (a browser, a proxy, a fixture) and for
        network-free testing.

        A page with no Orders is returned as an empty list only when the page's own Order count
        confirms the window is empty at ``start_index``; otherwise it raises, since that is a page
        that failed to render.

        A page whose Orders can't be read raises rather than being parsed as empty Orders. When Amazon served
        the Order cards encrypted, the error is :class:`~amazonorders.exception.AmazonOrdersEncryptedPageError`,
        and the same URL with ``disableCsd=no-js`` renders them readable.

        :param html: The Order history page HTML to parse.
        :param config: The config providing the selectors and entity classes used for parsing.
        :param start_index: The index of the first Order on the page within its window, seeding
            :attr:`~amazonorders.entity.order.Order.index` the way ``get_orders()`` does.
        :return: A list of the parsed Orders.
        :raises AmazonOrdersEncryptedPageError: If the page's Order cards were served encrypted.
        """
        parsed = BeautifulSoup(html, config.bs4_parser)

        order_tags = cls._parse_orders(parsed, config, start_index)

        return [config.order_cls(tag, config, index=start_index + i) for i, tag in enumerate(order_tags)]

    @classmethod
    def parse_order(cls,
                    html: str,
                    config: AmazonOrdersConfig,
                    order_number: Optional[str] = None) -> Order:
        """
        Parse an already-fetched Amazon Order details page into an Order, without a session driving the
        fetch. Useful for parsing HTML obtained elsewhere and for network-free testing.

        :param html: The Order details page HTML to parse.
        :param config: The config providing the selectors and entity classes used for parsing.
        :param order_number: The Order ID the page was fetched for, used as a fallback for
            :attr:`~amazonorders.entity.order.Order.order_number` when it cannot be parsed from the page.
        :return: The parsed Order.
        """
        parsed = BeautifulSoup(html, config.bs4_parser)
        order = cls._parse_order_details(parsed, config, order_number=order_number)
        if not order:
            raise AmazonOrdersError("Could not parse Order details. Check if Amazon changed the HTML.")
        return order

    @classmethod
    def parse_family_members(cls,
                             html: str,
                             config: AmazonOrdersConfig) -> List[FamilyMember]:
        """
        Parse the Amazon Household members from an already-fetched Order history page, without a session driving
        the fetch, as :attr:`~amazonorders.orders.Orders.household_members` holds them. Useful for parsing HTML
        obtained elsewhere and for network-free testing.

        :param html: The Order history page HTML to parse.
        :param config: The config providing the selectors used for parsing.
        :return: The parsed FamilyMembers, or an empty list if the page lists none.
        """
        return cls._parse_family_members(BeautifulSoup(html, config.bs4_parser), config)

    @classmethod
    def parse_search_orders(cls,
                            html: str,
                            config: AmazonOrdersConfig) -> List[OrderSearchResult]:
        """
        Parse an already-fetched Order search page into its OrderSearchResults, without a session driving the
        fetch. Useful for parsing HTML obtained elsewhere and for network-free testing.

        :param html: The Order search page HTML to parse.
        :param config: The config providing the selectors used for parsing.
        :return: The parsed OrderSearchResults, or an empty list if nothing matched.
        """
        return cls._parse_order_search(BeautifulSoup(html, config.bs4_parser), config)

    def get_order(self,
                  order_id: str,
                  clone: Optional[Order] = None) -> Order:
        """
        Get the full details for a given Amazon Order ID.

        :param order_id: The Amazon Order ID to lookup.
        :param clone: If a partially populated version of the Order has already been fetched from history.
        :return: The requested Order.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        meta = {"index": clone.index} if clone else None

        order_details_response = self.amazon_session.get(
            f"{self.config.constants.ORDER_DETAILS_URL}?{self.config.constants.ORDER_ID_QUERY_PARAM}={order_id}")
        self.amazon_session.check_response(order_details_response, meta=meta)

        response_url = order_details_response.response.url
        if not response_url.startswith(self.config.constants.ORDER_DETAILS_URL):
            if self._is_whole_foods_details_url(response_url):
                # GET already followed the redirect, so order_details_response is the FOPO/receipt page.
                return self._get_whole_foods_order(order_details_response, order_number=order_id, clone=clone)

            raise AmazonOrdersNotFoundError(f"Amazon redirected to {response_url}, which likely means Order "
                                            f"{order_id} was not found.",
                                            meta={**(meta or {}), "redirect_url": response_url})

        amazon_message = self._unavailable_message(order_details_response.parsed,
                                                   self.config.selectors.ORDER_DETAILS_ERROR_SELECTOR)
        if amazon_message:
            raise AmazonOrdersUnavailableError(f"Amazon could not load Order {order_id}. It may not exist, or Amazon "
                                               f"had an issue on their end. Wait a bit before trying again. "
                                               f"Amazon's page said: \"{amazon_message}\"",
                                               meta={**(meta or {}), "amazon_message": amazon_message})

        order = self._parse_order_details(order_details_response.parsed, self.config, order_number=order_id,
                                          clone=clone)

        if not order:
            raise AmazonOrdersError(f"Could not parse details for Order {order_id}. Check if Amazon changed the HTML.")

        return order

    @staticmethod
    def _unavailable_message(parsed: Tag,
                             error_selector: str) -> Optional[str]:
        """
        Get the text of Amazon's "could not load" page, if Amazon showed it in place of the requested page. Amazon
        shows it both when what was requested does not exist and when Amazon had an issue on their end, so its text
        is passed along for the caller to judge.

        :param parsed: The parsed page.
        :param error_selector: The selector for Amazon's error container.
        :return: The error container's text with whitespace collapsed, or ``None`` if the page is not an error page.
        """
        error_tag = select_one(parsed, error_selector)

        return " ".join(error_tag.get_text(" ").split()) if error_tag else None

    @staticmethod
    def parse_refund_status(html: str,
                            config: AmazonOrdersConfig,
                            order: Order) -> RefundStatus:
        """
        Parse a saved status page, matching its product against the supplied Order's items.
        The caller is responsible for pairing the page with the correct Order.
        """
        return RefundStatus(BeautifulSoup(html, config.bs4_parser), config,
                            (item.asin for item in order.items if item.asin))

    def get_refund_statuses(self, order: Order) -> List[RefundStatus]:
        """
        Fetch the linked return/refund status pages for a full Order, one GET per distinct
        combination of contract, return and optional item. Does not modify the Order or infer refunds
        from payment methods.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")
        if not order.full_details or not getattr(order, "parsed", None) or not order.order_number:
            raise AmazonOrdersError("A full Order with its original page and order number is required.")

        return [self._fetch_refund_status(url, order) for url in self._refund_status_links(order)]

    def _fetch_refund_status(self, url: str, order: Order) -> RefundStatus:
        response = self.amazon_session.get(url, allow_redirects=False)
        if 300 <= response.response.status_code < 400:
            raise AmazonOrdersError("Amazon redirected the refund status request. Check your session.")
        self.amazon_session.check_response(response)
        return RefundStatus(response.parsed, self.config, (item.asin for item in order.items if item.asin))

    def _refund_status_links(self, order: Order) -> List[str]:
        # Validate the entire batch before making any requests.
        links: Dict[Tuple[str, Optional[str], str], str] = {}
        for tag in order.parsed.select(self.config.selectors.REFUND_STATUS_LINK_SELECTOR):
            if " ".join(tag.stripped_strings) != self.config.selectors.REFUND_STATUS_LINK_TEXT:
                continue
            url = urljoin(self.config.constants.ORDER_DETAILS_URL, str(tag["href"]))
            links.setdefault(self._refund_status_key(url, order), url)
        return list(links.values())

    def _refund_status_key(self, url: str, order: Order) -> Tuple[str, Optional[str], str]:
        parts = urlsplit(url)
        query = parse_qs(parts.query, keep_blank_values=True)
        constants = self.config.constants
        if (parts.scheme != "https" or parts.netloc != urlsplit(constants.ORDER_DETAILS_URL).netloc or
                parts.path != constants.REFUND_STATUS_ROUTE or query.get("orderId") != [order.order_number]):
            raise AmazonOrdersError("Unexpected refund status link for this Order.")
        return self._refund_status_ids(query)

    @staticmethod
    def _refund_status_ids(query: Dict[str, List[str]]) -> Tuple[str, Optional[str], str]:
        # Contract-level links omit itemId. Amazon can leave rmaId blank in either format.
        contracts = query.get("contractId", [])
        items = query.get("itemId")
        returns = query.get("rmaId", [])
        if len(contracts) != 1 or not contracts[0] or len(returns) != 1:
            raise AmazonOrdersError("Incomplete refund status link.")
        if items is None:
            return contracts[0], None, returns[0]
        if len(items) != 1 or not items[0]:
            raise AmazonOrdersError("Incomplete refund status link.")
        return contracts[0], items[0], returns[0]

    @classmethod
    def parse_tracking(cls,
                       html: str,
                       config: AmazonOrdersConfig) -> Tracking:
        """
        Parse an already-fetched Amazon package tracking page into a Tracking, without a session driving the
        fetch. Useful for parsing HTML obtained elsewhere and for network-free testing.

        :param html: The package tracking page HTML to parse.
        :param config: The config providing the selectors used for parsing.
        :return: The parsed Tracking. Its fields are ``None`` on a page that only shows the delivery
            milestones (no carrier tracking).
        """
        parsed = BeautifulSoup(html, config.bs4_parser)
        tracking = cls._parse_tracking(parsed, config)
        if not tracking:
            raise AmazonOrdersError("Could not parse package tracking. Check if Amazon changed the HTML.")
        return tracking

    def get_tracking(self,
                     order_id: str,
                     shipment_id: str) -> Tracking:
        """
        Get the carrier and tracking number of a Shipment from its package tracking page. This executes one
        request per call.

        :param order_id: The Amazon Order ID of the Shipment.
        :param shipment_id: The Shipment's :attr:`~amazonorders.entity.shipment.Shipment.shipment_id`.
            Amazon stops showing the tracking link it comes from on older Orders.
        :return: The requested Tracking. Its fields are ``None`` when the page only shows the delivery
            milestones (no carrier tracking).
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        constants = self.config.constants
        query = urlencode({constants.TRACKING_ORDER_ID_QUERY_PARAM: order_id,
                           constants.SHIPMENT_ID_QUERY_PARAM: shipment_id,
                           constants.TRACKING_PACKAGE_INDEX_QUERY_PARAM: 0})
        tracking_response = self.amazon_session.get(f"{constants.TRACKING_URL}?{query}")
        self.amazon_session.check_response(tracking_response)

        response_url = tracking_response.response.url
        if not response_url.startswith(constants.TRACKING_URL):
            raise AmazonOrdersNotFoundError(f"Amazon redirected to {response_url}, which likely means Shipment "
                                            f"{shipment_id} of Order {order_id} was not found.",
                                            meta={"redirect_url": response_url})

        amazon_message = self._unavailable_message(tracking_response.parsed,
                                                   self.config.selectors.TRACKING_ERROR_SELECTOR)
        if amazon_message:
            raise AmazonOrdersUnavailableError(f"Amazon could not load tracking for Shipment {shipment_id} of Order "
                                               f"{order_id}. It may not exist, or Amazon had an issue on their end. "
                                               f"Wait a bit before trying again. Amazon's page said: "
                                               f"\"{amazon_message}\"",
                                               meta={"amazon_message": amazon_message})

        tracking = self._parse_tracking(tracking_response.parsed, self.config)
        if not tracking:
            raise AmazonOrdersError(f"Could not parse package tracking for Shipment {shipment_id} of Order "
                                    f"{order_id}. Check if Amazon changed the HTML.")
        return tracking

    def search_orders(self,
                      query: str,
                      keep_paging: bool = True,
                      progress: Optional[Callable[[int], None]] = None) -> List[OrderSearchResult]:
        """
        Search every year of the Order history for Orders by product title, Order number, address, or recipient,
        as the search box on Your Orders does, getting each matching Item with its Order's number and date. Fetch
        an Order's details with :func:`get_order`, by the result's
        :attr:`~amazonorders.entity.order_search_result.OrderSearchResult.order_number`.

        :param query: What to search for: words from a product title, an Order number, or a name or address an
            Order was sent to.
        :param keep_paging: ``False`` if only one page should be fetched.
        :param progress: Called after each page of results is fetched, with the number of results found so far.
        :return: The OrderSearchResults, one per matching Item, or an empty list if nothing matched.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        results, _ = self._collect_order_search(self._order_search_url(query), keep_paging, None, progress)

        return results

    def search_orders_page(self,
                           query: Optional[str] = None,
                           limit: Optional[int] = None,
                           cursor: Optional[Dict[str, Any]] = None,
                           progress: Optional[Callable[[int], None]] = None) -> PagedResults[OrderSearchResult]:
        """
        Get a batch of the results of an Order search, as in :func:`search_orders`, with a cursor to fetch the next
        batch.

        :param query: What to search for, as in :func:`search_orders`. Ignored if ``cursor`` is provided.
        :param limit: Stop fetching result pages once at least this many results are collected. Whole pages are
            fetched, so the batch can hold up to a page more than ``limit``. ``None`` fetches every page.
        :param cursor: The :attr:`~amazonorders.paging.PagedResults.cursor` of the previous batch, to fetch the
            next one.
        :param progress: Called after each page of results is fetched, with the number of results found so far in
            this batch.
        :return: The batch of OrderSearchResults, and the cursor for the next one.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        if cursor:
            next_page = util.resolve_site_url(cursor["next_page"], self.config.constants.BASE_URL)
            if not next_page:
                raise AmazonOrdersError("The cursor's next page is not on this Amazon site.")
        else:
            next_page = self._order_search_url(query)

        results, next_page = self._collect_order_search(next_page, True, limit, progress)

        return PagedResults(results, {"next_page": next_page} if next_page else None)

    @classmethod
    def parse_invoices(cls,
                       html: str,
                       config: AmazonOrdersConfig,
                       order_number: Optional[str] = None) -> List[Invoice]:
        """
        Parse an already-fetched Amazon invoice list into its Invoices, without a session driving the fetch. Useful
        for parsing HTML obtained elsewhere and for network-free testing.

        :param html: The invoice list HTML to parse.
        :param config: The config providing the selectors used for parsing.
        :param order_number: The Order number the invoice list belongs to.
        :return: The parsed Invoices, the Printable Order Summary first.
        """
        parsed = BeautifulSoup(html, config.bs4_parser)
        return cls._parse_invoices(parsed, config, order_number)

    def get_invoices(self,
                     order_id: str) -> List[Invoice]:
        """
        Get the invoice documents of a given Amazon Order ID from its invoice list: the Printable Order Summary (an
        HTML page, on every site), then any invoice and credit note PDFs (issued by sellers, mostly on EU sites).
        This executes one request per call, and a second for an Order with no invoice list, whose Printable Order
        Summary is then requested directly. Use :func:`download_invoice` to get a document itself.

        :param order_id: The Amazon Order ID to lookup.
        :return: The Order's Invoices, the Printable Order Summary first.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        constants = self.config.constants
        query = urlencode({constants.INVOICES_ORDER_ID_QUERY_PARAM: order_id})
        invoices_response = self.amazon_session.get(f"{constants.INVOICES_URL}?{query}")

        # The invoice list answers an Order it doesn't have (one that doesn't exist, or may have no list, like a
        # Whole Foods in-store Order) with an error status or a redirect, not a page
        status_code = invoices_response.response.status_code
        if status_code != 400 and not 500 <= status_code < 600:
            self.amazon_session.check_response(invoices_response)
            if invoices_response.response.url.startswith(constants.INVOICES_URL):
                return self._parse_invoices(invoices_response.parsed, self.config, order_id)

        logger.debug(f"Order {order_id} has no invoice list (status {status_code}), so its Printable Order Summary is "
                     f"requested directly.")

        return [self._get_order_summary(order_id)]

    def _get_order_summary(self,
                           order_id: str) -> Invoice:
        """
        Get the Printable Order Summary of an Order that has no invoice list, from its page.

        :param order_id: The Amazon Order ID to lookup.
        :return: The Order's Printable Order Summary.
        :raises AmazonOrdersNotFoundError: If Amazon redirected away from the page, so the Order likely doesn't exist.
        :raises AmazonOrdersUnavailableError: If Amazon couldn't load the Order.
        """
        constants = self.config.constants
        summary_url = f"{constants.ORDER_INVOICE_URL}?{urlencode({constants.ORDER_ID_QUERY_PARAM: order_id})}"
        summary_response = self.amazon_session.get(summary_url)
        self.amazon_session.check_response(summary_response)

        response_url = summary_response.response.url
        if not response_url.startswith(constants.ORDER_INVOICE_URL):
            raise AmazonOrdersNotFoundError(f"Amazon redirected to {response_url}, which likely means Order "
                                            f"{order_id} was not found.", meta={"redirect_url": response_url})

        amazon_message = self._unavailable_message(summary_response.parsed,
                                                   self.config.selectors.ORDER_DETAILS_ERROR_SELECTOR)
        if amazon_message:
            raise AmazonOrdersUnavailableError(f"Amazon could not load Order {order_id}. It may not exist, or Amazon "
                                               f"had an issue on their end. Wait a bit before trying again. "
                                               f"Amazon's page said: \"{amazon_message}\"",
                                               meta={"amazon_message": amazon_message})

        summary_tag = BeautifulSoup("", self.config.bs4_parser).new_tag("a", attrs={"href": summary_url})
        summary_tag.string = self.config.selectors.INVOICE_ORDER_SUMMARY_TEXT

        return Invoice(summary_tag, self.config, order_number=order_id, format=constants.INVOICE_HTML_FORMAT)

    def download_invoice(self,
                         invoice: Invoice) -> bytes:
        """
        Download an invoice document. This executes one request per call.

        :param invoice: The Invoice to download, from :func:`get_invoices`.
        :return: The document's content, an HTML page or a PDF per the Invoice's
            :attr:`~amazonorders.entity.invoice.Invoice.format`.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")
        if not invoice.link:
            raise AmazonOrdersError(f"Invoice \"{invoice.name}\" of Order {invoice.order_number} has no link.")

        if invoice.format == self.config.constants.INVOICE_HTML_FORMAT:
            html_response = self.amazon_session.get(invoice.link)
            self.amazon_session.check_response(html_response)

            amazon_message = self._unavailable_message(html_response.parsed,
                                                       self.config.selectors.ORDER_DETAILS_ERROR_SELECTOR)
            if amazon_message:
                raise AmazonOrdersUnavailableError(f"Amazon could not load the \"{invoice.name}\" of Order "
                                                   f"{invoice.order_number}. Amazon had an issue on their end. Wait a "
                                                   f"bit before trying again. Amazon's page said: "
                                                   f"\"{amazon_message}\"", meta={"amazon_message": amazon_message})

            return html_response.response.content

        pdf_response = self.amazon_session.get(invoice.link, binary=True)
        self.amazon_session.check_response(pdf_response)

        content_type = pdf_response.response.headers.get("Content-Type", "")
        if self.config.constants.INVOICE_PDF_CONTENT_TYPE not in content_type:
            self.amazon_session.check_response(
                AmazonSessionResponse(pdf_response.response, self.config.bs4_parser))
            raise AmazonOrdersError(f"Invoice \"{invoice.name}\" of Order {invoice.order_number} returned "
                                    f"Content-Type \"{content_type}\", not a PDF.")

        return pdf_response.response.content

    def get_orders(self,
                   year: Optional[int] = None,
                   start_index: Optional[int] = None,
                   full_details: bool = False,
                   keep_paging: bool = True,
                   time_filter: Optional[str] = None,
                   order_filter: Optional[str] = None,
                   progress: Optional[Callable[[int], None]] = None,
                   progress_with_total: Optional[Callable[[int, Optional[int]], None]] = None,
                   family_member_id: Optional[str] = None) -> List[Order]:
        """
        Get the Amazon Order history for a given time period.

        :param year: The year for which to get history. Only one of ``year`` or ``time_filter`` may be given.
            Defaults to the current year if neither ``year`` nor ``time_filter`` is specified.
        :param start_index: The index of the Order from which to start fetching in the history. See
            :attr:`~amazonorders.entity.order.Order.index` to correlate, or if a call to this method previously errored
            out, see ``index`` in the exception's :attr:`~amazonorders.exception.AmazonOrdersError.meta` to continue
            paging where it left off.
        :param full_details: Get the full details for each Order in the history. This will execute an additional
            request per Order.
        :param keep_paging: ``False`` if only one page should be fetched.
        :param time_filter: The time filter to use. Supported values are ``"last30"`` (last 30 days),
            ``"months-3"`` (past 3 months), or ``"year-YYYY"`` (specific year). Only one of ``year`` or
            ``time_filter`` may be given.
        :param order_filter: The order type filter to use, e.g. ``"digital"`` for Kindle and other digital
            purchases, which the default history doesn't include. If provided, appended alongside the time filter.
        :param progress: Called after each page of history is fetched, with the number of Orders found so far
            (before their full details are fetched, if ``full_details`` is ``True``).
        :param progress_with_total: Like ``progress``, but also called with the number of Orders expected in total,
            from the count Amazon shows on the history page. The total is ``None`` if Amazon doesn't show one, or if
            ``order_filter`` is provided, since Amazon's count may not reflect it.
        :param family_member_id: The ID of an Amazon Household member whose Orders to get, such as a linked Teen
            account, from :attr:`~amazonorders.orders.Orders.household_members`. An account in an Amazon
            Household gets the whole household's Orders by default; pass ``"self"`` for only its own.
        :return: A list of the requested Orders.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        next_page = self._order_history_url(year, start_index, time_filter, order_filter, family_member_id)
        current_index = int(start_index) if start_index else 0

        orders, _, _, _ = asyncio.run(self._build_orders_async(next_page, keep_paging, full_details, current_index,
                                                               progress=progress,
                                                               progress_with_total=progress_with_total,
                                                               total_known=not order_filter))
        return orders

    def get_orders_page(self,
                        year: Optional[int] = None,
                        start_index: Optional[int] = None,
                        full_details: bool = False,
                        time_filter: Optional[str] = None,
                        order_filter: Optional[str] = None,
                        limit: Optional[int] = None,
                        cursor: Optional[Dict[str, Any]] = None,
                        progress: Optional[Callable[[int], None]] = None,
                        progress_with_total: Optional[Callable[[int, Optional[int]], None]] = None,
                        family_member_id: Optional[str] = None
                        ) -> Orders:
        """
        Get a batch of the Amazon Order history for a given time period, with the Amazon Household members whose
        Orders the account can view and a cursor to fetch the next batch. Takes the same filters as
        :func:`get_orders`.

        :param year: The year for which to get history. Only one of ``year`` or ``time_filter`` may be given, and
            it's ignored if ``cursor`` is provided. Defaults to the current year if neither ``year`` nor
            ``time_filter`` is specified.
        :param start_index: The index of the Order from which to start fetching in the history. Ignored if
            ``cursor`` is provided.
        :param full_details: Get the full details for each Order in the batch. This will execute an additional
            request per Order.
        :param time_filter: The time filter to use, as in :func:`get_orders`. Ignored if ``cursor`` is
            provided.
        :param order_filter: The order type filter to use, as in :func:`get_orders`. Ignored if ``cursor`` is
            provided.
        :param limit: Stop fetching history pages once at least this many Orders are collected. Whole pages are
            fetched, so the batch can hold up to a page more than ``limit``. ``None`` fetches every page.
        :param cursor: The :attr:`~amazonorders.paging.PagedResults.cursor` of the previous batch, to fetch the
            next one. The filters it was fetched with carry over.
        :param progress: Called after each page of history is fetched, with the number of Orders found so far in
            this batch (before their full details are fetched, if ``full_details`` is ``True``).
        :param progress_with_total: Like ``progress``, but also called with the number of Orders expected in this
            batch, as in :func:`get_orders`, and at most ``limit`` until the batch ends.
        :param family_member_id: The ID of an Amazon Household member whose Orders to get, as in
            :func:`get_orders`. Ignored if ``cursor`` is provided.
        :return: The batch of Orders, the Amazon Household members, and the cursor for the next one.
        """
        if not self.amazon_session.is_authenticated:
            raise AmazonOrdersError("Call AmazonSession.login() to authenticate first.")

        if cursor:
            year = None
            start_index = cursor["start_index"]
            time_filter = cursor["time_filter"]
            order_filter = cursor["order_filter"]
            family_member_id = cursor.get("family_member_id")
        time_filter = self._history_filter_value(year, time_filter)

        next_page: Optional[str] = self._order_history_url(None, start_index, time_filter, order_filter,
                                                           family_member_id)
        current_index = int(start_index) if start_index else 0

        orders, next_page, current_index, household_members = asyncio.run(
            self._build_orders_async(next_page, True, full_details, current_index, limit, progress,
                                     progress_with_total, not order_filter))
        next_cursor = {
            "start_index": current_index,
            "time_filter": time_filter,
            "order_filter": order_filter,
            **({"family_member_id": family_member_id} if family_member_id else {}),
        } if next_page else None

        return Orders(orders, next_cursor, household_members)

    def _history_filter_value(self,
                              year: Optional[int],
                              time_filter: Optional[str]) -> str:
        if time_filter and year:
            raise AmazonOrdersError("Only one of \"year\" or \"time_filter\" may be used at a time.")

        # Determine the filter value to use
        if time_filter:
            # Validate time_filter value
            constants = self.config.constants
            valid_filters = [constants.LAST_30_DAYS_TIME_FILTER, constants.LAST_3_MONTHS_TIME_FILTER]
            year_prefix = constants.YEAR_TIME_FILTER_PREFIX
            is_year_filter = time_filter.startswith(year_prefix) and time_filter[len(year_prefix):].isdigit()
            if time_filter not in valid_filters and not is_year_filter:
                raise AmazonOrdersError(
                    f"Invalid time_filter \"{time_filter}\". "
                    f"Valid values are \"{valid_filters[0]}\", \"{valid_filters[1]}\", or \"{year_prefix}YYYY\"."
                )
            filter_value = time_filter
        else:
            if year is None:
                year = datetime.date.today().year
            filter_value = f"{self.config.constants.YEAR_TIME_FILTER_PREFIX}{year}"

        return filter_value

    def _order_history_url(self,
                           year: Optional[int],
                           start_index: Optional[int],
                           time_filter: Optional[str],
                           order_filter: Optional[str],
                           family_member_id: Optional[str] = None) -> str:
        constants = self.config.constants
        filter_value = self._history_filter_value(year, time_filter)
        page = int(start_index) // constants.ORDER_HISTORY_PAGE_SIZE if start_index else 0
        optional_page = (
            f"&{constants.HISTORY_PAGE_QUERY_PARAM}={page}"
            f"&{constants.HISTORY_START_INDEX_QUERY_PARAM}={page * constants.ORDER_HISTORY_PAGE_SIZE}"
            if page else ""
        )
        optional_order_filter = (
            f"&{constants.ORDER_FILTER_QUERY_PARAM}={quote(order_filter, safe='')}"
            if order_filter else ""
        )
        optional_family_member = (
            f"&{constants.FAMILY_MEMBER_QUERY_PARAM}={quote(family_member_id, safe='')}"
            if family_member_id else ""
        )
        return (
            "{url}?{query_param}={filter_value}{optional_order_filter}{optional_family_member}{optional_page}"
        ).format(
            url=constants.ORDER_HISTORY_URL,
            query_param=constants.HISTORY_FILTER_QUERY_PARAM,
            filter_value=filter_value,
            optional_order_filter=optional_order_filter,
            optional_family_member=optional_family_member,
            optional_page=optional_page
        )

    @staticmethod
    def _parse_family_members(parsed: Tag,
                              config: AmazonOrdersConfig) -> List[FamilyMember]:
        members = [FamilyMember(tag, config)
                   for tag in select(parsed, config.selectors.FAMILY_MEMBER_ENTITY_SELECTOR)]
        return [member for member in members if member.id]

    @staticmethod
    def _parse_order_search(parsed: Tag,
                            config: AmazonOrdersConfig) -> List[OrderSearchResult]:
        results_tag = select_one(parsed, config.selectors.ORDER_SEARCH_RESULTS_SELECTOR)
        if not results_tag:
            raise AmazonOrdersError("Could not parse Order search results. Check if Amazon changed the HTML.")

        return [OrderSearchResult(tag, config)
                for tag in select(results_tag, config.selectors.ORDER_SEARCH_RESULT_SELECTOR)]

    def _order_search_url(self,
                          query: Optional[str]) -> str:
        if not query or not query.strip():
            raise AmazonOrdersError("The search query must not be empty.")

        constants = self.config.constants
        return f"{constants.ORDER_SEARCH_URL}?{urlencode({constants.ORDER_SEARCH_QUERY_PARAM: query.strip()})}"

    def _collect_order_search(self,
                              next_page: Optional[str],
                              keep_paging: bool,
                              limit: Optional[int],
                              progress: Optional[Callable[[int], None]]
                              ) -> Tuple[List[OrderSearchResult], Optional[str]]:
        """
        Fetch Order search pages until there is no next page, a page has no results, ``keep_paging`` is ``False``
        after the first page, or at least ``limit`` results are collected.

        :return: The OrderSearchResults, and the next page to fetch (``None`` if there is none).
        """
        results: List[OrderSearchResult] = []
        while next_page and (limit is None or len(results) < limit):
            page_response = self.amazon_session.get(next_page)
            self.amazon_session.check_response(page_response)

            page_results = self._parse_order_search(page_response.parsed, self.config)
            results += page_results

            next_page = self._next_order_search_page(page_response.parsed, next_page) \
                if page_results and keep_paging else None

            if progress:
                progress(len(results))

        return results, next_page

    def _next_order_search_page(self,
                                parsed: Tag,
                                current_page: str) -> Optional[str]:
        """
        The next page of Order search results, if there is one on the same site (see
        :func:`~amazonorders.util.resolve_site_url`) that comes after ``current_page``. Pages are numbered and
        fetched in order, so a next link to a page that isn't after the current one is to a page already fetched.
        """
        next_page_tag = select_one(parsed, self.config.selectors.NEXT_PAGE_LINK_SELECTOR)
        if not next_page_tag or not next_page_tag.get("href"):
            return None

        next_page = util.resolve_site_url(str(next_page_tag["href"]), self.config.constants.BASE_URL)
        if next_page and self._order_search_page_number(next_page) <= self._order_search_page_number(current_page):
            logger.warning(f"Ignoring a next link to an Order search page already fetched: {next_page}")
            return None

        return next_page

    def _order_search_page_number(self,
                                  url: str) -> int:
        values = parse_qs(urlsplit(url).query).get(self.config.constants.ORDER_SEARCH_PAGE_QUERY_PARAM)

        return int(values[0]) if values and values[0].isdigit() else 1

    @staticmethod
    def _parse_order_count(order_count_tag: Optional[Tag],
                           config: AmazonOrdersConfig) -> Optional[int]:
        """
        Parse the leading number out of an Order history count tag, so the count survives thousands
        separators (e.g. ``1,213``, ``1.213``, or ``1 213 orders``) and any trailing copy.

        :param order_count_tag: The Order history count tag, if one was found.
        :param config: The config providing the count format.
        :return: The Order count, or ``None`` if it was absent or unparsable.
        """
        if not order_count_tag:
            return None

        return config.constants.parse_count(order_count_tag.text)

    @staticmethod
    def _is_csd_encrypted(order_tag: Tag,
                          config: AmazonOrdersConfig) -> bool:
        """
        Whether an Order card was served encrypted for client-side decryption: it holds the decryption container and
        its Order number is not readable. A readable card can encrypt a single field the same way.

        :param order_tag: The Order card tag.
        :param config: The config providing the selectors.
        :return: ``True`` if the card is encrypted.
        """
        if not select_one(order_tag, config.selectors.ORDER_HISTORY_CSD_ENCRYPTED_SELECTOR):
            return False

        order_number_tag = select_one(order_tag, config.selectors.FIELD_ORDER_NUMBER_SELECTOR)

        return not (order_number_tag and order_number_tag.get_text(strip=True))

    @classmethod
    def _has_csd_encrypted_orders(cls,
                                  parsed: Tag,
                                  config: AmazonOrdersConfig) -> bool:
        """
        Whether any Order card on an Order history page is encrypted, by :func:`_is_csd_encrypted`.

        :param parsed: The parsed Order history page.
        :param config: The config providing the selectors.
        :return: ``True`` if any Order card on the page is encrypted.
        """
        return any(cls._is_csd_encrypted(order_tag, config)
                   for order_tag in select(parsed, config.selectors.ORDER_HISTORY_ENTITY_SELECTOR))

    @classmethod
    def _parse_orders(cls,
                      parsed: Tag,
                      config: AmazonOrdersConfig,
                      start_index: int) -> List[Tag]:
        """
        Select the Order cards from an Order history page, gating an empty page on the page's own Order
        count so a spent window can be told apart from a page that failed to render.

        :param parsed: The parsed Order history page.
        :param config: The config providing the selectors.
        :param start_index: The index of the first Order on the page within its window.
        :return: The Order card tags, or an empty list when the count confirms the window is spent.
        """
        order_tags = select(parsed, config.selectors.ORDER_HISTORY_ENTITY_SELECTOR)

        if any(cls._is_csd_encrypted(order_tag, config) for order_tag in order_tags):
            raise AmazonOrdersEncryptedPageError("Could not parse Order history. Amazon served the page with its "
                                                 "Order cards encrypted; the same URL with disableCsd=no-js renders "
                                                 "them readable.")

        if not order_tags:
            order_count = cls._parse_order_count(
                select_one(parsed, config.selectors.ORDER_HISTORY_COUNT_SELECTOR), config)

            if order_count is None or order_count > start_index:
                raise AmazonOrdersError("Could not parse Order history. Check if Amazon changed the HTML.")

        return order_tags

    @staticmethod
    def _parse_order_details(parsed: Tag,
                             config: AmazonOrdersConfig,
                             order_number: Optional[str] = None,
                             clone: Optional[Order] = None) -> Optional[Order]:
        """
        Build an Order from an Order details page, leaving the not-found policy to the caller.

        :param parsed: The parsed Order details page.
        :param config: The config providing the selectors and entity classes.
        :param order_number: The Order ID to fall back on when the page does not identify itself.
        :param clone: A partially populated version of the Order, if one was already fetched.
        :return: The parsed Order, or ``None`` if the details entity was not on the page.
        """
        order_details_tag = select_one(parsed, config.selectors.ORDER_DETAILS_ENTITY_SELECTOR)

        if not order_details_tag:
            return None

        return config.order_cls(order_details_tag, config, full_details=True, clone=clone,
                                order_number=order_number)

    @staticmethod
    def _parse_tracking(parsed: Tag,
                        config: AmazonOrdersConfig) -> Optional[Tracking]:
        """
        Build a Tracking from a package tracking page.

        :param parsed: The parsed package tracking page.
        :param config: The config providing the selectors.
        :return: The parsed Tracking, or ``None`` if the page is not a package tracking page.
        """
        tracking_tag = select_one(parsed, config.selectors.TRACKING_ENTITY_SELECTOR)

        if not tracking_tag:
            return None

        return Tracking(tracking_tag, config)

    @staticmethod
    def _parse_invoices(parsed: Tag,
                        config: AmazonOrdersConfig,
                        order_number: Optional[str] = None) -> List[Invoice]:
        """
        Build the Invoices from an invoice list, the Printable Order Summary first.

        :param parsed: The parsed invoice list.
        :param config: The config providing the selectors.
        :param order_number: The Order number the invoice list belongs to.
        :return: The parsed Invoices.
        """
        summary_tag = select_one(parsed, config.selectors.INVOICE_ORDER_SUMMARY_ENTITY_SELECTOR)
        summaries = ([Invoice(summary_tag, config, order_number=order_number,
                              format=config.constants.INVOICE_HTML_FORMAT)] if summary_tag else [])

        return summaries + [Invoice(invoice_tag, config, order_number=order_number,
                                    format=config.constants.INVOICE_PDF_FORMAT)
                            for invoice_tag in select(parsed, config.selectors.INVOICE_PDF_ENTITY_SELECTOR)]

    def _fetch_orders_page(self,
                           url: str,
                           index: int) -> AmazonSessionResponse:
        """
        Fetch an Order history page, re-requesting it once as Amazon's no-JavaScript fallback (``disableCsd=no-js``)
        if its Order cards were served encrypted.

        :param url: The Order history page URL.
        :param index: The index to resume from, for the error's ``meta``.
        :return: The page's response.
        :raises AmazonOrdersEncryptedPageError: If the fallback's Order cards are encrypted too.
        """
        constants = self.config.constants
        # The fallback never carries over from the previous page
        url = util.with_query_param(url, constants.DISABLE_CSD_QUERY_PARAM, None)

        page_response = self.amazon_session.get(url)
        self.amazon_session.check_response(page_response, meta={"index": index})

        if self._has_csd_encrypted_orders(page_response.parsed, self.config):
            fallback_url = util.with_query_param(url, constants.DISABLE_CSD_QUERY_PARAM, constants.DISABLE_CSD_NO_JS)
            logger.debug(f"Order history page was served encrypted, requesting its no-JavaScript fallback: "
                         f"{fallback_url}")
            page_response = self.amazon_session.get(fallback_url)
            self.amazon_session.check_response(page_response, meta={"index": index})

            if self._has_csd_encrypted_orders(page_response.parsed, self.config):
                raise AmazonOrdersEncryptedPageError("Could not parse Order history. Amazon served the page and its "
                                                     "no-JavaScript fallback with the Order cards encrypted.",
                                                     meta={"index": index})

        return page_response

    async def _build_orders_async(self,
                                  next_page: Optional[str],
                                  keep_paging: bool,
                                  full_details: bool,
                                  current_index: int,
                                  limit: Optional[int] = None,
                                  progress: Optional[Callable[[int], None]] = None,
                                  progress_with_total: Optional[Callable[[int, Optional[int]], None]] = None,
                                  total_known: bool = False
                                  ) -> Tuple[List[Order], Optional[str], int, List[FamilyMember]]:
        order_builds: List[Tuple[Tag, int]] = []
        household_members: List[FamilyMember] = []
        start_index = current_index
        orders_before_start_on_page = current_index % self.config.constants.ORDER_HISTORY_PAGE_SIZE

        while next_page and (limit is None or len(order_builds) < limit):
            page_response = self._fetch_orders_page(next_page, current_index)
            if not household_members:
                household_members = self._parse_family_members(page_response.parsed, self.config)

            order_tags = self._parse_orders(page_response.parsed, self.config,
                                            current_index - orders_before_start_on_page)

            if not order_tags:
                next_page = None
                break

            for order_tag in order_tags[orders_before_start_on_page:]:
                order_builds.append((order_tag, current_index))

                current_index += 1
            orders_before_start_on_page = 0

            next_page = None
            if keep_paging:
                next_page_tag = select_one(page_response.parsed,
                                           self.config.selectors.NEXT_PAGE_LINK_SELECTOR)
                if next_page_tag:
                    next_page = util.resolve_site_url(str(next_page_tag["href"]),
                                                      self.config.constants.BASE_URL)
                else:
                    logger.debug("No next page")
            else:
                logger.debug("keep_paging is False, not paging")

            if progress:
                progress(len(order_builds))
            if progress_with_total:
                order_count = self._parse_order_count(
                    select_one(page_response.parsed, self.config.selectors.ORDER_HISTORY_COUNT_SELECTOR),
                    self.config) if total_known else None
                progress_with_total(len(order_builds),
                                    self._expected_total(order_count, start_index, len(order_builds), limit,
                                                         bool(next_page)))

        if not order_builds:
            return [], next_page, current_index, household_members

        loop = asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.config.thread_pool_size) as pool:
            try:
                orders = await asyncio.gather(
                    *(loop.run_in_executor(pool, self._build_order, tag, full_details, index)
                      for tag, index in order_builds))
            except BaseException:
                pool.shutdown(cancel_futures=True)
                raise
        return orders, next_page, current_index, household_members

    @staticmethod
    def _expected_total(order_count: Optional[int],
                        start_index: int,
                        found: int,
                        limit: Optional[int],
                        has_next_page: bool) -> Optional[int]:
        """
        The number of Orders a fetch is expected to find in total, so it never reads below what's already found, and
        is exactly what was found once the last page is in.

        :param order_count: The Order count Amazon shows on the history page, if known.
        :param start_index: The index the fetch started from.
        :param found: The number of Orders found so far.
        :param limit: The number of Orders the fetch stops at, if any.
        :param has_next_page: Whether another page will be fetched.
        :return: The expected total, or ``None`` if it isn't known.
        """
        if order_count is None:
            return None
        if not has_next_page:
            return found

        expected = max(order_count - start_index, found)
        if limit is not None:
            expected = min(expected, max(limit, found))

        return expected

    def _build_order(self,
                     order_tag: Tag,
                     full_details: bool,
                     current_index: int) -> Order:
        order: Order = self.config.order_cls(order_tag, self.config, index=current_index)

        if full_details:
            if order.is_whole_foods:
                link = (util.resolve_site_url(order.order_details_link, self.config.constants.BASE_URL)
                        if order.order_details_link else None)
                if link and self._is_whole_foods_details_url(link):
                    details_response = self.amazon_session.get(link)
                    self.amazon_session.check_response(details_response, meta={"index": order.index})
                    order = self._get_whole_foods_order(details_response, order_number=order.order_number,
                                                        clone=order)
                else:
                    logger.warning(f"Order {order.order_number} is a Whole Foods Market order whose details "
                                   f"page could not be located, so it was left partially populated.")
            elif len(select(order.parsed, self.config.selectors.ORDER_SKIP_ITEMS)) > 0:
                logger.warning(f"Order {order.order_number} was partially populated, "
                               f"since it is an unsupported Order type.")
            elif not order.order_number:
                logger.warning(f"Order at index {current_index} was partially populated, "
                               f"since its order number could not be parsed from the history page.")
            else:
                order = self.get_order(order.order_number, clone=order)

        return order

    def _is_whole_foods_details_url(self,
                                    url: str) -> bool:
        """Whether the URL's path is a Whole Foods Market Order details page."""
        path = urlsplit(url).path
        return any(route in path for route in self.config.constants.WHOLE_FOODS_DETAILS_ROUTES)

    def _get_whole_foods_order(self,
                               details_response: AmazonSessionResponse,
                               order_number: Optional[str] = None,
                               clone: Optional[Order] = None) -> Order:
        """Builds an Order from an already-fetched Whole Foods Market details page response."""
        order = self._parse_order_details(details_response.parsed, self.config, order_number=order_number,
                                          clone=clone)

        if not order:
            if clone:
                logger.warning(f"Could not parse Whole Foods Market details for Order {clone.order_number}, "
                               f"so it was left partially populated.")
                return clone

            raise AmazonOrdersError(f"Could not parse Whole Foods Market details for Order {order_number}. "
                                    f"Check if Amazon changed the HTML.")

        return order
