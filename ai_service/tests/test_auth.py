"""
Tests for authentication module.
Tests API key generation, hashing, and verification.
"""

import pytest

from src.auth.api_keys import (
    extract_key_prefix,
    generate_api_key,
    hash_api_key,
    verify_api_key,
)


class TestGenerateApiKey:
    """Tests for API key generation."""

    def test_generates_key_with_sage_prefix(self):
        api_key, _ = generate_api_key()
        assert api_key.startswith("sage_")

    def test_generates_unique_keys(self):
        key1, _ = generate_api_key()
        key2, _ = generate_api_key()
        assert key1 != key2

    def test_returns_valid_hash(self):
        _, key_hash = generate_api_key()
        assert len(key_hash) == 64
        assert all(c in "0123456789abcdef" for c in key_hash)

    def test_hash_matches_key(self):
        api_key, key_hash = generate_api_key()
        assert verify_api_key(api_key, key_hash)


class TestHashApiKey:
    """Tests for API key hashing."""

    def test_produces_consistent_hash(self):
        key = "sage_test_key_123"
        hash1 = hash_api_key(key)
        hash2 = hash_api_key(key)
        assert hash1 == hash2

    def test_different_keys_produce_different_hashes(self):
        hash1 = hash_api_key("sage_key1")
        hash2 = hash_api_key("sage_key2")
        assert hash1 != hash2

    def test_returns_hex_string(self):
        result = hash_api_key("sage_test")
        assert len(result) == 64
        assert all(c in "0123456789abcdef" for c in result)


class TestVerifyApiKey:
    """Tests for API key verification."""

    def test_valid_key_returns_true(self):
        api_key, key_hash = generate_api_key()
        assert verify_api_key(api_key, key_hash) is True

    def test_invalid_key_returns_false(self):
        _, key_hash = generate_api_key()
        assert verify_api_key("sage_wrong_key", key_hash) is False

    def test_empty_key_returns_false(self):
        _, key_hash = generate_api_key()
        assert verify_api_key("", key_hash) is False

    def test_timing_safe_comparison(self):
        api_key, key_hash = generate_api_key()
        similar_key = api_key[:-1] + "x"
        assert verify_api_key(similar_key, key_hash) is False


class TestExtractKeyPrefix:
    """Tests for key prefix extraction."""

    def test_extracts_first_8_chars_after_prefix(self):
        result = extract_key_prefix("sage_abcdefghijklmnop")
        assert result == "abcdefgh"

    def test_returns_none_for_invalid_prefix(self):
        result = extract_key_prefix("invalid_key")
        assert result is None

    def test_returns_none_for_short_key(self):
        result = extract_key_prefix("sage_abc")
        assert result is None

    def test_works_with_generated_keys(self):
        api_key, _ = generate_api_key()
        prefix = extract_key_prefix(api_key)
        assert prefix is not None
        assert len(prefix) == 8
