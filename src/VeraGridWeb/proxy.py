# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import asyncio
import json
import threading
from typing import Dict, List, Optional, Any
from fastapi import Request, Response, WebSocket, WebSocketDisconnect
import httpx
import websockets

from VeraGridWeb.settings import WebGatewaySettings, WebGatewaySettingsRegistry
from VeraGridWeb.cluster.cluster_manager import ClusterManager, ClusterManagerRegistry
from VeraGridWeb.cluster.node import BackendNode


class SessionRouter:
    """
    Session affinity registry routing simulation sessions to specific backends.
    """

    __slots__ = (
        "_session_to_backend",
        "_lock",
    )

    def __init__(self) -> None:
        """
        Initialize the session router.

        :return: None.
        """
        self._session_to_backend: Dict[str, str] = dict()
        self._lock: threading.Lock = threading.Lock()

    def register_session(self, session_id: str, backend_url: str) -> None:
        """
        Map a session identifier to its owning backend server.

        :param session_id: Circuit session UUID string.
        :param backend_url: Root URL of the handling backend server.
        :return: None.
        """
        with self._lock:
            self._session_to_backend[session_id] = backend_url.rstrip("/")

    def get_backend_for_session(self, session_id: str) -> Optional[str]:
        """
        Retrieve the backend owning a session if known.

        :param session_id: Target session identifier.
        :return: Backend root URL or None if unmapped.
        """
        with self._lock:
            return self._session_to_backend.get(session_id, None)

    def unregister_session(self, session_id: str) -> None:
        """
        Remove a session mapping on deletion.

        :param session_id: Target session identifier.
        :return: None.
        """
        with self._lock:
            if session_id in self._session_to_backend:
                del self._session_to_backend[session_id]
            else:
                pass

    def list_mappings(self) -> Dict[str, str]:
        """
        Get a snapshot of all active session-to-backend mappings.

        :return: Dictionary of session_id to backend_url.
        """
        with self._lock:
            result: Dict[str, str] = dict()
            for k, v in self._session_to_backend.items():
                result[k] = v
            return result


class SessionRouterRegistry:
    """
    Process-wide container for SessionRouter singleton.
    """

    __slots__ = ()

    _instance: Optional[SessionRouter] = None
    _init_lock: threading.Lock = threading.Lock()

    @classmethod
    def get_router(cls) -> SessionRouter:
        """
        Get or initialize the shared SessionRouter instance.

        :return: SessionRouter instance.
        """
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    cls._instance = SessionRouter()
                else:
                    pass
        else:
            pass

        return cls._instance


def extract_session_id_from_path(path: str) -> Optional[str]:
    """
    Extract session ID from URL paths matching /api/circuits/{id} or /api/calculations/{id}.

    :param path: Request path string.
    :return: Session ID if matched, None otherwise.
    """
    raw_segments: List[str] = path.strip("/").split("/")
    parts: List[str] = list()
    for seg in raw_segments:
        if len(seg) > 0:
            parts.append(seg)
        else:
            pass

    reserved_endpoints: set[str] = set(["upload", "new", "demo", "database"])

    # Pattern: /api/circuits/{session_id}/...
    if len(parts) >= 3 and parts[0] == "api" and parts[1] == "circuits":
        candidate: str = parts[2]
        if candidate not in reserved_endpoints:
            return candidate
        else:
            return None
    # Pattern: /api/calculations/{session_id}/...
    elif len(parts) >= 3 and parts[0] == "api" and parts[1] == "calculations":
        return parts[2]
    # Pattern: /ws/telemetry/{session_id}
    elif len(parts) >= 3 and parts[0] == "ws" and parts[1] == "telemetry":
        return parts[2]
    else:
        return None


