# SPDX-License-Identifier: MIT

import logging
import re
from datetime import date
from typing import Optional, TypeVar

from amazonauth.util import select
from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable
from amazonorders.entity.seller import Seller
from amazonorders.exception import AmazonOrdersEntityError

logger = logging.getLogger(__name__)

ItemEntity = TypeVar("ItemEntity", bound="Item")


class Item(Parsable):
    """
    An Item in an Amazon :class:`~amazonorders.entity.order.Order`. If desired fields are populated as ``None``,
    ensure ``full_details`` is ``True`` when retrieving the Order (for instance, with
    :func:`~amazonorders.orders.AmazonOrders.get_orders`), since by default it is ``False`` (it will slow
    down querying).
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The Item title.
        self.title: str = self.safe_parse(self._parse_title)
        #: The Item link. ``None`` for items without an Amazon detail page (e.g. some Whole Foods Market line
        #: items).
        self.link: Optional[str] = self.safe_simple_parse(selector=self.config.selectors.FIELD_ITEM_LINK_SELECTOR,
                                                          attr_name="href")
        #: The product ASIN, derived from :attr:`link`; ``None`` when the link is not a product page.
        self.asin: Optional[str] = self.safe_parse(self._parse_asin)
        #: The Item price.
        self.price: Optional[float] = self.to_currency(
            self.safe_simple_parse(selector=self.config.selectors.FIELD_ITEM_PRICE_SELECTOR)
        )
        #: The Item Seller.
        self.seller: Optional[Seller] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ITEM_SELLER_SELECTOR,
            text_contains=self.config.selectors.FIELD_ITEM_SELLER_TEXT,
            wrap_tag=Seller)
        #: The Item condition.
        self.condition: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ITEM_TAG_ITERATOR_SELECTOR,
            prefix_split=self.config.selectors.FIELD_ITEM_CONDITION_PREFIX)
        #: The Item return eligible date.
        self.return_eligible_date: Optional[date] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ITEM_RETURN_SELECTOR,
            text_contains=self.config.selectors.FIELD_ITEM_RETURN_TEXT,
            parse_date=True)
        #: The Item's Subscribe & Save delivery frequency (e.g. "Every 2 months"), ``None`` if it isn't a subscription.
        self.subscription_frequency: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ITEM_SUBSCRIPTION_FREQUENCY_SELECTOR,
            prefix_split=self.config.selectors.FIELD_ITEM_SUBSCRIPTION_FREQUENCY_PREFIX)
        #: The Item image URL.
        self.image_link: Optional[str] = self.safe_simple_parse(
            selector=self.config.selectors.FIELD_ITEM_IMG_LINK_SELECTOR,
            attr_name="src")
        #: The Item quantity. ``None`` when the page shows none, and for items sold by weight (e.g. Whole Foods), which
        #: have no whole-unit count.
        self.quantity: Optional[int] = self.safe_parse(self._parse_quantity)

    def __repr__(self) -> str:
        return f"<Item: \"{self.title}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Item: {self.title}"

    def __lt__(self,
               other: ItemEntity) -> bool:
        return (self.title or "") < (other.title or "")

    def _parse_title(self) -> Optional[str]:
        title = self.simple_parse(self.config.selectors.FIELD_ITEM_TITLE_SELECTOR)
        if title is None:
            title = self.simple_parse(self.config.selectors.FIELD_ITEM_IMAGE_GRID_TITLE_SELECTOR, attr_name="alt")

        if title is None:
            err_msg = ("Item.title could not be parsed, but it's required. "
                       "Check if Amazon changed the HTML")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersEntityError(f"{err_msg} or set warn_on_missing_required_field=True in config.")

            logger.warning(f"{err_msg}.")

        return title

    def _parse_asin(self) -> Optional[str]:
        if not self.link:
            return None
        # ASIN only appears in the product URL path (/dp/, /gp/product/); no keyed attribute exists on order pages.
        match = re.search(r"/(?:dp|gp/product|product)/([A-Z0-9]{10})(?:[/?]|$)", self.link)
        return match.group(1) if match else None

    def _parse_quantity(self) -> Optional[int]:
        for tag in select(self.parsed, self.config.selectors.FIELD_ITEM_QUANTITY_SELECTOR):
            quantity = self.config.constants.parse_count(tag.text, r"^\s*{count}\s*$")
            if quantity is not None:
                return quantity

        # Whole Foods Market line items render quantity as "Qty: 1" (a whole count) or "Qty: 0.31 lb"
        # (sold by weight, which has no integer quantity).
        for tag in select(self.parsed, self.config.selectors.FIELD_ITEM_WHOLE_FOODS_QUANTITY_SELECTOR):
            quantity = self.config.constants.parse_count(tag.get_text(strip=True),
                                                         self.config.selectors.FIELD_ITEM_WHOLE_FOODS_QUANTITY_REGEX)
            if quantity is not None:
                return quantity

        return None
