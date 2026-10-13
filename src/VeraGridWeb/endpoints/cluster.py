# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Request
import httpx

from VeraGridWeb.cluster.cluster_manager import (
    ClusterManager,
    ClusterManagerRegistry,
    DispatchStrategy,
    parse_strategy,
)
from VeraGridWeb.cluster.node import BackendNode
from VeraGridWeb.proxy import SessionRouter, SessionRouterRegistry
from VeraGridWeb.settings import WebGatewaySettings, WebGatewaySettingsRegistry

router: APIRouter = APIRouter(prefix="/api/cluster", tags=["cluster"])


def get_shared_http_client(request: Request) -> httpx.AsyncClient:
    """
    Extract shared httpx.AsyncClient from FastAPI application state.

    :param request: Incoming Request object.
    :return: AsyncClient instance.
    """
    app_state: Any = request.app.state
    existing_client: Optional[httpx.AsyncClient] = getattr(app_state, "http_client", None)
    if existing_client is not None:
        return existing_client
    else:
        settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
        fallback_client: httpx.AsyncClient = httpx.AsyncClient(timeout=settings.get_timeout())
        return fallback_client


@router.get("/nodes")
async def list_cluster_nodes() -> Dict[str, Any]:
    """
    List all registered cluster worker nodes, their health status, latency, and active load.

    :return: Cluster state telemetry payload dictionary.
    """
    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    session_router: SessionRouter = SessionRouterRegistry.get_router()
    nodes: List[BackendNode] = cluster_mgr.list_nodes()

    node_payloads: List[Dict[str, Any]] = list()
    for n in nodes:
        node_payloads.append(n.to_dict())

    available_count: int = len(cluster_mgr.get_available_nodes())

    return dict({
        "nodes": node_payloads,
        "strategy": cluster_mgr.get_strategy().value,
        "total_nodes": len(nodes),
        "online_nodes": available_count,
        "session_mappings": session_router.list_mappings(),
    })


@router.post("/nodes")
async def add_cluster_node(request: Request) -> Dict[str, Any]:
    """
    Dynamically register a new VeraGridServer worker node in the cluster.

    :param request: Incoming Request containing JSON payload with 'url'.
    :return: Confirmation payload.
    """
    body: Dict[str, Any] = await request.json()
    url: str = body.get("url", "")
    if len(url.strip()) == 0:
        raise HTTPException(status_code=400, detail="Missing required 'url' parameter")
    else:
        pass

    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()

    added: bool = cluster_mgr.add_node(url=url)
    if not added:
        raise HTTPException(status_code=400, detail="Node already registered in cluster")
    else:
        settings.add_backend(backend_url=url)

    # Immediately perform an initial health probe on the new node
    new_node: Optional[BackendNode] = cluster_mgr.get_node(url=url)
    if new_node is not None:
        client: httpx.AsyncClient = get_shared_http_client(request=request)
        await cluster_mgr.probe_single_node(node=new_node, client=client)
    else:
        pass

    return dict({
        "message": f"Cluster node registered: {url}",
        "node": new_node.to_dict() if new_node is not None else dict(),
    })


@router.delete("/nodes")
async def remove_cluster_node(request: Request) -> Dict[str, Any]:
    """
    Unregister a worker node from the cluster.

    :param request: Incoming Request with 'url' query param or JSON payload.
    :return: Confirmation payload.
    """
    target_url: str = request.query_params.get("url", "")
    if len(target_url) == 0:
        try:
            body: Dict[str, Any] = await request.json()
            target_url = body.get("url", "")
        except Exception:
            target_url = ""
    else:
        pass

    if len(target_url.strip()) == 0:
        raise HTTPException(status_code=400, detail="Missing required 'url' parameter")
    else:
        pass

    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()

    removed: bool = cluster_mgr.remove_node(url=target_url)
    if not removed:
        raise HTTPException(status_code=400, detail="Node not found or cannot remove the only remaining node")
    else:
        settings.remove_backend(backend_url=target_url)

    return dict({
        "message": f"Cluster node removed: {target_url}",
        "remaining_nodes": [n.to_dict() for n in cluster_mgr.list_nodes()],
    })