def resolve_target_backend(path: str) -> str:
    """
    Determine the appropriate backend for a given request path.

    :param path: Subpath of the incoming request.
    :return: Target backend root URL string.
    """
    # Interactive models live on the primary server; load balancing a read would
    # otherwise silently select a server that does not own the MultiCircuit.
    if path.strip("/").split("/")[:2] in (["api", "circuits"], ["api", "calculations"], ["api", "db"], ["ws", "telemetry"]):
        return WebGatewaySettingsRegistry.get_settings().model_server_url
    else:
        pass
    router: SessionRouter = SessionRouterRegistry.get_router()
    session_id: Optional[str] = extract_session_id_from_path(path=path)

    if session_id is not None:
        mapped_backend: Optional[str] = router.get_backend_for_session(session_id=session_id)
        if mapped_backend is not None:
            return mapped_backend
        else:
            cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
            return cluster_mgr.select_backend()
    else:
        cluster_mgr = ClusterManagerRegistry.get_manager()
        return cluster_mgr.select_backend()


def build_filtered_headers(request_headers: Any) -> Dict[str, str]:
    """
    Build filtered forwarding headers excluding hop-by-hop HTTP headers.

    :param request_headers: Incoming Starlette Headers object.
    :return: Filtered headers dictionary.
    """
    excluded_headers: set[str] = set([
        "host",
        "api-key",
        "content-length",
        "connection",
        "upgrade",
        "sec-websocket-key",
        "sec-websocket-version",
        "sec-websocket-extensions",
    ])
    forwarded: Dict[str, str] = dict()

    for key, value in request_headers.items():
        lower_key: str = key.lower()
        if lower_key not in excluded_headers:
            forwarded[key] = value
        else:
            pass

    return forwarded


async def forward_http_request(request: Request,
                               subpath: str,
                               http_client: httpx.AsyncClient) -> Response:
    """
    Forward one incoming HTTP request to the selected VeraGridServer backend.

    :param request: FastAPI/Starlette Request object.
    :param subpath: Relative path being accessed on the backend.
    :param http_client: Shared httpx AsyncClient.
    :return: Starlette Response object with forwarded content.
    """
    backend_url: str = resolve_target_backend(path=subpath)
    target_url: str = f"{backend_url}/{subpath.lstrip('/')}"

    # Read incoming request body
    body_content: bytes = await request.body()
    forwarded_headers: Dict[str, str] = build_filtered_headers(request.headers)
    gateway_settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    if backend_url == gateway_settings.model_server_url:
        forwarded_headers["API-Key"] = gateway_settings.server_api_key
    else:
        pass

    try:
        backend_response = await http_client.request(
            method=request.method,
            url=target_url,
            params=dict(request.query_params),
            headers=forwarded_headers,
            content=body_content,
        )
    except Exception as exc:
        return Response(
            content=json.dumps(dict(detail=f"Backend unavailable ({backend_url}). "
                                    "Start VeraGridServer and check --server-url and --server-api-key. "
                                    f"Connection error: {exc}")),
            status_code=502,
            media_type="application/json",
        )

    # If this was a creation request that returned a session_id, record affinity
    response_content: bytes = backend_response.content
    content_type: str = backend_response.headers.get("content-type", "")

    if backend_response.status_code == 200 and "application/json" in content_type:
        try:
            payload: Dict[str, Any] = backend_response.json()
            creates_session: bool = subpath.rstrip("/") in ("api/circuits/new", "api/circuits/upload") or subpath.startswith(("api/circuits/demo/", "api/circuits/database/"))
            if creates_session and isinstance(payload, dict) and "session_id" in payload:
                new_session_id: str = payload["session_id"]
                router: SessionRouter = SessionRouterRegistry.get_router()
                router.register_session(session_id=new_session_id, backend_url=backend_url)
                cluster_mgr_created: ClusterManager = ClusterManagerRegistry.get_manager()
                target_created_node: Optional[BackendNode] = cluster_mgr_created.get_node(url=backend_url)
                if target_created_node is not None:
                    target_created_node.increment_sessions()
                else:
                    pass
            else:
                pass
        except Exception:
            pass
    else:
        pass

    # If this was a deletion request, unregister affinity
    if request.method == "DELETE" and backend_response.is_success and len(subpath.strip("/").split("/")) == 3:
        session_id_to_del: Optional[str] = extract_session_id_from_path(path=subpath)
        if session_id_to_del is not None:
            router = SessionRouterRegistry.get_router()
            del_backend: Optional[str] = router.get_backend_for_session(session_id=session_id_to_del)
            router.unregister_session(session_id=session_id_to_del)
            if del_backend is not None:
                cluster_mgr_del: ClusterManager = ClusterManagerRegistry.get_manager()
                del_node: Optional[BackendNode] = cluster_mgr_del.get_node(url=del_backend)
                if del_node is not None:
                    del_node.decrement_sessions()
                else:
                    pass
            else:
                pass
        else:
            pass
    else:
        pass

    excluded_response_headers: set[str] = set(["content-length", "content-encoding", "transfer-encoding"])
    response_headers: Dict[str, str] = dict()
    for h_name, h_val in backend_response.headers.items():
        if h_name.lower() not in excluded_response_headers:
            response_headers[h_name] = h_val
        else:
            pass

    return Response(
        content=response_content,
        status_code=backend_response.status_code,
        headers=response_headers,
        media_type=content_type,
    )


