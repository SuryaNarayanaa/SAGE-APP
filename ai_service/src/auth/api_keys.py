"""
API key generation and verification utilities.
Provides secure key generation with SHA256 hashing.
"""

import hashlib
import secrets
from typing import Optional


def generate_api_key() -> tuple[str, str]:
    """
    Generate a secure API key and its hash.

    The key format is: sage_<random_64_chars>
    Only the hash is stored in the database for security.

    Returns:
        Tuple of (api_key, key_hash)
        - api_key: The actual key to give to the user (only shown once!)
        - key_hash: SHA256 hash to store in database

    Example:
        >>> api_key, key_hash = generate_api_key()
        >>> api_key.startswith("sage_")
        True
        >>> len(api_key)
        69  # "sage_" (5) + 64 random characters
    """
    # Generate cryptographically secure random key
    random_part = secrets.token_urlsafe(48)  # ~64 chars in base64

    # Format with prefix for easy identification
    api_key = f"sage_{random_part}"

    # Generate hash for storage
    key_hash = hash_api_key(api_key)

    return api_key, key_hash


def hash_api_key(api_key: str) -> str:
    """
    Hash an API key using SHA256.

    Args:
        api_key: The API key to hash

    Returns:
        Hexadecimal hash string

    Example:
        >>> hash_api_key("sage_test123")
        'a1b2c3...'
    """
    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key(provided_key: str, stored_hash: str) -> bool:
    """
    Verify an API key against its stored hash.

    Uses constant-time comparison to prevent timing attacks.

    Args:
        provided_key: The API key provided by the client
        stored_hash: The hash stored in the database

    Returns:
        True if the key matches the hash

    Example:
        >>> key, hash_val = generate_api_key()
        >>> verify_api_key(key, hash_val)
        True
        >>> verify_api_key("wrong_key", hash_val)
        False
    """
    provided_hash = hash_api_key(provided_key)

    # Use secrets.compare_digest for constant-time comparison
    # Prevents timing attacks
    return secrets.compare_digest(provided_hash, stored_hash)


def extract_key_prefix(api_key: str) -> Optional[str]:
    """
    Extract the first 8 characters of an API key for indexing.

    Used to quickly look up keys in the database without storing full hashes.

    Args:
        api_key: The API key

    Returns:
        First 8 characters after "sage_" prefix, or None if invalid

    Example:
        >>> extract_key_prefix("sage_abc123xyz")
        'abc123xy'
    """
    if not api_key.startswith("sage_"):
        return None

    # Extract first 8 chars after prefix for indexing
    key_part = api_key[5:]  # Skip "sage_"
    return key_part[:8] if len(key_part) >= 8 else None
