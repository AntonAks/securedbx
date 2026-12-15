"""PIN handlers enforce the country allowlist before touching PIN state."""

import json
import time
from unittest.mock import patch

from lambdas.pin_initiate.handler import handler as pin_initiate_handler
from lambdas.pin_verify.handler import handler as pin_verify_handler


def _event(body: dict, country=None):
    headers = {} if country is None else {"CloudFront-Viewer-Country": country}
    return {
        "body": json.dumps(body),
        "headers": headers,
        "requestContext": {"identity": {"sourceIp": "1.2.3.4"}},
    }


def _parse_response(response: dict) -> tuple[int, dict]:
    return response["statusCode"], json.loads(response["body"])


def _pin_record(**overrides):
    record = {
        "file_id": "482973",
        "content_type": "text",
        "encrypted_text": "ZW5jcnlwdGVk",
        "file_size": 10,
        "expires_at": int(time.time()) + 3600,
        "downloaded": False,
        "access_mode": "pin",
        "salt": "c2FsdA==",
        "attempts_left": 3,
        "allowed_countries": ["UA"],
    }
    record.update(overrides)
    return record


class TestPinVerifyGeoEnforcement:
    def test_blocked_country_returns_403(self):
        with patch("lambdas.pin_verify.handler.get_file_record", return_value=_pin_record()):
            response = pin_verify_handler(
                _event({"file_id": "482973", "pin": "7a2B"}, country="DE"), None
            )
        status, body = _parse_response(response)
        assert status == 403
        assert body["code"] == "country_not_allowed"

    def test_blocked_attempt_does_not_consume_a_pin_attempt(self):
        """Otherwise a blocked viewer could lock out the legitimate recipient."""
        with (
            patch("lambdas.pin_verify.handler.get_file_record", return_value=_pin_record()),
            patch("lambdas.pin_verify.handler.verify_pin_and_download") as verify,
        ):
            pin_verify_handler(_event({"file_id": "482973", "pin": "0000"}, country="DE"), None)
        verify.assert_not_called()

    def test_missing_country_header_is_blocked(self):
        with patch("lambdas.pin_verify.handler.get_file_record", return_value=_pin_record()):
            response = pin_verify_handler(_event({"file_id": "482973", "pin": "7a2B"}), None)
        status, _ = _parse_response(response)
        assert status == 403

    def test_allowed_country_proceeds_to_pin_verification(self):
        with (
            patch("lambdas.pin_verify.handler.get_file_record", return_value=_pin_record()),
            patch(
                "lambdas.pin_verify.handler.verify_pin_and_download",
                return_value=_pin_record(),
            ) as verify,
            patch("lambdas.pin_verify.handler.increment_download_counter"),
        ):
            response = pin_verify_handler(
                _event({"file_id": "482973", "pin": "7a2B"}, country="UA"), None
            )
        status, body = _parse_response(response)
        assert status == 200
        assert body["encrypted_text"] == "ZW5jcnlwdGVk"
        verify.assert_called_once()

    def test_unrestricted_record_proceeds_without_header(self):
        unrestricted = _pin_record()
        del unrestricted["allowed_countries"]
        with (
            patch("lambdas.pin_verify.handler.get_file_record", return_value=unrestricted),
            patch(
                "lambdas.pin_verify.handler.verify_pin_and_download",
                return_value=unrestricted,
            ),
            patch("lambdas.pin_verify.handler.increment_download_counter"),
        ):
            response = pin_verify_handler(_event({"file_id": "482973", "pin": "7a2B"}), None)
        status, _ = _parse_response(response)
        assert status == 200

    def test_missing_record_still_returns_404(self):
        with patch("lambdas.pin_verify.handler.get_file_record", return_value=None):
            response = pin_verify_handler(
                _event({"file_id": "482973", "pin": "7a2B"}, country="UA"), None
            )
        status, _ = _parse_response(response)
        assert status == 404


class TestPinInitiateGeoEnforcement:
    def test_blocked_country_returns_403(self):
        with patch("lambdas.pin_initiate.handler.get_file_record", return_value=_pin_record()):
            response = pin_initiate_handler(_event({"file_id": "482973"}, country="DE"), None)
        status, body = _parse_response(response)
        assert status == 403
        assert body["code"] == "country_not_allowed"

    def test_blocked_attempt_does_not_open_a_session(self):
        """session_expires lives on the record, so an opened session would be
        usable by anyone who knows the 6 digits."""
        with (
            patch("lambdas.pin_initiate.handler.get_file_record", return_value=_pin_record()),
            patch("lambdas.pin_initiate.handler.initiate_pin_session") as initiate,
        ):
            pin_initiate_handler(_event({"file_id": "482973"}, country="DE"), None)
        initiate.assert_not_called()

    def test_allowed_country_opens_a_session(self):
        with (
            patch("lambdas.pin_initiate.handler.get_file_record", return_value=_pin_record()),
            patch(
                "lambdas.pin_initiate.handler.initiate_pin_session",
                return_value={"session_expires": 1, "attempts_left": 3},
            ) as initiate,
        ):
            response = pin_initiate_handler(_event({"file_id": "482973"}, country="UA"), None)
        status, _ = _parse_response(response)
        assert status == 200
        initiate.assert_called_once()
