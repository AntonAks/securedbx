"""Upload handlers accept and persist a country allowlist."""

import json
from unittest.mock import patch

from lambdas.upload_init.handler import handler as upload_init_handler


def _make_event(body: dict) -> dict:
    return {
        "body": json.dumps(body),
        "headers": {},
        "requestContext": {"identity": {"sourceIp": "127.0.0.1"}},
    }


def _parse_response(response: dict) -> tuple[int, dict]:
    return response["statusCode"], json.loads(response["body"])


def _text_body(**overrides) -> dict:
    body = {
        "content_type": "text",
        "encrypted_text": "ZW5jcnlwdGVk",
        "ttl": "1h",
    }
    body.update(overrides)
    return body


class TestUploadInitAllowedCountries:
    def test_invalid_code_returns_400_before_any_write(self):
        with patch("lambdas.upload_init.handler.create_file_record") as create:
            response = upload_init_handler(_make_event(_text_body(allowed_countries=["UK"])), None)
        status, body = _parse_response(response)
        assert status == 400
        assert "Unknown country code" in body["error"]
        create.assert_not_called()

    def test_valid_codes_are_passed_to_the_record(self):
        with (
            patch("lambdas.upload_init.handler.hash_ip_secure", return_value="iphash"),
            patch(
                "lambdas.upload_init.handler.generate_unique_file_id",
                return_value="abcd1234",
            ),
            patch("lambdas.upload_init.handler.create_file_record") as create,
        ):
            response = upload_init_handler(
                _make_event(_text_body(allowed_countries=["ua", "pl"])), None
            )
        status, _ = _parse_response(response)
        assert status == 200
        assert create.call_args.kwargs["allowed_countries"] == ["UA", "PL"]

    def test_absent_field_passes_empty_list(self):
        with (
            patch("lambdas.upload_init.handler.hash_ip_secure", return_value="iphash"),
            patch(
                "lambdas.upload_init.handler.generate_unique_file_id",
                return_value="abcd1234",
            ),
            patch("lambdas.upload_init.handler.create_file_record") as create,
        ):
            response = upload_init_handler(_make_event(_text_body()), None)
        status, _ = _parse_response(response)
        assert status == 200
        assert create.call_args.kwargs["allowed_countries"] == []


class TestCreateFileRecordAllowedCountries:
    """The attribute is only written when non-empty, so existing records and
    unrestricted uploads keep exactly the shape they have today."""

    def test_attribute_omitted_when_empty(self):
        from shared.dynamo import create_file_record

        with patch("shared.dynamo.get_table") as get_table:
            create_file_record(
                table_name="t",
                file_id="abcd1234",
                file_size=10,
                expires_at=1,
                ip_hash="h",
                content_type="text",
                encrypted_text="x",
                allowed_countries=[],
            )
            item = get_table.return_value.put_item.call_args.kwargs["Item"]
        assert "allowed_countries" not in item

    def test_attribute_written_when_present(self):
        from shared.dynamo import create_file_record

        with patch("shared.dynamo.get_table") as get_table:
            create_file_record(
                table_name="t",
                file_id="abcd1234",
                file_size=10,
                expires_at=1,
                ip_hash="h",
                content_type="text",
                encrypted_text="x",
                allowed_countries=["UA"],
            )
            item = get_table.return_value.put_item.call_args.kwargs["Item"]
        assert item["allowed_countries"] == ["UA"]

    def test_pin_record_writes_the_attribute(self):
        from shared.dynamo import create_pin_file_record

        with patch("shared.dynamo.get_table") as get_table:
            create_pin_file_record(
                table_name="t",
                file_id="482973",
                file_size=10,
                expires_at=1,
                ip_hash="h",
                pin_hash="ph",
                salt="s",
                content_type="text",
                encrypted_text="x",
                allowed_countries=["UA"],
            )
            item = get_table.return_value.put_item.call_args.kwargs["Item"]
        assert item["allowed_countries"] == ["UA"]
