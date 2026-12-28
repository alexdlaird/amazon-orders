# SPDX-License-Identifier: MIT

import os

from bs4 import BeautifulSoup

from amazonorders.entity.tracking import Tracking
from amazonorders.exception import AmazonOrdersError
from amazonorders.orders import AmazonOrders
from tests.unittestcase import UnitTestCase


class TestTracking(UnitTestCase):
    def given_tracking_page(self, filename):
        with open(os.path.join(self.RESOURCES_DIR, "tracking", filename), "r", encoding="utf-8") as f:
            return f.read()

    def test_parse_tracking_carrier(self):
        # WHEN
        tracking = AmazonOrders.parse_tracking(self.given_tracking_page("progress-tracker-ups.html"), self.test_config)

        # THEN
        self.assertEqual("UPS", tracking.carrier)
        self.assertEqual("1Z999AA10123456784", tracking.tracking_number)

    def test_parse_tracking_events(self):
        # WHEN
        tracking = AmazonOrders.parse_tracking(self.given_tracking_page("progress-tracker-ups.html"), self.test_config)

        # THEN
        self.assertEqual(12, len(tracking.events))
        first, second, last = tracking.events[0], tracking.events[1], tracking.events[-1]
        self.assertEqual(("Monday, January 5", "11:02 AM", "Package delivered.", "ANYTOWN, US"),
                         (first.date, first.time, first.message, first.location))
        self.assertEqual(("Monday, January 5", "6:48 AM", "Package is out for delivery.", None),
                         (second.date, second.time, second.message, second.location))
        self.assertEqual(("Friday, January 9", None, "Package left the shipper facility", None),
                         (last.date, last.time, last.message, last.location))
        expected_dates = (["Monday, January 5"] * 3 + ["Tuesday, January 6"] * 2
                          + ["Wednesday, January 7", "Thursday, January 8"] + ["Friday, January 9"] * 5)
        self.assertEqual(expected_dates, [event.date for event in tracking.events])
        for event in tracking.events:
            self.assertEqual([], event.parse_failures)

    def test_parse_tracking_amazon_delivery(self):
        # WHEN
        tracking = AmazonOrders.parse_tracking(self.given_tracking_page("progress-tracker-amazon.html"),
                                               self.test_config)

        # THEN
        self.assertEqual("Amazon", tracking.carrier)
        self.assertEqual("TBA000000000000", tracking.tracking_number)
        self.assertEqual(12, len(tracking.events))
        self.assertEqual(("Monday, January 5", "12:28 PM", "Package delivered to reception.", "ANYTOWN, US"),
                         (tracking.events[0].date, tracking.events[0].time, tracking.events[0].message,
                          tracking.events[0].location))
        self.assertIsNone(tracking.events[5].location)
        self.assertEqual(("Tuesday, January 6", None, "Package left the shipper facility"),
                         (tracking.events[-1].date, tracking.events[-1].time, tracking.events[-1].message))

    def test_parse_tracking_status_only_page(self):
        # GIVEN
        html = self.given_tracking_page("progress-tracker-status-only.html")

        # WHEN
        tracking = AmazonOrders.parse_tracking(html, self.test_config)

        # THEN
        self.assertIsNone(tracking.carrier)
        self.assertIsNone(tracking.tracking_number)
        self.assertEqual([], tracking.events)

    def test_parse_tracking_not_shipped_page(self):
        # GIVEN
        html = self.given_tracking_page("progress-tracker-not-shipped.html")

        # WHEN
        tracking = AmazonOrders.parse_tracking(html, self.test_config)

        # THEN
        self.assertIsNone(tracking.carrier)
        self.assertIsNone(tracking.tracking_number)
        self.assertEqual([], tracking.events)

    def test_parse_tracking_to_dict(self):
        # WHEN
        tracking = AmazonOrders.parse_tracking(self.given_tracking_page("progress-tracker-ups.html"), self.test_config)

        # THEN
        serialized = tracking.to_dict()
        self.assertEqual(["carrier", "tracking_number", "events"], list(serialized))
        self.assertEqual(("UPS", "1Z999AA10123456784"), (serialized["carrier"], serialized["tracking_number"]))
        self.assertEqual(12, len(serialized["events"]))
        self.assertEqual({"date": "Monday, January 5", "time": "11:02 AM", "message": "Package delivered.",
                          "location": "ANYTOWN, US"}, serialized["events"][0])
        self.assertEqual({"date": "Friday, January 9", "message": "Package left the shipper facility"},
                         tracking.to_dict(exclude_none=True)["events"][-1])

    def test_tracking_number_all_digits_stays_text(self):
        # GIVEN
        html = self.given_tracking_page("progress-tracker-ups.html").replace("1Z999AA10123456784",
                                                                             "0094001118992231000000")

        # WHEN
        tracking = AmazonOrders.parse_tracking(html, self.test_config)

        # THEN
        self.assertEqual("0094001118992231000000", tracking.tracking_number)
        self.assertIsInstance(tracking.tracking_number, str)

    def test_tracking_fields_missing(self):
        # GIVEN
        parsed = BeautifulSoup("<div class=\"a-row pt-main-container\"></div>", self.test_config.bs4_parser)

        # WHEN
        tracking = Tracking(parsed, self.test_config)

        # THEN
        self.assertIsNone(tracking.carrier)
        self.assertIsNone(tracking.tracking_number)
        self.assertEqual([], tracking.events)

    def test_tracking_events_of_days_sharing_one_container(self):
        # GIVEN two days whose headings and scans are siblings in one container, a scan without a time element, and a
        # row that is not a scan
        parsed = BeautifulSoup("""<div class="a-row pt-main-container">
            <div class="tracking-event-date-header"><span class="tracking-event-date">Tuesday, January 6</span></div>
            <div><span class="tracking-event-time">9:00 AM</span><span class="tracking-event-message">Delivered</span>
                 <span class="tracking-event-location">ANYTOWN, US</span></div>
            <div class="tracking-event-timezoneLabel">Times are shown in the local timezone.</div>
            <div class="tracking-event-date-header"><span class="tracking-event-date">Monday, January 5</span></div>
            <div><span class="tracking-event-message">Shipped</span></div>
        </div>""", self.test_config.bs4_parser)

        # WHEN
        tracking = Tracking(parsed, self.test_config)

        # THEN
        self.assertEqual([("Tuesday, January 6", "9:00 AM", "Delivered", "ANYTOWN, US"),
                          ("Monday, January 5", None, "Shipped", None)],
                         [(event.date, event.time, event.message, event.location) for event in tracking.events])

    def test_parse_tracking_not_a_tracking_page(self):
        # WHEN
        with self.assertRaises(AmazonOrdersError) as cm:
            AmazonOrders.parse_tracking("<html><body><p>Something else</p></body></html>", self.test_config)

        # THEN
        self.assertIn("Could not parse package tracking", str(cm.exception))
