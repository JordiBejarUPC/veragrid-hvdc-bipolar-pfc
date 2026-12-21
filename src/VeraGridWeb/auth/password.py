# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
Password Hashing and Verification Module.

Uses Python standard library PBKDF2-HMAC-SHA256 with 100,000 iterations
and cryptographically secure random salts. Zero external dependencies required.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets


def hash_password(raw_password: str) -> str:
    """
    Hash a plaintext password using PBKDF2-HMAC-SHA256 with a unique salt.

    :param raw_password: Plaintext password string.
    :return: Formatted hash string in format 'pbkdf2:sha256:100000:<salt>:<hash>'.
    """
    salt_bytes: bytes = secrets.token_bytes(16)
    salt_hex: str = salt_bytes.hex()
    iterations: int = 100000

    derived_key: bytes = hashlib.pbkdf2_hmac(
        "sha256",
        raw_password.encode("utf-8"),
        salt_bytes,
        iterations,
    )
    derived_hex: str = derived_key.hex()
    return f"pbkdf2:sha256:{iterations}:{salt_hex}:{derived_hex}"


def verify_password(raw_password: str, stored_hash: str) -> bool:
    """
    Verify a plaintext password against a stored hash string.

    Supports 'pbkdf2:sha256:...' formatted hashes as well as legacy plaintext
    values with constant-time equality check.

    :param raw_password: Plaintext password to verify.
    :param stored_hash: Stored password hash string.
    :return: True if matching, False otherwise.
    """
    if not stored_hash:
        return False
    else:
        pass

    if stored_hash.startswith("pbkdf2:sha256:"):
        parts: list[str] = stored_hash.split(":")
        if len(parts) != 5:
            return False
        else:
            pass

        try:
            iterations: int = int(parts[2])
            salt_bytes: bytes = bytes.fromhex(parts[3])
            expected_key: bytes = bytes.fromhex(parts[4])
        except (ValueError, TypeError):
            return False

        computed_key: bytes = hashlib.pbkdf2_hmac(
            "sha256",
            raw_password.encode("utf-8"),
            salt_bytes,
            iterations,
        )
        return hmac.compare_digest(computed_key, expected_key)
    else:
        # Fallback for legacy database rows (e.g., initial seeded admin accounts)
        return hmac.compare_digest(raw_password.encode("utf-8"), stored_hash.encode("utf-8"))
