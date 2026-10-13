# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, List, Optional
import httpx


class VeraGridServerClient:
    """
    Client interface connecting VeraGridWeb to a remote VeraGridServer instance.
    Enables retrieving grid models from the server database, submitting remote batch jobs,
    and monitoring server health.
    """

    __slots__ = (
        "_server_url",
        "_api_key",
        "_timeout",
    )

    def __init__(self,
                 server_url: str = "http://127.0.0.1:8000",
                 api_key: str = "",
                 timeout: float = 30.0) -> None:
        """
        Initialize the VeraGridServer client connector.

        :param server_url: Base HTTP(S) URL of the VeraGridServer instance.
        :param api_key: Optional API key or admin password for authenticated database endpoints.
        :param timeout: HTTP request timeout in seconds.
        :return: None.
        """
        self._server_url: str = server_url.rstrip("/")
        self._api_key: str = api_key
        self._timeout: float = timeout

    def get_server_url(self) -> str:
        """
        Retrieve the target VeraGridServer base URL.

        :return: Server base URL string.
        """
        return self._server_url

    def set_server_url(self, server_url: str) -> None:
        """
        Set the target VeraGridServer base URL.

        :param server_url: New base URL string.
        :return: None.
        """
        self._server_url = server_url.rstrip("/")

    def get_api_key(self) -> str:
        """
        Retrieve the configured API key.

        :return: API key string.
        """
        return self._api_key

    def set_api_key(self, api_key: str) -> None:
        """
        Set the API key string.

        :param api_key: New API key string.
        :return: None.
        """
        self._api_key = api_key

    def _build_headers(self) -> Dict[str, str]:
        """
        Construct default request headers including API key authentication.

        :return: Headers dictionary.
        """
        headers_dict: Dict[str, str] = dict({
            "Accept": "application/json",
        })
        if len(self._api_key) > 0:
            headers_dict["API-Key"] = self._api_key
        else:
            pass
        return headers_dict

    async def check_health(self) -> Dict[str, Any]:
        """
        Verify connectivity and health of the target VeraGridServer.

        :return: Health status payload dictionary.
        """
        target_url: str = f"{self._server_url}/admin/login"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.get(url=target_url)
                is_online: bool = response.status_code in set([200, 302, 307])
                return dict({
                    "url": self._server_url,
                    "online": is_online,
                    "status_code": response.status_code,
                    "detail": "VeraGridServer reachable",
                })
            except Exception as exc:
                return dict({
                    "url": self._server_url,
                    "online": False,
                    "status_code": 0,
                    "detail": f"Unreachable: {exc}",
                })

    async def list_database_files(self) -> List[Dict[str, Any]]:
        """
        Query stored model files from VeraGridServer PostgreSQL database API (/api/db/files).

        :return: List of file metadata records.
        """
        target_url: str = f"{self._server_url}/api/db/files"
        headers: Dict[str, str] = self._build_headers()

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.get(url=target_url, headers=headers)
                if response.status_code == 200:
                    payload: Any = response.json()
                    if isinstance(payload, list):
                        return payload
                    else:
                        return list()
                else:
                    return list()
            except Exception:
                return list()

    async def download_database_file(self, file_idtag: str, destination_path: Path) -> bool:
        """
        Download a stored model file archive from VeraGridServer database (/api/db/files/{file_idtag}/download).

        :param file_idtag: Stored file UUID identifier.
        :param destination_path: Local path where downloaded bytes should be saved.
        :return: True if successfully written, False otherwise.
        """
        target_url: str = f"{self._server_url}/api/db/files/{file_idtag}/download"
        headers: Dict[str, str] = self._build_headers()

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.get(url=target_url, headers=headers)
                if response.status_code == 200:
                    destination_path.parent.mkdir(parents=True, exist_ok=True)
                    destination_path.write_bytes(response.content)
                    return True
                else:
                    return False
            except Exception:
                return False

    async def submit_remote_job(self, job_file_path: Path) -> Dict[str, Any]:
        """
        Submit a batch calculation job zip archive to VeraGridServer (/upload_job/).

        :param job_file_path: Path to .zip job file.
        :return: Server submission response dictionary.
        """
        target_url: str = f"{self._server_url}/upload_job/"
        if not job_file_path.exists():
            return dict({
                "success": False,
                "detail": f"Job file does not exist: {job_file_path}",
            })
        else:
            pass

        file_bytes: bytes = job_file_path.read_bytes()
        files_payload: Dict[str, Any] = dict({
            "job_file": (job_file_path.name, file_bytes, "application/zip"),
        })

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(url=target_url, files=files_payload)
                if response.status_code == 200:
                    try:
                        return dict({
                            "success": True,
                            "response": response.json(),
                        })
                    except Exception:
                        return dict({
                            "success": True,
                            "response": response.text,
                        })
                else:
                    return dict({
                        "success": False,
                        "status_code": response.status_code,
                        "detail": response.text,
                    })
            except Exception as exc:
                return dict({
                    "success": False,
                    "detail": f"Failed to submit job: {exc}",
                })
