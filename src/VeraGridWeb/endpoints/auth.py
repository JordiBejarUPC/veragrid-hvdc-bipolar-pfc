# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
Authentication and Organization REST Endpoints for VeraGridWeb.

Provides registration, credential login, Google OAuth 2.0 / OpenID Connect login,
session validation, and multi-tenancy organization management.
"""

from __future__ import annotations

import re
import secrets
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Cookie, Header, HTTPException, Request, Response, status

from VeraGridWeb.auth.google_auth import GoogleAuthVerifier
from VeraGridWeb.auth.models import Organization, User
from VeraGridWeb.auth.password import hash_password, verify_password
from VeraGridWeb.auth.tokens import JwtTokenService
from VeraGridWeb.auth.user_store import UserStore, UserStoreRegistry
from VeraGridWeb.settings import settings


router = APIRouter(prefix="/api/auth", tags=["auth"])

# Shared services
_token_service: JwtTokenService = JwtTokenService()
_google_verifier: GoogleAuthVerifier = GoogleAuthVerifier(client_id=settings.google_client_id)


def resolve_auth_token(
    authorization_header: Optional[str] = None,
    cookie_token: Optional[str] = None,
) -> Optional[str]:
    """
    Extract token from either Bearer header or HTTP-only cookie.

    :param authorization_header: Authorization header value.
    :param cookie_token: Cookie token value.
    :return: JWT token string or None.
    """
    if authorization_header is not None:
        header_val: str = authorization_header.strip()
        if header_val.lower().startswith("bearer "):
            return header_val[7:].strip()
        else:
            return header_val
    else:
        pass

    if cookie_token is not None:
        return cookie_token.strip()
    else:
        return None


def get_current_user_optional(request: Request) -> Optional[User]:
    """
    Resolve the authenticated User from incoming request if token is present.

    :param request: FastAPI request object.
    :return: User instance or None if guest.
    """
    auth_header: Optional[str] = request.headers.get("authorization", None)
    cookie_token: Optional[str] = request.cookies.get("access_token", None)

    token_str: Optional[str] = resolve_auth_token(
        authorization_header=auth_header,
        cookie_token=cookie_token,
    )
    if token_str is None:
        return None
    else:
        pass

    claims: Optional[Dict[str, Any]] = _token_service.decode(token_str)
    if claims is None:
        return None
    else:
        pass

    user_id: Optional[str] = claims.get("sub", None)
    if user_id is None:
        return None
    else:
        pass

    store: UserStore = UserStoreRegistry.get_instance().get_store()
    return store.get_user_by_id(user_id)


def get_current_user_required(request: Request) -> User:
    """
    Require an authenticated User on the incoming request.

    :param request: FastAPI request object.
    :return: Authenticated User instance.
    :raises HTTPException: 401 if authentication fails.
    """
    user: Optional[User] = get_current_user_optional(request=request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to perform this action.",
        )
    else:
        return user


@router.get("/config")
async def get_auth_config() -> Dict[str, Any]:
    """
    Retrieve public authentication client configuration.

    :return: Dictionary containing client-side auth settings.
    """
    result: Dict[str, Any] = dict()
    result["google_client_id"] = settings.google_client_id
    result["auth_enabled"] = True
    return result


@router.post("/register")
async def register(request: Request, response: Response) -> Dict[str, Any]:
    """
    Register a new user account and associated organization.

    :param request: Request containing JSON payload.
    :param response: Response object to attach session cookie.
    :return: User and Organization details along with JWT token.
    """
    body: Dict[str, Any] = await request.json()
    email: str = str(body.get("email", "")).strip().lower()
    name: str = str(body.get("name", "")).strip()
    raw_password: str = str(body.get("password", ""))
    org_name: str = str(body.get("organization_name", "")).strip()

    if not email or not raw_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email and password are required.",
        )
    else:
        pass

    if not name:
        name = email.split("@")[0]
    else:
        pass

    if not org_name:
        org_name = f"{name}'s Personal Organization"
    else:
        pass

    store: UserStore = UserStoreRegistry.get_instance().get_store()

    # Check if user email already exists
    existing_user: Optional[User] = store.get_user_by_email(email)
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )
    else:
        pass

    # Create Organization
    safe_org_slug: str = re.sub(r"[^a-zA-Z0-9_]", "_", org_name.lower())
    org_idtag: str = f"org_{safe_org_slug}_{secrets.token_hex(3)}"
    org: Organization = store.create_organization(idtag=org_idtag, name=org_name)

    # Create User
    safe_user_slug: str = re.sub(r"[^a-zA-Z0-9_]", "_", email.split("@")[0].lower())
    user_idtag: str = f"usr_{safe_user_slug}_{secrets.token_hex(3)}"
    hashed_pwd: str = hash_password(raw_password)

    new_user: User = store.create_user(
        idtag=user_idtag,
        name=name,
        email=email,
        password_hash=hashed_pwd,
        organization_idtag=org.idtag,
        google_id=None,
        role="admin",  # First user in a new organization is org admin
    )

    # Issue JWT token
    token_payload: Dict[str, Any] = dict()
    token_payload["sub"] = new_user.idtag
    token_payload["email"] = new_user.email
    token_payload["name"] = new_user.name
    token_payload["org"] = org.idtag
    token_payload["role"] = new_user.role
    jwt_token: str = _token_service.encode(token_payload)

    response.set_cookie(
        key="access_token",
        value=jwt_token,
        httponly=True,
        max_age=86400,
        samesite="lax",
    )

    result: Dict[str, Any] = dict()
    result["token"] = jwt_token
    result["user"] = new_user.to_dict()
    result["organization"] = org.to_dict()
    return result


@router.post("/login")
async def login(request: Request, response: Response) -> Dict[str, Any]:
    """
    Authenticate an existing user with email/username and password.

    :param request: Request containing JSON payload.
    :param response: Response object to attach session cookie.
    :return: User and Organization details along with JWT token.
    """
    body: Dict[str, Any] = await request.json()
    email_or_username: str = str(body.get("email", "")).strip()
    raw_password: str = str(body.get("password", ""))

    if not email_or_username or not raw_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email/username and password are required.",
        )
    else:
        pass

    store: UserStore = UserStoreRegistry.get_instance().get_store()
    user: Optional[User] = store.get_user_by_email(email_or_username)
    if user is None:
        # Also check by user_idtag directly
        user = store.get_user_by_id(email_or_username)
    else:
        pass

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )
    else:
        pass

    if not verify_password(raw_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )
    else:
        pass

    org: Optional[Organization] = store.get_organization(user.organization_idtag)
    org_dict: Dict[str, Any] = org.to_dict() if org is not None else dict()

    # Issue JWT token
    token_payload: Dict[str, Any] = dict()
    token_payload["sub"] = user.idtag
    token_payload["email"] = user.email
    token_payload["name"] = user.name
    token_payload["org"] = user.organization_idtag
    token_payload["role"] = user.role
    jwt_token: str = _token_service.encode(token_payload)

    response.set_cookie(
        key="access_token",
        value=jwt_token,
        httponly=True,
        max_age=86400,
        samesite="lax",
    )

    result: Dict[str, Any] = dict()
    result["token"] = jwt_token
    result["user"] = user.to_dict()
    result["organization"] = org_dict
    return result


@router.post("/google")
async def google_login(request: Request, response: Response) -> Dict[str, Any]:
    """
    Authenticate or auto-provision a user using Google OAuth ID Token.

    :param request: Request containing JSON payload with id_token.
    :param response: Response object to attach session cookie.
    :return: User and Organization details along with JWT token.
    """
    body: Dict[str, Any] = await request.json()
    id_token: str = str(body.get("id_token", "")).strip()

    if not id_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Google ID token.",
        )
    else:
        pass

    google_claims: Optional[Dict[str, Any]] = await _google_verifier.verify_id_token(id_token)
    if google_claims is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google token.",
        )
    else:
        pass

    google_sub: str = google_claims["sub"]
    email: str = google_claims["email"].lower()
    name: str = google_claims.get("name", email.split("@")[0])

    store: UserStore = UserStoreRegistry.get_instance().get_store()

    # 1. Check if user already exists by google_id
    user: Optional[User] = store.get_user_by_google_id(google_sub)

    # 2. Check if user exists by email, link google_id if matching
    if user is None:
        user = store.get_user_by_email(email)
        if user is not None:
            user.google_id = google_sub
        else:
            pass
    else:
        pass

    # 3. If new user: auto-create user and personal organization
    if user is None:
        safe_name: str = re.sub(r"[^a-zA-Z0-9_]", "_", name.lower())
        org_idtag: str = f"org_{safe_name}_{secrets.token_hex(3)}"
        org_name: str = f"{name}'s Personal Organization"
        org: Organization = store.create_organization(idtag=org_idtag, name=org_name)

        user_idtag: str = f"usr_{safe_name}_{secrets.token_hex(3)}"
        user = store.create_user(
            idtag=user_idtag,
            name=name,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            organization_idtag=org.idtag,
            google_id=google_sub,
            role="admin",
        )
    else:
        org = store.get_organization(user.organization_idtag)

    org_dict: Dict[str, Any] = org.to_dict() if org is not None else dict()

    # Issue JWT token
    token_payload: Dict[str, Any] = dict()
    token_payload["sub"] = user.idtag
    token_payload["email"] = user.email
    token_payload["name"] = user.name
    token_payload["org"] = user.organization_idtag
    token_payload["role"] = user.role
    jwt_token: str = _token_service.encode(token_payload)

    response.set_cookie(
        key="access_token",
        value=jwt_token,
        httponly=True,
        max_age=86400,
        samesite="lax",
    )

    result: Dict[str, Any] = dict()
    result["token"] = jwt_token
    result["user"] = user.to_dict()
    result["organization"] = org_dict
    return result


@router.get("/me")
async def get_me(request: Request) -> Dict[str, Any]:
    """
    Retrieve current session status and user profile.

    :param request: Incoming request.
    :return: Authentication profile dictionary.
    """
    user: Optional[User] = get_current_user_optional(request=request)
    result: Dict[str, Any] = dict()

    if user is None:
        result["authenticated"] = False
        result["user"] = None
        result["organization"] = None
    else:
        store: UserStore = UserStoreRegistry.get_instance().get_store()
        org: Optional[Organization] = store.get_organization(user.organization_idtag)
        result["authenticated"] = True
        result["user"] = user.to_dict()
        result["organization"] = org.to_dict() if org is not None else None

    return result


@router.post("/logout")
async def logout(response: Response) -> Dict[str, Any]:
    """
    Log out the current session and clear the session cookie.

    :param response: Response object to clear cookie.
    :return: Success status dictionary.
    """
    response.delete_cookie(key="access_token")
    result: Dict[str, Any] = dict()
    result["success"] = True
    return result


@router.get("/organization/users")
async def get_organization_users(request: Request) -> Dict[str, Any]:
    """
    List all member users belonging to the caller's organization.

    :param request: Incoming request.
    :return: List of member users.
    """
    user: User = get_current_user_required(request=request)
    store: UserStore = UserStoreRegistry.get_instance().get_store()
    members: List[User] = store.list_users_for_organization(user.organization_idtag)

    member_list: List[Dict[str, Any]] = list()
    for m in members:
        member_list.append(m.to_dict())

    result: Dict[str, Any] = dict()
    result["organization_idtag"] = user.organization_idtag
    result["members"] = member_list
    return result
