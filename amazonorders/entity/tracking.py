# SPDX-License-Identifier: MIT

import logging
import re
from typing import List, Optional

from amazonauth.util import select, select_one
from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable
from amazonorders.entity.tracking_event import TrackingEvent

logger = logging.getLogger(__name__)


class Tracking(Parsable):
    """
    The carrier tracking of an Amazon :class:`~amazonorders.entity.shipment.Shipment`, parsed from the
    page its :attr:`~amazonorders.entity.shipment.Shipment.tracking_link` points to. See
    :func:`~amazonorders.orders.AmazonOrders.get_tracking`.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        super().__init__(parsed, config)

        #: The carrier the page names, e.g. ``UPS``, or ``None`` when it names none (the "Delivery Info" layout).
        self.carrier: Optional[str] = self.safe_parse(self._parse_carrier)
        #: The carrier's tracking number, e.g. ``1Z999AA10123456784`` or ``TBA000000000000``. Always a ``str``,
        #: since many (e.g. USPS) are all digits and may have leading zeros.
        self.tracking_number: Optional[str] = self.safe_parse(self._parse_tracking_number)
        #: The scans in the page's history, in the order the page lists them (newest first). Empty when the page
        #: shows no scan history (the status-only and not-shipped layouts). Each scan's
        #: :attr:`~amazonorders.entity.tracking_event.TrackingEvent.date` is the day as the page writes it, without
        #: a year.
        self.events: List[TrackingEvent] = self._parse_events()

    def __repr__(self) -> str:
        return f"<Tracking: \"{self.carrier} {self.tracking_number}\">"

    def __str__(self) -> str:  # pragma: no cover
        return f"Tracking: {self.carrier} {self.tracking_number}"

    def _parse_tracking_number(self) -> Optional[str]:
        tag = select_one(self.parsed, self.config.selectors.FIELD_TRACKING_NUMBER_SELECTOR)
        if not tag:
            return None

        value = tag.text.strip()
        prefix = self.config.selectors.FIELD_TRACKING_NUMBER_PREFIX
        if prefix and prefix in value:
            value = value.split(prefix, 1)[1].strip()
        return value or None

    def _parse_events(self) -> List[TrackingEvent]:
        selectors = self.config.selectors
        headers = select(self.parsed, selectors.FIELD_TRACKING_EVENT_DATE_HEADER_SELECTOR)
        header_ids = {id(header) for header in headers}

        events: List[TrackingEvent] = []
        for header in headers:
            date_tag = select_one(header, selectors.FIELD_TRACKING_EVENT_DATE_SELECTOR)
            date = (" ".join(date_tag.text.split()) or None) if date_tag else None
            # The scans of a day follow its heading as siblings, up to the next heading
            for row in header.find_next_siblings():
                if id(row) in header_ids:
                    break
                if select_one(row, selectors.FIELD_TRACKING_EVENT_MESSAGE_SELECTOR):
                    events.append(TrackingEvent(row, self.config, date=date))

        return events

    def _parse_carrier(self) -> Optional[str]:
        value = self.simple_parse(self.config.selectors.FIELD_TRACKING_CARRIER_SELECTOR)
        if not value:
            return None

        return re.sub(self.config.selectors.FIELD_TRACKING_CARRIER_REGEX, "", str(value),
                      flags=re.IGNORECASE).strip() or None
