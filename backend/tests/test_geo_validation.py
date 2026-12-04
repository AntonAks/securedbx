"""Unit tests for country allowlist validation."""

import pytest
from shared.constants import ISO_3166_1_ALPHA_2, MAX_ALLOWED_COUNTRIES
from shared.exceptions import ValidationError
from shared.validation import validate_allowed_countries


class TestCountryCodeSet:
    """The code set backs the validator; these invariants are load-bearing."""

    def test_contains_common_codes(self):
        for code in ("UA", "PL", "DE", "US", "GB", "NL"):
            assert code in ISO_3166_1_ALPHA_2

    def test_zz_is_not_a_country(self):
        """ZZ is CloudFront's unknown-country sentinel - allowlisting it would
        defeat fail-closed enforcement."""
        assert "ZZ" not in ISO_3166_1_ALPHA_2

    def test_uk_is_not_a_code(self):
        """Britain is GB. UK is the trap this set exists to catch."""
        assert "UK" not in ISO_3166_1_ALPHA_2

    def test_deprecated_codes_are_excluded(self):
        """CloudFront reports RU, CD and ES for these viewers, so allowing the
        old codes would create a secret nobody can open."""
        for code in ("SU", "YU", "ZR", "AN", "IC", "EA"):
            assert code not in ISO_3166_1_ALPHA_2

    def test_kosovo_is_included(self):
        """Not in ISO, but CloudFront reports XK."""
        assert "XK" in ISO_3166_1_ALPHA_2

    def test_set_is_plausibly_complete(self):
        assert len(ISO_3166_1_ALPHA_2) > 200


class TestValidateAllowedCountries:
    def test_valid_list_returned_unchanged(self):
        assert validate_allowed_countries(["UA", "PL"]) == ["UA", "PL"]

    def test_lowercase_is_normalised_to_uppercase(self):
        assert validate_allowed_countries(["ua", "pl"]) == ["UA", "PL"]

    def test_whitespace_is_stripped(self):
        assert validate_allowed_countries([" ua ", "PL"]) == ["UA", "PL"]

    def test_duplicates_are_collapsed_preserving_order(self):
        assert validate_allowed_countries(["UA", "ua", "PL"]) == ["UA", "PL"]

    def test_none_means_no_restriction(self):
        assert validate_allowed_countries(None) == []

    def test_empty_list_means_no_restriction(self):
        assert validate_allowed_countries([]) == []

    def test_uk_typo_is_rejected(self):
        with pytest.raises(ValidationError, match="Unknown country code"):
            validate_allowed_countries(["UK"])

    def test_zz_is_rejected(self):
        with pytest.raises(ValidationError, match="Unknown country code"):
            validate_allowed_countries(["ZZ"])

    def test_over_limit_is_rejected(self):
        too_many = list(ISO_3166_1_ALPHA_2)[: MAX_ALLOWED_COUNTRIES + 1]
        with pytest.raises(ValidationError, match="at most"):
            validate_allowed_countries(too_many)

    def test_at_limit_is_accepted(self):
        exactly = sorted(ISO_3166_1_ALPHA_2)[:MAX_ALLOWED_COUNTRIES]
        assert validate_allowed_countries(exactly) == exactly

    def test_non_list_is_rejected(self):
        with pytest.raises(ValidationError, match="must be a list"):
            validate_allowed_countries("UA")

    def test_non_string_element_is_rejected(self):
        with pytest.raises(ValidationError, match="must be strings"):
            validate_allowed_countries(["UA", 42])

    def test_wrong_length_code_is_rejected(self):
        with pytest.raises(ValidationError, match="Unknown country code"):
            validate_allowed_countries(["UKR"])
