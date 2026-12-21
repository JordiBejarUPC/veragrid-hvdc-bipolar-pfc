# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import threading
from typing import List, Optional


class WebGatewaySettings:
    """
    Runtime settings and backend coordinator for VeraGridWeb gateway.
    """

    __slots__ = (
        "_backends",
        "_lock",
        "_host",
        "_port",
        "_round_robin_index",
        "_timeout",
        "_google_client_id",
        "_jwt_secret",
        "_server_api_key",
        "_model_server_url",
    )

    def __init__(self,
                 backends: Optional[List[str]] = None,
                 host: str = "0.0.0.0",
                 port: int = 3000,
                 timeout: float = 60.0,
                 google_client_id: Optional[str] = None,
                 jwt_secret: str = "veragrid-web-jwt-secret-key-change-in-production") -> None:
        """
        Initialize gateway settings.

        :param backends: Optional list of backend URLs (e.g. http://127.0.0.1:8000).
        :param host: Local host or IP to bind web server to.
        :param port: Local port to serve web app on.
        :param timeout: HTTP request timeout in seconds.
        :param google_client_id: Optional Google OAuth Client ID.
        :param jwt_secret: Secret key for signing session JWTs.
        :return: None.
        """
        self._lock: threading.Lock = threading.Lock()
        self._host: str = host
        self._port: int = port
        self._timeout: float = timeout
        self._round_robin_index: int = 0
        self._backends: List[str] = list()
        self._google_client_id: Optional[str] = google_client_id
        self._jwt_secret: str = jwt_secret
        self._server_api_key: str = ""

        if backends is not None and len(backends) > 0:
            for b in backends:
                cleaned: str = b.rstrip("/")
                if cleaned not in self._backends:
                    self._backends.append(cleaned)
                else:
                    pass
        else:
            self._backends.append("http://127.0.0.1:8000")

        self._model_server_url: str = self._backends[0]

    def set_backends(self, backends: List[str]) -> None:
        """Replace configured servers while preserving the primary server order.

        :param backends: Ordered, normalized server URLs.
        :return: None.
        """
        with self._lock:
            if backends:
                self._backends = list(backends)
            else:
                self._backends = list(["http://127.0.0.1:8000"])
            self._model_server_url = self._backends[0]
            self._round_robin_index = 0

    @property
    def model_server_url(self) -> str:
        """Get the configured model authority, independent of cluster administration.

        :return: Trusted server URL.
        """
        return self._model_server_url

    def get_host(self) -> str:
        """
        Get the host IP string.

        :return: Host string.
        """
        return self._host

    def set_host(self, host: str) -> None:
        """
        Set the host IP string.

        :param host: New host string.
        :return: None.
        """
        self._host = host

    def get_port(self) -> int:
        """
        Get the port number.

        :return: Port number.
        """
        return self._port

    def set_port(self, port: int) -> None:
        """
        Set the port number.

        :param port: New port number.
        :return: None.
        """
        self._port = port

    def get_timeout(self) -> float:
        """
        Get HTTP timeout in seconds.

        :return: Timeout value.
        """
        return self._timeout

    def set_timeout(self, timeout: float) -> None:
        """
        Set HTTP timeout in seconds.

        :param timeout: Timeout value.
        :return: None.
        """
        self._timeout = timeout

    def get_backends(self) -> List[str]:
        """
        Get a copy of registered backend URLs.

        :return: List of backend URL strings.
        """
        with self._lock:
            result: List[str] = list()
            for b in self._backends:
                result.append(b)
            return result

    def add_backend(self, backend_url: str) -> bool:
        """
        Register a new backend server URL.

        :param backend_url: Backend root URL (e.g. http://192.168.1.10:8000).
        :return: True if added, False if already registered.
        """
        cleaned: str = backend_url.rstrip("/")
        with self._lock:
            if cleaned not in self._backends:
                self._backends.append(cleaned)
                return True
            else:
                return False

    def remove_backend(self, backend_url: str) -> bool:
        """
        Unregister a backend server URL.

        :param backend_url: Backend root URL to remove.
        :return: True if removed, False if not found or cannot remove last backend.
        """
        cleaned: str = backend_url.rstrip("/")
        with self._lock:
            if cleaned in self._backends and len(self._backends) > 1:
                self._backends.remove(cleaned)
                return True
            else:
                return False

    def get_next_backend(self) -> str:
        """
        Get the next backend URL using round-robin distribution.

        :return: Backend root URL string.
        """
        with self._lock:
            if len(self._backends) == 0:
                return "http://127.0.0.1:8000"
            else:
                selected: str = self._backends[self._round_robin_index % len(self._backends)]
                self._round_robin_index = (self._round_robin_index + 1) % len(self._backends)
                return selected

    @property
    def google_client_id(self) -> Optional[str]:
        """
        Get Google OAuth Client ID.

        :return: Client ID string or None.
        """
        return self._google_client_id

    @google_client_id.setter
    def google_client_id(self, val: Optional[str]) -> None:
        """
        Set Google OAuth Client ID.

        :param val: Client ID string or None.
        """
        self._google_client_id = val

    @property
    def jwt_secret(self) -> str:
        """
        Get JWT signing secret.

        :return: Secret string.
        """
        return self._jwt_secret

    @jwt_secret.setter
    def jwt_secret(self, val: str) -> None:
        """
        Set JWT signing secret.

        :param val: Secret string.
        """
        self._jwt_secret = val

    @property
    def server_api_key(self) -> str:
        """Get the private server credential.

        :return: API key sent only by the gateway.
        """
        return self._server_api_key

    @server_api_key.setter
    def server_api_key(self, value: str) -> None:
        """Configure the server credential.

        :param value: VeraGridServer API key.
        :return: None.
        """
        self._server_api_key = value


class WebGatewaySettingsRegistry:
    """
    Singleton registry managing process-wide gateway settings.
    """

    __slots__ = ()

    _instance: Optional[WebGatewaySettings] = None
    _init_lock: threading.Lock = threading.Lock()

    @classmethod
    def get_settings(cls) -> WebGatewaySettings:
        """
        Get or initialize the process-wide WebGatewaySettings instance.

        :return: WebGatewaySettings instance.
        """
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    cls._instance = WebGatewaySettings()
                else:
                    pass
        else:
            pass

        return cls._instance


settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
