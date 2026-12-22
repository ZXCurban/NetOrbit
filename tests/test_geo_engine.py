from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from netorbit.cli import build_parser  # noqa: E402
from netorbit.geo_engine import GeoEngine  # noqa: E402
from netorbit.models import GeoPoint, GeoResult  # noqa: E402

IP2LOCATION_PAYLOAD = {
    "ip": "8.8.8.8", "country_name": "United States of America",
    "city_name": "Mountain View", "latitude": 37.38605, "longitude": -122.08385,
}
IP_API_PAYLOAD = {
    "status": "success", "country": "United States", "city": "Ashburn",
    "lat": 39.03, "lon": -77.5, "query": "8.8.8.8",
}

class GeoEngineProviderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("IP2LOCATION_API_KEY", None)

    def tearDown(self) -> None:
        self.env.stop()

    def test_default_provider_is_ip_api(self) -> None:
        geo = GeoEngine()
        self.assertEqual(geo.provider, "ip-api")
        with patch.object(GeoEngine, "_get_json", return_value=IP_API_PAYLOAD) as get_json:
            result = geo.lookup("8.8.8.8")
        get_json.assert_called_once_with(geo.endpoint.format(ip="8.8.8.8"))
        self.assertEqual(result, GeoResult("8.8.8.8", GeoPoint(39.03, -77.5), "United States", "Ashburn"))

    def test_ip2location_keyless_lookup(self) -> None:
        geo = GeoEngine(provider="ip2location")
        with patch.object(GeoEngine, "_get_json", return_value=IP2LOCATION_PAYLOAD) as get_json:
            result = geo.lookup("8.8.8.8")
        get_json.assert_called_once_with("https://api.ip2location.io/?ip=8.8.8.8")
        self.assertEqual(
            result,
            GeoResult("8.8.8.8", GeoPoint(37.38605, -122.08385), "United States of America", "Mountain View"),
        )

    def test_ip2location_api_key_from_argument(self) -> None:
        os.environ["IP2LOCATION_API_KEY"] = "env-key"
        geo = GeoEngine(provider="ip2location", api_key="flag-key")
        with patch.object(GeoEngine, "_get_json", return_value=IP2LOCATION_PAYLOAD) as get_json:
            geo.lookup("8.8.8.8")
        get_json.assert_called_once_with("https://api.ip2location.io/?ip=8.8.8.8&key=flag-key")

    def test_ip2location_api_key_from_env(self) -> None:
        os.environ["IP2LOCATION_API_KEY"] = "env-key"
        geo = GeoEngine(provider="ip2location")
        with patch.object(GeoEngine, "_get_json", return_value=IP2LOCATION_PAYLOAD) as get_json:
            geo.lookup("8.8.8.8")
        get_json.assert_called_once_with("https://api.ip2location.io/?ip=8.8.8.8&key=env-key")

    def test_ip2location_lookup_self(self) -> None:
        geo = GeoEngine(provider="ip2location", api_key="flag-key")
        with patch.object(GeoEngine, "_get_json", return_value=IP2LOCATION_PAYLOAD) as get_json:
            result = geo.lookup_self()
        get_json.assert_called_once_with("https://api.ip2location.io/?key=flag-key")
        self.assertEqual(result.point, GeoPoint(37.38605, -122.08385))

    def test_ip2location_error_response(self) -> None:
        geo = GeoEngine(provider="ip2location")
        error = {"error": {"error_code": 10000, "error_message": "Invalid API key."}}
        with patch.object(GeoEngine, "_get_json", return_value=error):
            self.assertIsNone(geo.lookup("8.8.8.8"))

    def test_invalid_provider_and_cli_flags(self) -> None:
        with self.assertRaises(ValueError):
            GeoEngine(provider="unknown")
        self.assertEqual(build_parser().parse_args([]).geo_provider, "ip-api")
        args = build_parser().parse_args(["--geo-provider", "ip2location", "--ip2location-key", "flag-key"])
        self.assertEqual((args.geo_provider, args.ip2location_key), ("ip2location", "flag-key"))

