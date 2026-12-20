# SPDX-License-Identifier: MIT

import re
from typing import Iterable, Optional, Set
from urllib.parse import parse_qs, urlsplit

from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable


class RefundStatus(Parsable):
    """
    Evidence on a single return/refund status page. A product identifier does not establish
    the returned quantity, physical receipt or the reason for the refund.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig,
                 order_asins: Iterable[str]) -> None:
        super().__init__(parsed, config)

        #: Unique product on the page that matches the supplied Order.
        self.asin: Optional[str] = self._product(set(order_asins))
        #: Amount printed alongside a single unambiguous destination.
        self.amount: Optional[float] = None
        #: Either "card", "amazon_balance" or None.
        self.destination: Optional[str] = None
        #: The last four digits explicitly shown in the refund breakdown.
        self.payment_method_last_4: Optional[str] = None
        self._read_destination()

    def __repr__(self) -> str:
        return f"<RefundStatus: {self.destination}>"

    def _product(self, ordered: Set[str]) -> Optional[str]:
        # The product review link on the status page carries the ASIN even for truncated titles.
        candidates = set()
        for link in self.parsed.select(self.config.selectors.REFUND_PRODUCT_SELECTOR):
            url = urlsplit(str(link["href"]))
            if "review" in url.path.split("/"):
                candidates.update(parse_qs(url.query).get("asins", []))
        if len(candidates) == 1:
            asin = candidates.pop()
            if asin in ordered:
                return asin
        return None

    def _read_destination(self) -> None:
        selectors = self.config.selectors
        # Amazon renders the same breakdown in two layouts. Never sum these lines.
        texts = (" ".join(text.split()) for text in self.parsed.stripped_strings)
        lines = {text for text in texts if re.fullmatch(selectors.REFUND_DESTINATION_LINE_REGEX, text)}
        if len(lines) != 1:
            return
        match = re.fullmatch(selectors.REFUND_DESTINATION_REGEX, lines.pop())
        if not match:
            return
        amount = self.config.constants.parse_currency(match["amount"])
        if amount is not None:
            self.amount = amount
            self.payment_method_last_4 = match["digits"]
            self.destination = "card" if self.payment_method_last_4 else "amazon_balance"
