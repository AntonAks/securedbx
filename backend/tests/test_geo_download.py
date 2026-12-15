"""Download and metadata handlers enforce the country allowlist."""

import json
import time
from unittest.mock import patch

from lambdas.download.handler import handler as download_handler
from lambdas.get_metadata.handler import handler as metadata_handler


def _event(file_id="abcd1234", country=None):
    headers = {} if country is None else {"CloudFront-Viewer-Country": country}
    return {
        "body": json.dumps({}),
        "headers": headers,
        "pathParameters": {"file_id": file_id},
        "requestContext": {"identity": {"sourceIp": "1.2.3.4"}},
    }


def _parse_response(response: dict) -> tuple[int, dict]:
    return response["statusCode"], json.loads(response["body"])


def _record(**overrides):
    record = {
        "file_id": "abcd1234",
        "content_type": "text",
        "encrypted_text": "ZW5jcnlwdGVk",
        "file_size": 10,
        "expires_at": int(time.time()) + 3600,
        "downloaded": False,
        "access_mode": "one_time",
        "allowed_countries": ["UA"],
    }
    record.update(overrides)
    return record


class TestDownloadGeoEnforcement:
    def test_blocked_country_returns_403_with_code(self):
        with patch("lambdas.download.handler.get_file_record", return_value=_record()):
            response = download_handler(_event(country="DE"), None)
        status, body = _parse_response(response)
        assert status == 403
        assert body["code"] == "country_not_allowed"

    def test_blocked_attempt_does_not_reserve_the_secret(self):
        """A blocked viewer must not burn a one-time secret."""
        with (
            patch("lambdas.download.handler.get_file_record", return_value=_record()),
            patch("lambdas.download.handler.reserve_download") as reserve,
        ):
            download_handler(_event(country="DE"), None)
        reserve.assert_not_called()

    def test_blocked_attempt_does_not_increment_vault_count(self):
        with (
            patch(
                "lambdas.download.handler.get_file_record",
                return_value=_record(access_mode="multi"),
            ),
            patch("lambdas.download.handler.increment_vault_download") as increment,
        ):
            download_handler(_event(country="DE"), None)
        increment.assert_not_called()

    def test_missing_country_header_is_blocked(self):
        with patch("lambdas.download.handler.get_file_record", return_value=_record()):
            response = download_handler(_event(), None)
        status, _ = _parse_response(response)
        assert status == 403

    def test_allowed_country_proceeds(self):
        with (
            patch("lambdas.download.handler.get_file_record", return_value=_record()),
            patch("lambdas.download.handler.reserve_download", return_value=_record()) as reserve,
        ):
            response = download_handler(_event(country="UA"), None)
        status, body = _parse_response(response)
        assert status == 200
        assert body["encrypted_text"] == "ZW5jcnlwdGVk"
        reserve.assert_called_once()

    def test_unrestricted_record_proceeds_without_header(self):
        unrestricted = _record()
        del unrestricted["allowed_countries"]
        with (
            patch("lambdas.download.handler.get_file_record", return_value=unrestricted),
            patch("lambdas.download.handler.reserve_download", return_value=unrestricted),
        ):
            response = download_handler(_event(), None)
        status, _ = _parse_response(response)
        assert status == 200

    def test_refusal_does_not_name_allowed_countries(self):
        with patch(
            "lambdas.download.handler.get_file_record",
            return_value=_record(allowed_countries=["UA", "PL"]),
        ):
            response = download_handler(_event(country="DE"), None)
        _, body = _parse_response(response)
        assert "UA" not in body["error"]
        assert "PL" not in body["error"]


class TestMetadataGeoEnforcement:
    def test_blocked_country_returns_403(self):
        with patch("lambdas.get_metadata.handler.get_file_record", return_value=_record()):
            response = metadata_handler(_event(country="DE"), None)
        status, body = _parse_response(response)
        assert status == 403
        assert body["code"] == "country_not_allowed"

    def test_allowed_country_returns_metadata(self):
        with patch("lambdas.get_metadata.handler.get_file_record", return_value=_record()):
            response = metadata_handler(_event(country="UA"), None)
        status, body = _parse_response(response)
        assert status == 200
        assert body["file_id"] == "abcd1234"
        assert "allowed_countries" not in body
