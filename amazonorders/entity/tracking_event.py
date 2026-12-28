# SPDX-License-Identifier: MIT

import logging
from typing import Optional

from amazonauth.util import select_one
from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable

logger = logging.getLogger(__name__)


class TrackingEvent(Parsable):
    """
    One scan in the history on a package tracking page, an entry of
    :attr:`~amazonorders.entity.tracking.Tracking.events`.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig,
                 date: Optional[str] = None) -> None:
        super().__init__(parsed, config)

        #: The day of the scan as the page writes it in the heading above it, e.g. ``Monday, January 5``. It stays
        #: text because the page gives no year.
        self.date: Optional[str] = date
        #: The time of the scan as the page writes it, e.g. ``11:02 AM``, or ``None`` on a row without one.
        self.time: Optional[str] = self.safe_parse(self._parse_time)
        #: What happened, e.g. ``Package delivered.``
        self.message: Optional[str] = self.safe_parse(self._parse_message)
        #: Where it happened, e.g. ``ANYTOWN, US``, or ``None`` when the page leaves it blank.
        self.location: Optional[str] = self.safe_parse(self._parse_location)

    def __repr__(self) -> str:
        return f"<TrackingEvent: \"{self.date} {self.time}: {self.message}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"TrackingEvent: {self.date} {self.time}: {self.message}"

    def _text(self, selector: str) -> Optional[str]:
        tag = select_one(self.parsed, selector)
        if not tag:
            return None

        return " ".join(tag.text.split()) or None

    def _parse_time(self) -> Optional[str]:
        return self._text(self.config.selectors.FIELD_TRACKING_EVENT_TIME_SELECTOR)

    def _parse_message(self) -> Optional[str]:
        return self._text(self.config.selectors.FIELD_TRACKING_EVENT_MESSAGE_SELECTOR)

    def _parse_location(self) -> Optional[str]:
        return self._text(self.config.selectors.FIELD_TRACKING_EVENT_LOCATION_SELECTOR)
