"""Unit tests for geo enforcement helpers - pure logic, no AWS calls."""

import pytest
from shared.exceptions import CountryNotAllowedError
from shared.security import ensure_geo_allowed, get_viewer_country


def _event(country=None, header_name="CloudFront-Viewer-Country"):
    headers = {} if country is None else {header_name: country}
    return {"headers": headers, "requestContext": {"identity": {"sourceIp": "1.2.3.4"}}}


class TestGetViewerCountry:
    def test_reads_header(self):
        assert get_viewer_country(_event("UA")) == "UA"

    def test_header_name_is_case_insensitive(self):
        assert get_viewer_country(_event("UA", "cloudfront-viewer-country")) == "UA"
        assert get_viewer_country(_event("UA", "CLOUDFRONT-VIEWER-COUNTRY")) == "UA"

    def test_value_is_upper_cased(self):
        assert get_viewer_country(_event("ua")) == "UA"

    def test_missing_header_returns_none(self):
        assert get_viewer_country(_event()) is None

    def test_empty_header_returns_none(self):
        assert get_viewer_country(_event("")) is None

    def test_missing_headers_key_returns_none(self):
        assert get_viewer_country({}) is None

    def test_null_headers_returns_none(self):
        """API Gateway sends headers: null for some test invocations."""
        assert get_viewer_country({"headers": None}) is None


class TestEnsureGeoAllowed:
    def test_passes_when_record_has_no_restriction(self):
        ensure_geo_allowed({"file_id": "abc"}, _event("UA"))

    def test_passes_when_restriction_is_empty(self):
        ensure_geo_allowed({"allowed_countries": []}, _event("UA"))

    def test_passes_when_country_is_allowed(self):
        ensure_geo_allowed({"allowed_countries": ["UA", "PL"]}, _event("PL"))

    def test_unrestricted_record_passes_without_header(self):
        """Records with no restriction must not depend on the header at all."""
        ensure_geo_allowed({"file_id": "abc"}, _event())

    def test_blocks_disallowed_country(self):
        with pytest.raises(CountryNotAllowedError):
            ensure_geo_allowed({"allowed_countries": ["UA"]}, _event("DE"))

    def test_blocks_when_header_missing(self):
        """Fail closed: no country means no access to a restricted secret."""
        with pytest.raises(CountryNotAllowedError):
            ensure_geo_allowed({"allowed_countries": ["UA"]}, _event())

    def test_blocks_unknown_country_sentinel(self):
        with pytest.raises(CountryNotAllowedError):
            ensure_geo_allowed({"allowed_countries": ["UA"]}, _event("ZZ"))

    def test_error_message_does_not_leak_allowed_countries(self):
        """The allowlist is a second factor shared out of band - printing it in
        the refusal hands it to anyone holding the link."""
        with pytest.raises(CountryNotAllowedError) as exc:
            ensure_geo_allowed({"allowed_countries": ["UA", "PL"]}, _event("DE"))
        message = str(exc.value)
        assert "UA" not in message
        assert "PL" not in message
