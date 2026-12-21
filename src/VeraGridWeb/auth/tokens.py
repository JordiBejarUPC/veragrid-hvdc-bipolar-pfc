# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
JSON Web Token (JWT) Service with HS256 signature verification.

Constructs and verifies standard RFC 7519 JWT tokens using only the Python
standard library (hmac, hashlib, base64, json). Zero third-party dependencies.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional


def _base64url_encode(data: bytes) -> str:
    """
    Encode bytes to URL-safe base64 string without trailing padding '='.

    :param data: Byte sequence to encode.
    :return: URL-safe base64 string.
    """
    encoded: str = base64.urlsafe_b64encode(data).decode("utf-8")
    return encoded.rstrip("=")


def _base64url_decode(data: str) -> bytes:
    """
    Decode URL-safe base64 string, adding required padding '=' if missing.

    :param data: URL-safe base64 string.
    :return: Decoded byte sequence.
    """
    padding_needed: int = 4 - (len(data) % 4)
    if padding_needed != 4:
        data = data + ("=" * padding_needed)
    else:
        pass
    return base64.urlsafe_b64decode(data.encode("utf-8"))


class JwtTokenService:
    """
    Service for signing and validating HS256 JWT tokens.
    """

    __slots__ = ("_secret_key",)

    def __init__(self, secret_key: str = "veragrid-web-jwt-secret-key-change-in-production") -> None:
        """
        Initialize the JWT Token Service.

        :param secret_key: Secret key used for HMAC-SHA256 signatures.
        """
        self._secret_key: bytes = secret_key.encode("utf-8")

    def encode(self, payload: Dict[str, Any], expires_in_seconds: int = 86400) -> str:
        """
        Create a signed HS256 JWT string.

        :param payload: Dictionary containing claims (e.g. sub, email, org).
        :param expires_in_seconds: Token lifetime in seconds (default: 24h).
        :return: Encoded JWT string 'header.payload.signature'.
        """
        header_dict: Dict[str, str] = dict()
        header_dict["alg"] = "HS256"
        header_dict["typ"] = "JWT"

        token_payload: Dict[str, Any] = dict(payload)
        now_ts: float = time.time()
        token_payload["iat"] = int(now_ts)
        token_payload["exp"] = int(now_ts + expires_in_seconds)

        header_bytes: bytes = json.dumps(header_dict, separators=(",", ":")).encode("utf-8")
        payload_bytes: bytes = json.dumps(token_payload, separators=(",", ":")).encode("utf-8")

        encoded_header: str = _base64url_encode(header_bytes)
        encoded_payload: str = _base64url_encode(payload_bytes)

        signing_input: str = f"{encoded_header}.{encoded_payload}"
        signature: bytes = hmac.new(
            self._secret_key,
            signing_input.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        encoded_signature: str = _base64url_encode(signature)

        return f"{signing_input}.{encoded_signature}"

    def decode(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Verify the signature and expiration of an HS256 JWT string.

        :param token: Incoming JWT string.
        :return: Payload dictionary if valid and not expired, None otherwise.
        """
        if not token:
            return None
        else:
            pass

        parts: list[str] = token.split(".")
        if len(parts) != 3:
            return None
        else:
            pass

        encoded_header: str = parts[0]
        encoded_payload: str = parts[1]
        encoded_signature: str = parts[2]

        # Verify signature
        signing_input: str = f"{encoded_header}.{encoded_payload}"
        expected_signature: bytes = hmac.new(
            self._secret_key,
            signing_input.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        actual_signature: bytes = _base64url_decode(encoded_signature)

        if not hmac.compare_digest(expected_signature, actual_signature):
            return None
        else:
            pass

        # Decode payload
        try:
            payload_bytes: bytes = _base64url_decode(encoded_payload)
            payload_dict: Dict[str, Any] = json.loads(payload_bytes.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

        # Check expiration
        exp_ts: Optional[int] = payload_dict.get("exp", None)
        if exp_ts is not None:
            if time.time() > float(exp_ts):
                return None
            else:
                pass
        else:
            pass

        return payload_dict
