import pytest
from app.utils import encode_base62, decode_base62, generate_short_code, is_valid_url


class TestBase62Encoding:
    def test_encode_zero(self):
        assert encode_base62(0) == "0"

    def test_encode_small_number(self):
        assert encode_base62(1) == "1"
        assert encode_base62(61) == "Z"

    def test_encode_62(self):
        assert encode_base62(62) == "10"

    def test_roundtrip(self):
        for num in [0, 1, 42, 100, 999, 123456789, 916132832]:
            assert decode_base62(encode_base62(num)) == num

    def test_encode_large_number(self):
        encoded = encode_base62(916132832)
        assert len(encoded) >= 6


class TestGenerateShortCode:
    def test_minimum_length(self):
        code = generate_short_code(1)
        assert len(code) >= 6

    def test_unique_codes(self):
        codes = [generate_short_code(i) for i in range(100)]
        assert len(set(codes)) == 100

    def test_deterministic(self):
        assert generate_short_code(42) == generate_short_code(42)


class TestUrlValidation:
    def test_valid_http(self):
        assert is_valid_url("http://example.com") is True

    def test_valid_https(self):
        assert is_valid_url("https://example.com/path?q=1") is True

    def test_invalid_no_scheme(self):
        assert is_valid_url("example.com") is False

    def test_invalid_empty(self):
        assert is_valid_url("") is False
        assert is_valid_url(None) is False

    def test_invalid_too_long(self):
        assert is_valid_url("https://x.com/" + "a" * 2050) is False

    def test_invalid_ftp(self):
        assert is_valid_url("ftp://example.com") is False
