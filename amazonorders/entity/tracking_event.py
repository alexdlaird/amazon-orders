# SPDX-License-Identifier: MIT

import logging
from typing import Optional

from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable

logger = logging.getLogger(__name__)


class TrackingEvent(Parsable):
    """
    A scan in the history of an Amazon :class:`~amazonorders.entity.tracking.Tracking`.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig,
                 date: Optional[str] = None) -> None:
        super().__init__(parsed, config)

        #: The TrackingEvent day as the page writes it, e.g. ``Monday, January 5``. A ``str``, since the page gives no
        #: year.
        self.date: Optional[str] = date
        #: The TrackingEvent time, e.g. ``11:02 AM``, or ``None`` on a row without one.
        self.time: Optional[str] = self.safe_simple_parse(self.config.selectors.FIELD_TRACKING_EVENT_TIME_SELECTOR)
        #: The TrackingEvent message, e.g. ``Package delivered.``.
        self.message: Optional[str] = self.safe_simple_parse(
            self.config.selectors.FIELD_TRACKING_EVENT_MESSAGE_SELECTOR)
        #: The TrackingEvent location, e.g. ``ANYTOWN, US``, or ``None`` when the page leaves it blank.
        self.location: Optional[str] = self.safe_simple_parse(
            self.config.selectors.FIELD_TRACKING_EVENT_LOCATION_SELECTOR)

    def __repr__(self) -> str:
        return f"<TrackingEvent: \"{self.date} {self.time}: {self.message}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"TrackingEvent: {self.date} {self.time}: {self.message}"
