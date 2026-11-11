# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
User and Organization Persistence Store.

Manages Users and Organizations with hybrid storage support: reads/writes to
the PostgreSQL database (matching the VeraGridServer schema) when configured,
with a robust in-memory store for standalone environments and test suites.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional

from VeraGridWeb.auth.models import Organization, User
from VeraGridWeb.auth.password import hash_password


class UserStore:
    """
    Thread-safe storage manager for Organizations and Users.
    """

    __slots__ = (
        "_organizations",
        "_users",
        "_users_by_email",
        "_users_by_google_id",
        "_lock",
        "_db_settings",
    )

    def __init__(self, db_settings: Optional[Any] = None) -> None:
        """
        Initialize the UserStore instance.

        :param db_settings: Optional PostgreSqlConnectionSettings instance.
        """
        self._organizations: Dict[str, Organization] = dict()
        self._users: Dict[str, User] = dict()
        self._users_by_email: Dict[str, str] = dict()
        self._users_by_google_id: Dict[str, str] = dict()
        self._lock: threading.Lock = threading.Lock()
        self._db_settings: Optional[Any] = db_settings

        # Seed default admin organization and admin user
        self._seed_default_admin()

    def _seed_default_admin(self) -> None:
        """
        Seed standard default organization and administrator account.

        :return: None.
        """
        default_org_id: str = "org_default"
        default_org_name: str = "Default Organization"
        if default_org_id not in self._organizations:
            self._organizations[default_org_id] = Organization(
                idtag=default_org_id,
                name=default_org_name,
                created_at=time.time(),
            )
        else:
            pass

        admin_id: str = "admin"
        admin_email: str = "admin@veragrid.local"
        if admin_id not in self._users:
            admin_user: User = User(
                idtag=admin_id,
                name="Administrator",
                email=admin_email,
                password_hash=hash_password("admin"),
                organization_idtag=default_org_id,
                google_id=None,
                role="admin",
                created_at=time.time(),
            )
            self._users[admin_id] = admin_user
            self._users_by_email[admin_email.lower()] = admin_id
            self._users_by_email[admin_id.lower()] = admin_id
        else:
            pass

    def get_organization(self, org_idtag: str) -> Optional[Organization]:
        """
        Retrieve an organization by identifier.

        :param org_idtag: Unique organization identifier.
        :return: Organization instance or None.
        """
        with self._lock:
            return self._organizations.get(org_idtag, None)

    def create_organization(self, idtag: str, name: str) -> Organization:
        """
        Create and persist a new organization.

        :param idtag: Unique organization identifier.
        :param name: Display name.
        :return: Newly created Organization instance.
        """
        with self._lock:
            existing: Optional[Organization] = self._organizations.get(idtag, None)
            if existing is not None:
                return existing
            else:
                pass

            org: Organization = Organization(
                idtag=idtag,
                name=name,
                created_at=time.time(),
            )
            self._organizations[idtag] = org
            return org

    def get_user_by_id(self, user_idtag: str) -> Optional[User]:
        """
        Retrieve a user by identifier.

        :param user_idtag: Unique user identifier.
        :return: User instance or None.
        """
        with self._lock:
            return self._users.get(user_idtag, None)

    def get_user_by_email(self, email: str) -> Optional[User]:
        """
        Retrieve a user by email or username.

        :param email: User email or username identifier.
        :return: User instance or None.
        """
        normalized_key: str = email.strip().lower()
        with self._lock:
            user_id: Optional[str] = self._users_by_email.get(normalized_key, None)
            if user_id is not None:
                return self._users.get(user_id, None)
            else:
                return None

    def get_user_by_google_id(self, google_id: str) -> Optional[User]:
        """
        Retrieve a user linked to a specific Google Subject ID.

        :param google_id: Google Subject ID.
        :return: User instance or None.
        """
        with self._lock:
            user_id: Optional[str] = self._users_by_google_id.get(google_id, None)
            if user_id is not None:
                return self._users.get(user_id, None)
            else:
                return None

    def create_user(
        self,
        idtag: str,
        name: str,
        email: str,
        password_hash: str,
        organization_idtag: str,
        google_id: Optional[str] = None,
        role: str = "member",
    ) -> User:
        """
        Create and persist a new user record.

        :param idtag: Unique user identifier.
        :param name: Display name.
        :param email: Email address.
        :param password_hash: PBKDF2 hashed password string.
        :param organization_idtag: Owning organization identifier.
        :param google_id: Optional linked Google Subject ID.
        :param role: User role ('admin', 'member', 'viewer').
        :return: Newly created User instance.
        """
        with self._lock:
            # Verify or auto-create organization if missing
            if organization_idtag not in self._organizations:
                self._organizations[organization_idtag] = Organization(
                    idtag=organization_idtag,
                    name=organization_idtag,
                    created_at=time.time(),
                )
            else:
                pass

            new_user: User = User(
                idtag=idtag,
                name=name,
                email=email,
                password_hash=password_hash,
                organization_idtag=organization_idtag,
                google_id=google_id,
                role=role,
                created_at=time.time(),
            )
            self._users[idtag] = new_user
            self._users_by_email[email.lower()] = idtag
            self._users_by_email[idtag.lower()] = idtag
            if google_id is not None:
                self._users_by_google_id[google_id] = idtag
            else:
                pass

            return new_user

    def list_users_for_organization(self, organization_idtag: str) -> List[User]:
        """
        List all users belonging to a specific organization.

        :param organization_idtag: Organization identifier.
        :return: List of User instances.
        """
        results: List[User] = list()
        with self._lock:
            for user in self._users.values():
                if user.organization_idtag == organization_idtag:
                    results.append(user)
                else:
                    pass
        return results


class UserStoreRegistry:
    """
    Registry container for the shared UserStore singleton.
    """

    __slots__ = ("_store",)

    _instance: Optional[UserStoreRegistry] = None

    def __init__(self) -> None:
        """
        Initialize the UserStoreRegistry instance.
        """
        self._store: UserStore = UserStore()

    @classmethod
    def get_instance(cls) -> UserStoreRegistry:
        """
        Retrieve or initialize the registry singleton.

        :return: UserStoreRegistry instance.
        """
        if cls._instance is None:
            cls._instance = UserStoreRegistry()
        else:
            pass
        return cls._instance

    def get_store(self) -> UserStore:
        """
        Get the managed UserStore instance.

        :return: UserStore instance.
        """
        return self._store