@router.post("/nodes/drain")
async def drain_cluster_node(request: Request) -> Dict[str, Any]:
    """
    Transition a worker node to DRAINING so it accepts no new sessions.

    :param request: Incoming Request containing 'url'.
    :return: Confirmation payload.
    """
    body: Dict[str, Any] = await request.json()
    url: str = body.get("url", "")
    if len(url.strip()) == 0:
        raise HTTPException(status_code=400, detail="Missing required 'url' parameter")
    else:
        pass

    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    drained: bool = cluster_mgr.drain_node(url=url)
    if not drained:
        raise HTTPException(status_code=404, detail="Node not found")
    else:
        pass

    node: Optional[BackendNode] = cluster_mgr.get_node(url=url)
    return dict({
        "message": f"Node transitioned to DRAINING: {url}",
        "node": node.to_dict() if node is not None else dict(),
    })


@router.post("/nodes/undrain")
async def undrain_cluster_node(request: Request) -> Dict[str, Any]:
    """
    Restore a DRAINING worker node back to ONLINE status.

    :param request: Incoming Request containing 'url'.
    :return: Confirmation payload.
    """
    body: Dict[str, Any] = await request.json()
    url: str = body.get("url", "")
    if len(url.strip()) == 0:
        raise HTTPException(status_code=400, detail="Missing required 'url' parameter")
    else:
        pass

    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    restored: bool = cluster_mgr.undrain_node(url=url)
    if not restored:
        raise HTTPException(status_code=404, detail="Node not found")
    else:
        pass

    node: Optional[BackendNode] = cluster_mgr.get_node(url=url)
    return dict({
        "message": f"Node restored to ONLINE: {url}",
        "node": node.to_dict() if node is not None else dict(),
    })


@router.get("/strategy")
def get_dispatch_strategy() -> Dict[str, str]:
    """
    Query currently active cluster load balancing strategy.

    :return: Strategy payload dictionary.
    """
    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    return dict({
        "strategy": cluster_mgr.get_strategy().value,
    })


@router.put("/strategy")
async def update_dispatch_strategy(request: Request) -> Dict[str, str]:
    """
    Update cluster load balancing strategy dynamically.

    :param request: Incoming Request containing 'strategy' string.
    :return: Confirmation payload dictionary.
    """
    body: Dict[str, Any] = await request.json()
    strategy_str: str = body.get("strategy", "")
    if len(strategy_str.strip()) == 0:
        raise HTTPException(status_code=400, detail="Missing 'strategy' parameter")
    else:
        pass

    target_strategy: DispatchStrategy = parse_strategy(strategy_name=strategy_str)
    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    cluster_mgr.set_strategy(strategy=target_strategy)

    return dict({
        "message": f"Dispatch strategy updated to: {target_strategy.value}",
        "strategy": target_strategy.value,
    })


@router.post("/probe")
async def probe_cluster_nodes(request: Request) -> Dict[str, Any]:
    """
    Execute immediate asynchronous health check ping across all cluster nodes.

    :param request: Incoming Request object.
    :return: Updated nodes status list.
    """
    client: httpx.AsyncClient = get_shared_http_client(request=request)
    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    await cluster_mgr.probe_all_nodes(client=client)

    return dict({
        "nodes": [n.to_dict() for n in cluster_mgr.list_nodes()],
        "online_nodes": len(cluster_mgr.get_available_nodes()),
    })


@router.post("/sync")
async def sync_master_cluster_workers(request: Request) -> Dict[str, Any]:
    """
    Query a master VeraGridServer instance and auto-register all reported child workers.

    :param request: Incoming Request containing optional 'master_url'.
    :return: Discovery summary payload.
    """
    body: Dict[str, Any] = await request.json()
    master_url: str = body.get("master_url", "")
    if len(master_url.strip()) == 0:
        settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
        backends: List[str] = settings.get_backends()
        master_url = backends[0] if len(backends) > 0 else "http://127.0.0.1:8000"
    else:
        pass

    client: httpx.AsyncClient = get_shared_http_client(request=request)
    cluster_mgr: ClusterManager = ClusterManagerRegistry.get_manager()
    newly_added: List[str] = await cluster_mgr.sync_with_master_server(master_url=master_url, client=client)

    return dict({
        "master_url": master_url,
        "newly_registered": newly_added,
        "total_nodes": len(cluster_mgr.list_nodes()),
        "nodes": [n.to_dict() for n in cluster_mgr.list_nodes()],
    })
