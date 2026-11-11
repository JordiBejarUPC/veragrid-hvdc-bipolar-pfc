# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
Local Verification Script for VeraGridWeb Authentication & Organizations.

Run this script to verify authentication, organizations, and Google auth
flows directly from your terminal:
    uv run python -m VeraGridWeb.verify_local
"""

from __future__ import annotations

import sys
from typing import Any, Dict
from starlette.testclient import TestClient

from VeraGridWeb.main import app
from VeraGridWeb.auth.password import hash_password, verify_password
from VeraGridWeb.auth.tokens import JwtTokenService


def run_local_verification() -> bool:
    """
    Run complete local smoke verification of authentication and organization features.

    :return: True if all tests passed, False otherwise.
    """
    print("=" * 65)
    print("  VeraGridWeb - Local Authentication & Organization Verification")
    print("=" * 65)

    client: TestClient = TestClient(app)

    # 1. Test Password Hasher
    print("[1/6] Testing PBKDF2 Password Hasher...")
    raw_pass = "MySecretPass2026!"
    hashed = hash_password(raw_pass)
    assert verify_password(raw_pass, hashed) is True
    assert verify_password("WrongPassword", hashed) is False
    print("      ✓ PBKDF2 salt + hashing verified successfully.")

    # 2. Test JWT Token Service
    print("[2/6] Testing Standard Library HS256 JWT Service...")
    jwt_service = JwtTokenService(secret_key="local-verify-secret")
    test_payload = {"sub": "usr_local_test", "email": "test@local.pc", "role": "admin"}
    token = jwt_service.encode(test_payload, expires_in_seconds=300)
    decoded = jwt_service.decode(token)
    assert decoded is not None
    assert decoded["sub"] == "usr_local_test"
    assert decoded["email"] == "test@local.pc"
    print("      ✓ JWT encoding, decoding, and signature verification passed.")

    # 3. Test Built-in Default Admin Account
    print("[3/6] Testing Built-in Admin Account Login...")
    res_admin = client.post("/api/auth/login", json={"email": "admin", "password": "admin"})
    assert res_admin.status_code == 200, f"Admin login failed: {res_admin.text}"
    admin_data = res_admin.json()
    assert admin_data["user"]["idtag"] == "admin"
    print(f"      ✓ Admin logged in. Organization: '{admin_data['organization']['name']}'.")

    # 4. Test User Registration & Auto-Created Personal Organization
    print("[4/6] Testing User Registration with Personal Organization...")
    reg_email = "marina@cleanenergy.org"
    reg_payload = {
        "email": reg_email,
        "name": "Marina Chen",
        "password": "Password1234!",
    }
    res_reg = client.post("/api/auth/register", json=reg_payload)
    assert res_reg.status_code == 200, f"Registration failed: {res_reg.text}"
    reg_data = res_reg.json()
    assert reg_data["user"]["email"] == reg_email
    assert reg_data["organization"]["name"] == "Marina Chen's Personal Organization"
    print(f"      ✓ Registered user: '{reg_data['user']['name']}'.")
    print(f"      ✓ Assigned Personal Organization: '{reg_data['organization']['name']}'.")

    # 5. Test Google Auth Auto-Provisioning & Personal Organization
    print("[5/6] Testing Google Auth Auto-Provisioning...")
    google_email = "santi@eroots.com"
    mock_token = f"test-google-token:{google_email}:Santiago"
    res_google = client.post("/api/auth/google", json={"id_token": mock_token})
    assert res_google.status_code == 200, f"Google login failed: {res_google.text}"
    google_data = res_google.json()
    assert google_data["user"]["email"] == google_email
    assert google_data["organization"]["name"] == "Santiago's Personal Organization"
    print(f"      ✓ Google user auto-provisioned: '{google_data['user']['name']}' ({google_email}).")
    print(f"      ✓ Created Personal Organization: '{google_data['organization']['name']}'.")

    # 6. Test Session State via /api/auth/me
    print("[6/6] Testing Active Session Introspection (/api/auth/me)...")
    token_str = google_data["token"]
    res_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_str}"})
    assert res_me.status_code == 200
    me_data = res_me.json()
    assert me_data["authenticated"] is True
    assert me_data["user"]["email"] == google_email
    print(f"      ✓ Session active for: {me_data['user']['name']} [{me_data['organization']['name']}].")

    print("=" * 65)
    print("  ALL LOCAL VERIFICATION CHECKS PASSED SUCCESSFULLY! (6/6)")
    print("=" * 65)
    return True


if __name__ == "__main__":
    success: bool = run_local_verification()
    sys.exit(0 if success else 1)
