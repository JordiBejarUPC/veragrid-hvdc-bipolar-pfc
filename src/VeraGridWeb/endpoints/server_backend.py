# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Request, Response

from VeraGridWeb.server_client import VeraGridServerClient
from VeraGridWeb.settings import WebGatewaySettings, WebGatewaySettingsRegistry
from VeraGridWeb.proxy import forward_http_request

router: APIRouter = APIRouter(prefix="/api/server", tags=["server_integration"])


def get_default_server_client() -> VeraGridServerClient:
    """
    Retrieve configured VeraGridServerClient using registered settings.

    :return: VeraGridServerClient instance.
    """
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    server_url: str = settings.model_server_url
    return VeraGridServerClient(server_url=server_url, api_key=settings.server_api_key, timeout=settings.get_timeout())


@router.get("/status")
async def get_server_status() -> Dict[str, Any]:
    """
    Check connectivity and health of the primary connected VeraGridServer backend.

    :return: Server status payload dictionary.
    """
    client: VeraGridServerClient = get_default_server_client()
    return await client.check_health()


@router.get("/files")
async def list_remote_files() -> List[Dict[str, Any]]:
    """
    Query grid files available on the remote VeraGridServer PostgreSQL database.

    :return: List of file descriptors.
    """
    client: VeraGridServerClient = get_default_server_client()
    return await client.list_database_files()


@router.post("/import/{file_idtag}")
async def import_remote_file_into_session(file_idtag: str, request: Request) -> Response:
    """Open a stored model on its owning server without downloading it into the gateway.

    :param file_idtag: Stored file identifier.
    :param request: Gateway request.
    :return: Server session response.
    """
    return await forward_http_request(request=request, subpath=f"api/circuits/database/{file_idtag}",
                                      http_client=request.app.state.http_client)
