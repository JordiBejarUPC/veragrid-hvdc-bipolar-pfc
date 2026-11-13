# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
Authentication and Multi-Tenancy Data Models.

This module defines lightweight, high-performance data structures for
Organizations, Users, and Authentication Token payloads with zero magic.
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional


class Organization:
    """
    Organization entity representing a tenant domain.
    """

    __slots__ = (
        "_idtag",
        "_name",
        "_created_at",
    )

    def __init__(self, idtag: str, name: str, created_at: Optional[float] = None) -> None:
        """
        Initialize an Organization instance.

        :param idtag: Unique organization identifier.
        :param name: Human-readable organization display name.
        :param created_at: Epoch creation timestamp (defaults to current time).
        """
        self._idtag: str = idtag
        self._name: str = name
        if created_at is None:
            self._created_at: float = time.time()
        else:
            self._created_at: float = float(created_at)

    @property
    def idtag(self) -> str:
        """
        Get the unique organization identifier.

        :return: Identifier string.
        """
        return self._idtag

    @property
    def name(self) -> str:
        """
        Get the organization name.

        :return: Name string.
        """
        return self._name

    @name.setter
    def name(self, val: str) -> None:
        """
        Set the organization name.

        :param val: New name string.
        """
        self._name = val

    @property
    def created_at(self) -> float:
        """
        Get creation timestamp.

        :return: Epoch seconds.
        """
        return self._created_at

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize organization to dictionary format.

        :return: Dictionary representation.
        """
        result: Dict[str, Any] = dict()
        result["idtag"] = self._idtag
        result["name"] = self._name
        result["created_at"] = self._created_at
        return result


class User:
    """
    User entity representing an authenticated account within an Organization.
    """

    __slots__ = (
        "_idtag",
        "_name",
        "_email",
        "_password_hash",
        "_organization_idtag",
        "_google_id",
        "_role",
        "_created_at",
    )

    def __init__(
        self,
        idtag: str,
        name: str,
        email: str,
        password_hash: str,
        organization_idtag: str,
        google_id: Optional[str] = None,
        role: str = "member",
        created_at: Optional[float] = None,
    ) -> None:
        """
        Initialize a User instance.

        :param idtag: Unique user identifier.
        :param name: Display name.
        :param email: Email address.
        :param password_hash: PBKDF2 hashed password string.
        :param organization_idtag: Identifier of the owning Organization.
        :param google_id: Linked Google subject identifier if Google Auth user.
        :param role: User role within organization ('admin', 'member', 'viewer').
        :param created_at: Epoch creation timestamp.
        """
        self._idtag: str = idtag
        self._name: str = name
        self._email: str = email
        self._password_hash: str = password_hash
        self._organization_idtag: str = organization_idtag
        self._google_id: Optional[str] = google_id
        self._role: str = role
        if created_at is None:
            self._created_at: float = time.time()
        else:
            self._created_at: float = float(created_at)

    @property
    def idtag(self) -> str:
        """
        Get unique user identifier.

        :return: Identifier string.
        """
        return self._idtag

    @property
    def name(self) -> str:
        """
        Get display name.

        :return: Name string.
        """
        return self._name

    @name.setter
    def name(self, val: str) -> None:
        """
        Set display name.

        :param val: New name string.
        """
        self._name = val

    @property
    def email(self) -> str:
        """
        Get email address.

        :return: Email string.
        """
        return self._email

    @property
    def password_hash(self) -> str:
        """
        Get hashed password.

        :return: Password hash string.
        """
        return self._password_hash

    @password_hash.setter
    def password_hash(self, val: str) -> None:
        """
        Update hashed password.

        :param val: New hash string.
        """
        self._password_hash = val

    @property
    def organization_idtag(self) -> str:
        """
        Get owning organization identifier.

        :return: Organization ID string.
        """
        return self._organization_idtag

    @organization_idtag.setter
    def organization_idtag(self, val: str) -> None:
        """
        Set owning organization identifier.

        :param val: New Organization ID string.
        """
        self._organization_idtag = val

    @property
    def google_id(self) -> Optional[str]:
        """
        Get linked Google Subject ID.

        :return: Google ID string or None.
        """
        return self._google_id

    @google_id.setter
    def google_id(self, val: Optional[str]) -> None:
        """
        Set linked Google Subject ID.

        :param val: Google ID string or None.
        """
        self._google_id = val

    @property
    def role(self) -> str:
        """
        Get user role.

        :return: Role string.
        """
        return self._role

    @role.setter
    def role(self, val: str) -> None:
        """
        Set user role.

        :param val: New role string.
        """
        self._role = val

    @property
    def created_at(self) -> float:
        """
        Get creation timestamp.

        :return: Epoch seconds.
        """
        return self._created_at

    def to_dict(self, include_sensitive: bool = False) -> Dict[str, Any]:
        """
        Serialize user to dictionary format.

        :param include_sensitive: Whether to include password_hash in export.
        :return: Dictionary representation.
        """
        result: Dict[str, Any] = dict()
        result["idtag"] = self._idtag
        result["name"] = self._name
        result["email"] = self._email
        result["organization_idtag"] = self._organization_idtag
        result["google_id"] = self._google_id
        result["role"] = self._role
        result["created_at"] = self._created_at
        if include_sensitive:
            result["password_hash"] = self._password_hash
        else:
            pass
        return result
