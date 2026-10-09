# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator, Dict, List, Any, Optional
from fastapi import FastAPI, Request, Response, WebSocket, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
import httpx

from VeraGridWeb.__version__ import __VeraGridWeb_VERSION__
from VeraGridWeb.settings import WebGatewaySettings, WebGatewaySettingsRegistry
from VeraGridWeb.proxy import (
    forward_http_request,
    forward_websocket_connection,
    SessionRouterRegistry,
    SessionRouter,
)
from VeraGridWeb.endpoints import circuits
from VeraGridWeb.endpoints import calculations
from VeraGridWeb.endpoints import ws_telemetry
from VeraGridWeb.endpoints import server_backend
from VeraGridWeb.endpoints import cluster
from VeraGridWeb.endpoints import auth
from VeraGridWeb.cluster.cluster_manager import ClusterManager, ClusterManagerRegistry


class AppClientProvider:
    """
    Callable provider extracting the active httpx.AsyncClient from FastAPI state.
    """

    __slots__ = ("_app",)

    def __init__(self, app_instance: FastAPI) -> None:
        """
        Initialize provider with the FastAPI application instance.

        :param app_instance: FastAPI application.
        :return: None.
        """
        self._app: FastAPI = app_instance

    def get_client(self) -> httpx.AsyncClient:
        """
        Get the shared httpx.AsyncClient.

        :return: httpx.AsyncClient instance.
        """
        return self._app.state.http_client


def get_gateway_http_client(app_instance: FastAPI) -> httpx.AsyncClient:
    """
    Retrieve or lazily initialize the shared HTTP client on the application state.

    :param app_instance: FastAPI application instance.
    :return: AsyncClient instance.
    """
    existing_client: Optional[httpx.AsyncClient] = app_instance.state._state.get("http_client", None)
    if existing_client is not None:
        return existing_client
    else:
        settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
        new_client: httpx.AsyncClient = httpx.AsyncClient(
            timeout=settings.get_timeout(),
            follow_redirects=True,
        )
        app_instance.state.http_client = new_client
        return new_client


