"""Unit tests for village_finder.py (offline, using mocked HTTP responses)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import village_finder


SAMPLE_INDIA_POST = [
    {
        "Status": "Success",
        "PostOffice": [
            {
                "Name": "Nalanda",
                "Pincode": "803111",
                "Block": "Silao",
                "District": "Nalanda",
                "State": "Bihar",
                "Division": "Nalanda",
                "Region": "East Region",
                "Circle": "Bihar",
                "BranchType": "Sub Post Office",
                "DeliveryStatus": "Delivery",
            },
            {
                "Name": "Sample Village",
                "Pincode": "560001",
                "Block": "Bengaluru North",
                "District": "Bengaluru",
                "State": "Karnataka",
                "Division": "Bengaluru East",
                "Region": "Bengaluru HQ",
                "Circle": "Karnataka",
                "BranchType": "Branch Post Office",
                "DeliveryStatus": "Delivery",
            },
        ],
    }
]

SAMPLE_NOMINATIM = [
    {
        "display_name": "Nalanda, Bihar, 803111, India",
        "lat": "25.1367",
        "lon": "85.4439",
        "type": "village",
        "osm_type": "node",
        "osm_id": 123456,
        "address": {
            "village": "Nalanda",
            "state_district": "Nalanda",
            "state": "Bihar",
            "postcode": "803111",
        },
    }
]


class TestVillageFinder(unittest.TestCase):
    def _mock_fetch(self, url: str, timeout: int = 12):
        if "api.postalpincode.in" in url:
            return SAMPLE_INDIA_POST
        if "nominatim.openstreetmap.org" in url:
            return SAMPLE_NOMINATIM
        raise AssertionError(f"Unexpected URL: {url}")

    def test_find_by_name_with_state_filter(self):
        with patch("village_finder._fetch_json", side_effect=self._mock_fetch):
            result = village_finder.find_village("Nalanda", state_filter="Bihar")
        self.assertEqual(len(result.post_offices), 1)
        self.assertEqual(result.post_offices[0].pincode, "803111")
        self.assertEqual(len(result.locations), 1)
        self.assertEqual(result.locations[0].latitude, "25.1367")

    def test_find_by_invalid_pincode_raises(self):
        with self.assertRaises(ValueError):
            village_finder.find_village("1234", by_pincode=True)

    def test_find_by_pincode(self):
        with patch("village_finder._fetch_json", side_effect=self._mock_fetch):
            result = village_finder.find_village("803111", by_pincode=True)
        self.assertEqual(result.query_type, "pincode")
        self.assertEqual(len(result.post_offices), 2)
        self.assertTrue(result.locations[0].google_maps_url.endswith("25.1367,85.4439"))

    def test_export_json_and_csv(self):
        with patch("village_finder._fetch_json", side_effect=self._mock_fetch):
            result = village_finder.find_village("Nalanda", state_filter="Bihar")
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "out.json"
            csv_path = Path(tmp) / "out.csv"
            village_finder.export_result(result, json_path)
            village_finder.export_result(result, csv_path)

            parsed = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(parsed["post_offices"][0]["name"], "Nalanda")
            csv_text = csv_path.read_text(encoding="utf-8")
            self.assertIn("803111", csv_text)
            self.assertIn("Bihar", csv_text)


if __name__ == "__main__":
    unittest.main()
