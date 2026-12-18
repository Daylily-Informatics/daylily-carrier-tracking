"""Exercise the public tracking interfaces with UPS OAuth and Track HTTP fixtures."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from requests import Response

from daylily_carrier_tracking import UnifiedTracker
from daylily_carrier_tracking.cli import main


# Public recognition example from the README. No request leaves the process.
NUMBER = "1Z5R89390357567127"
PROFILE = {
    "client_id": "example-client",
    "client_secret": "example-secret",
    "oauth_url": "https://ups.example.invalid/security/v1/oauth/token",
    "track_url": "https://ups.example.invalid/api/track/v1/details",
}


def response(body, status=200):
    reply = Response()
    reply.status_code = status
    reply._content = json.dumps(body).encode()
    return reply


def shipment(*packages, **fields):
    return response({"trackResponse": {"shipment": [{**fields, "package": list(packages)}]}})


class UpsTrackingTests(unittest.TestCase):
    def setUp(self):
        transport = patch("daylily_carrier_tracking.ups_tracker.requests.request")
        self.request = transport.start()
        self.addCleanup(transport.stop)
        self.oauth = response({"access_token": "example-token", "expires_in": "3600"})

    def test_inbound_number_with_only_current_detail_code(self):
        package = {"trackingNumber": NUMBER, "currentStatus": {"statusCode": "003"}}
        self.request.side_effect = [self.oauth, shipment(package)]
        result = UnifiedTracker(ups_config=PROFILE).track("1z 5r8939 03 57567127", include_raw=False)

        self.assertEqual(result["status"], "succeeded", result)
        self.assertEqual(result["tracking_number"], NUMBER)
        self.assertEqual(result["observations"]["delivery_status"], "003")
        self.assertEqual(result["ops_meta"]["Delivery_Status"], "003")
        self.assertNotIn("carrier_delivery_date", result["observations"])
        self.assertNotIn("raw", result)
        token, track = self.request.call_args_list
        self.assertEqual(token.args, ("POST", PROFILE["oauth_url"]))
        self.assertEqual(token.kwargs["data"], {"grant_type": "client_credentials"})
        self.assertEqual(track.args, ("GET", PROFILE["track_url"] + "/" + NUMBER))
        self.assertEqual(track.kwargs["headers"]["Authorization"], "Bearer example-token")
        self.assertEqual(track.kwargs["params"], {"returnMilestones": "true"})

    def test_latest_scan_without_gmt_is_distinct_from_current_status(self):
        # UPS's public Tracking Success example has two local scans, newest first.
        number = "1Z1442YY7229014688"
        package = {
            "trackingNumber": number,
            "deliveryDate": [{"type": "DEL", "date": "20220126"}],
            "deliveryTime": {"type": "DEL", "endTime": "163000"},
            "activity": [
                {"date": "20220126", "time": "163000",
                 "status": {"type": "D", "description": "DELIVERED "}},
                {"date": "20220126", "time": "151641",
                 "status": {"type": "M", "description": "Label created"}},
            ],
        }
        self.request.side_effect = [self.oauth, shipment(package)]
        result = UnifiedTracker(ups_config=PROFILE).track(number, include_raw=False)
        facts = result["observations"]
        self.assertEqual(facts["last_scan_status"], "DELIVERED")
        self.assertNotIn("delivery_status", facts)
        self.assertEqual(facts["carrier_delivery_date"], "2022-01-26")
        self.assertEqual(facts["delivery_local_time"], "16:30:00")
        self.assertIsNone(facts["activities"][0]["utc"])

    def test_do_not_report_an_older_scan_as_latest(self):
        package = {
            "trackingNumber": NUMBER,
            "activity": [{"status": {"type": "I"}}, {"status": {"description": "Label created"}}],
        }
        self.request.side_effect = [self.oauth, shipment(package)]
        result = UnifiedTracker(ups_config=PROFILE).track(NUMBER, include_raw=False)
        self.assertNotIn("last_scan_status", result["observations"])

    def test_cli_keeps_shipper_facts_and_prefers_description(self):
        package = {
            "trackingNumber": NUMBER,
            "currentStatus": {"description": "Delivered", "statusCode": "003"},
            "deliveryDate": [{"type": "DEL", "date": "20260210"}],
            "deliveryInformation": {"receivedBy": "Receiving", "pod": {"content": "example-proof"}},
        }
        self.request.side_effect = [self.oauth, shipment(package, userRelation=["SHIPPER"])]
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
            path = Path(directory) / "ups.yaml"
            path.write_text(json.dumps(PROFILE), encoding="utf-8")
            rc = main(["track", NUMBER, "--carrier", "ups", "--config-path", str(path), "--no-raw"])
        self.assertEqual(rc, 0)
        result = json.loads(output.getvalue())
        facts = result["observations"]
        self.assertEqual(facts["delivery_status"], "Delivered")
        self.assertEqual(facts["status_detail"]["statusCode"], "003")
        self.assertEqual(facts["carrier_delivery_date"], "2026-02-10")
        self.assertEqual(facts["account_relationships"], ["SHIPPER"])
        self.assertEqual(facts["received_by"], "Receiving")
        self.assertNotIn("example-proof", output.getvalue())
        self.assertNotIn("raw", result)

    def test_no_matching_package_cannot_supply_status(self):
        other = {"trackingNumber": "OTHER", "currentStatus": {"statusCode": "003"}}
        self.request.side_effect = [self.oauth, shipment(other)]
        result = UnifiedTracker(ups_config=PROFILE).track(NUMBER, carrier="ups")
        self.assertEqual(result["reason"], "identity_conflict")
        self.assertNotIn("observations", result)

    def test_ups_access_denial_is_a_failed_lookup(self):
        self.request.side_effect = [self.oauth, response({}, status=403)]
        result = UnifiedTracker(ups_config=PROFILE).track(NUMBER, carrier="ups")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["reason"], "access_denied")
        self.assertNotIn("observations", result)