@asynccontextmanager
async def lifespan(app_instance: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage the lifecycle of the VeraGridWeb gateway application.

    :param app_instance: The FastAPI application instance.
    :return: Async generator yielding execution back to FastAPI.
    """
    # 1. Initialize shared asynchronous HTTP client for proxying
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    app_instance.state.http_client = httpx.AsyncClient(
        timeout=settings.get_timeout(),
        follow_redirects=True,
    )

    # 2. Start continuous cluster health check background task
    client_provider: AppClientProvider = AppClientProvider(app_instance=app_instance)
    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    cluster_mgr.start_heartbeat_worker(client_getter=client_provider.get_client)

    yield

    # 3. Stop cluster health check worker
    cluster_mgr.stop_heartbeat_worker()

    # 4. Cleanly close asynchronous HTTP client
    existing_client: Optional[httpx.AsyncClient] = app_instance.state._state.get("http_client", None)
    if existing_client is not None:
        await existing_client.aclose()
    else:
        pass


app: FastAPI = FastAPI(
    title="VeraGrid Web",
    version=__VeraGridWeb_VERSION__,
    description="VeraGrid Web Application & Multi-Backend Gateway",
    lifespan=lifespan,
)

# Register application feature routers
app.include_router(circuits.router)
app.include_router(calculations.router)
app.include_router(ws_telemetry.router)
app.include_router(server_backend.router)
app.include_router(cluster.router)
app.include_router(auth.router)


# Mount static application directory
static_directory: Path = Path(__file__).resolve().parent / "static"
if static_directory.exists():
    app.mount("/app", StaticFiles(directory=str(static_directory), html=True), name="static_app")
else:
    pass


@app.get("/")
def root_redirect() -> RedirectResponse:
    """
    Redirect root path to the web application shell.

    :return: RedirectResponse pointing to /app/.
    """
    return RedirectResponse(url="/app/")


@app.get("/api/backends")
async def list_backends() -> Dict[str, Any]:
    """
    List configured backends, their health status, and active session assignments.

    :return: Dictionary containing backend statuses and session mappings.
    """
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    router: SessionRouter = SessionRouterRegistry.get_router()
    backends: List[str] = settings.get_backends()
    http_client: httpx.AsyncClient = get_gateway_http_client(app_instance=app)

    backend_statuses: List[Dict[str, Any]] = list()

    for b_url in backends:
        is_healthy: bool = False
        health_message: str = ""
        try:
            resp = await http_client.get(f"{b_url}/api/circuits", timeout=3.0)
            if resp.status_code == 200:
                is_healthy = True
                health_message = "Online"
            else:
                health_message = f"HTTP {resp.status_code}"
        except Exception as exc:
            health_message = f"Unreachable: {exc}"

        backend_statuses.append(dict({
            "url": b_url,
            "healthy": is_healthy,
            "status": health_message,
        }))

    return dict({
        "backends": backend_statuses,
        "session_mappings": router.list_mappings(),
    })


@app.post("/api/backends/register")
async def register_backend(request: Request) -> Dict[str, Any]:
    """
    Register a new VeraGridServer backend URL dynamically.

    :param request: Incoming Request containing JSON payload with 'url'.
    :return: Success confirmation and current backends list.
    """
    body: Dict[str, Any] = await request.json()
    url: str = body.get("url", "")
    if len(url) == 0:
        raise HTTPException(status_code=400, detail="Missing required 'url' parameter")
    else:
        pass

    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    added: bool = settings.add_backend(backend_url=url)

    if not added:
        raise HTTPException(status_code=400, detail="Backend already registered")
    else:
        pass

    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    cluster_mgr.add_node(url=url)

    return dict({
        "message": f"Backend registered: {url}",
        "backends": settings.get_backends(),
    })


@app.delete("/api/backends/unregister")
async def unregister_backend(request: Request) -> Dict[str, Any]:
    """
    Unregister an existing VeraGridServer backend URL.

    :param request: Incoming Request containing JSON payload or query param with 'url'.
    :return: Success confirmation and current backends list.
    """
    url: str = ""
    try:
        body: Dict[str, Any] = await request.json()
        url = body.get("url", "")
    except Exception:
        url = str(request.query_params.get("url", ""))

    if len(url) == 0:
        url = str(request.query_params.get("url", ""))
    else:
        pass

    if len(url) == 0:
        raise HTTPException(status_code=400, detail="Missing required 'url' parameter")
    else:
        pass

    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    removed: bool = settings.remove_backend(backend_url=url)

    if not removed:
        raise HTTPException(status_code=400, detail="Backend not found or cannot remove only backend")
    else:
        pass

    cluster_mgr_del: ClusterManager = ClusterManagerRegistry.get_manager()
    cluster_mgr_del.remove_node(url=url)

    return dict({
        "message": f"Backend unregistered: {url}",
        "backends": settings.get_backends(),
    })


@app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
async def proxy_api_route(full_path: str, request: Request) -> Response:
    """
    Forward all API requests to the selected VeraGridServer backend instance.

    :param full_path: Target API subpath under /api/.
    :param request: Incoming Request object.
    :return: Response forwarded from backend.
    """
    http_client: httpx.AsyncClient = get_gateway_http_client(app_instance=app)
    return await forward_http_request(
        request=request,
        subpath=f"api/{full_path}",
        http_client=http_client,
    )


@app.websocket("/ws/{full_path:path}")
async def proxy_websocket_route(full_path: str, websocket: WebSocket) -> None:
    """
    Forward incoming WebSocket connections to the owning VeraGridServer backend instance.

    :param full_path: Target WebSocket subpath under /ws/.
    :param websocket: Incoming WebSocket connection.
    :return: None.
    """
    await forward_websocket_connection(
        client_ws=websocket,
        subpath=f"ws/{full_path}",
    )