async def pipe_client_to_backend(client_ws: WebSocket, backend_ws: Any) -> None:
    """
    Pipe incoming messages from client browser WebSocket to backend WebSocket.

    :param client_ws: Client WebSocket connection.
    :param backend_ws: Backend WebSocket client connection.
    :return: None.
    """
    try:
        while True:
            client_msg = await client_ws.receive()
            if "text" in client_msg and client_msg["text"] is not None:
                await backend_ws.send(client_msg["text"])
            elif "bytes" in client_msg and client_msg["bytes"] is not None:
                await backend_ws.send(client_msg["bytes"])
            else:
                break
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    except Exception:
        pass


async def pipe_backend_to_client(backend_ws: Any, client_ws: WebSocket) -> None:
    """
    Pipe incoming messages from backend WebSocket to client browser WebSocket.

    :param backend_ws: Backend WebSocket client connection.
    :param client_ws: Client WebSocket connection.
    :return: None.
    """
    try:
        async for backend_msg in backend_ws:
            if isinstance(backend_msg, str):
                await client_ws.send_text(backend_msg)
            elif isinstance(backend_msg, bytes):
                await client_ws.send_bytes(backend_msg)
            else:
                pass
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    except Exception:
        pass


async def forward_websocket_connection(client_ws: WebSocket, subpath: str) -> None:
    """
    Bridge client WebSocket connection to the owning VeraGridServer backend WebSocket.

    :param client_ws: Client browser WebSocket instance.
    :param subpath: Target WebSocket subpath (e.g. ws/telemetry/{session_id}).
    :return: None.
    """
    await client_ws.accept()

    backend_url: str = resolve_target_backend(path=subpath)
    # Convert http:// or https:// scheme to ws:// or wss://
    ws_scheme: str = ""
    if backend_url.startswith("https"):
        ws_scheme = "wss"
    else:
        ws_scheme = "ws"

    backend_authority: str = backend_url.split("://", 1)[-1]
    backend_ws_target: str = f"{ws_scheme}://{backend_authority}/{subpath.lstrip('/')}"

    gateway_settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    backend_headers: Dict[str, str] = dict()
    if backend_url == gateway_settings.model_server_url:
        backend_headers["API-Key"] = gateway_settings.server_api_key
    else:
        pass
    try:
        async with websockets.connect(backend_ws_target, additional_headers=backend_headers) as backend_ws:
            client_task = asyncio.create_task(pipe_client_to_backend(client_ws=client_ws, backend_ws=backend_ws))
            backend_task = asyncio.create_task(pipe_backend_to_client(backend_ws=backend_ws, client_ws=client_ws))

            done, pending = await asyncio.wait(
                list([client_task, backend_task]),
                return_when=asyncio.FIRST_COMPLETED,
            )

            for task in pending:
                task.cancel()
    except Exception as exc:
        try:
            await client_ws.close(code=1011, reason=f"Backend connection failed: {exc}")
        except Exception:
            pass
