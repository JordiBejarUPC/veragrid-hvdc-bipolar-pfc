# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Request

import VeraGridEngine.api as vge
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridWeb.server_client import VeraGridServerClient
from VeraGridWeb.settings import WebGatewaySettings, WebGatewaySettingsRegistry
from VeraGridWeb.session.web_session import WebSession, WebSessionManager, WebSessionRegistry
from VeraGridWeb.endpoints.circuits import build_circuit_summary

router: APIRouter = APIRouter(prefix="/api/server", tags=["server_integration"])


def get_default_server_client() -> VeraGridServerClient:
    """
    Retrieve configured VeraGridServerClient using registered settings.

    :return: VeraGridServerClient instance.
    """
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    backends: List[str] = settings.get_backends()
    server_url: str = backends[0] if len(backends) > 0 else "http://127.0.0.1:8000"
    return VeraGridServerClient(server_url=server_url, timeout=settings.get_timeout())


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
async def import_remote_file_into_session(file_idtag: str) -> Dict[str, Any]:
    """
    Download a model file from remote VeraGridServer database and instantiate an interactive web session.

    :param file_idtag: Stored file UUID on VeraGridServer.
    :return: Loaded circuit session metadata.
    """
    client: VeraGridServerClient = get_default_server_client()
    temp_dir: str = tempfile.mkdtemp(prefix="veragrid_remote_import_")
    dest_path: Path = Path(temp_dir) / f"{file_idtag}.veragrid"

    success: bool = await client.download_database_file(file_idtag=file_idtag, destination_path=dest_path)
    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"Failed to download file '{file_idtag}' from VeraGridServer",
        )
    else:
        pass

    try:
        loaded_circuit: MultiCircuit = vge.open_file(str(dest_path))
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to parse downloaded model from VeraGridServer: {exc}",
        )
    finally:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        else:
            pass

    manager: WebSessionManager = WebSessionRegistry.get_manager()
    session: WebSession = manager.create_session(
        circuit=loaded_circuit,
        file_name=f"{loaded_circuit.name}.veragrid",
    )

    summary_data: Dict[str, Any] = build_circuit_summary(circuit=loaded_circuit)
    summary_data["session_id"] = session.get_session_id()
    summary_data["file_name"] = session.get_file_name()
    return summary_data
