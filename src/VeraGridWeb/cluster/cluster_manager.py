# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import asyncio
import threading
import time
from enum import Enum
from typing import Dict, List, Optional, Any, Callable
import httpx

from VeraGridWeb.cluster.node import NodeState, BackendNode


class DispatchStrategy(Enum):
    """
    Load balancing algorithms for routing circuit sessions and simulations.
    """
    LEAST_SESSIONS = "least_sessions"
    LEAST_LATENCY = "least_latency"
    ROUND_ROBIN = "round_robin"


def parse_strategy(strategy_name: str) -> DispatchStrategy:
    """
    Convert a string into a DispatchStrategy enum member.

    :param strategy_name: Raw strategy string.
    :return: Matched DispatchStrategy enum or default LEAST_SESSIONS.
    """
    normalized: str = strategy_name.lower().strip()
    if normalized == "round_robin":
        return DispatchStrategy.ROUND_ROBIN
    elif normalized == "least_latency":
        return DispatchStrategy.LEAST_LATENCY
    else:
        return DispatchStrategy.LEAST_SESSIONS


class ClusterManager:
    """
    Central manager for cluster nodes, health probing, and dynamic dispatching.
    """

    __slots__ = (
        "_nodes",
        "_lock",
        "_strategy",
        "_round_robin_index",
        "_failure_threshold",
        "_heartbeat_interval",
        "_heartbeat_task",
        "_is_running",
    )

    def __init__(self,
                 initial_backends: Optional[List[str]] = None,
                 strategy: DispatchStrategy = DispatchStrategy.LEAST_SESSIONS,
                 failure_threshold: int = 3,
                 heartbeat_interval: float = 5.0) -> None:
        """
        Initialize the cluster manager.

        :param initial_backends: List of backend server URLs.
        :param strategy: Initial load balancing strategy.
        :param failure_threshold: Failures before marking node OFFLINE.
        :param heartbeat_interval: Seconds between background health checks.
        :return: None.
        """
        self._nodes: Dict[str, BackendNode] = dict()
        self._lock: threading.Lock = threading.Lock()
        self._strategy: DispatchStrategy = strategy
        self._round_robin_index: int = 0
        self._failure_threshold: int = failure_threshold
        self._heartbeat_interval: float = heartbeat_interval
        self._heartbeat_task: Optional[asyncio.Task[None]] = None
        self._is_running: bool = False

        if initial_backends is not None and len(initial_backends) > 0:
            for b in initial_backends:
                cleaned: str = b.rstrip("/")
                if len(cleaned) > 0:
                    self._nodes[cleaned] = BackendNode(url=cleaned)
                else:
                    pass
        else:
            default_url: str = "http://127.0.0.1:8000"
            self._nodes[default_url] = BackendNode(url=default_url)

    def get_strategy(self) -> DispatchStrategy:
        """
        Get currently active dispatch strategy.

        :return: DispatchStrategy enum member.
        """
        with self._lock:
            return self._strategy

    def set_strategy(self, strategy: DispatchStrategy) -> None:
        """
        Set active dispatch strategy.

        :param strategy: New DispatchStrategy enum member.
        :return: None.
        """
        with self._lock:
            self._strategy = strategy

    def get_heartbeat_interval(self) -> float:
        """
        Get the heartbeat polling interval in seconds.

        :return: Heartbeat interval float.
        """
        return self._heartbeat_interval

    def set_heartbeat_interval(self, interval: float) -> None:
        """
        Set the heartbeat polling interval in seconds.

        :param interval: Polling interval float.
        :return: None.
        """
        self._heartbeat_interval = max(interval, 1.0)

    def get_failure_threshold(self) -> int:
        """
        Get consecutive failure threshold before circuit tripping.

        :return: Threshold integer.
        """
        return self._failure_threshold

    def set_failure_threshold(self, threshold: int) -> None:
        """
        Set consecutive failure threshold before circuit tripping.

        :param threshold: Threshold integer.
        :return: None.
        """
        self._failure_threshold = max(threshold, 1)

    def add_node(self, url: str) -> bool:
        """
        Register a new backend node in the cluster pool.

        :param url: Worker URL to register.
        :return: True if newly added, False if already present.
        """
        cleaned: str = url.rstrip("/")
        if len(cleaned) == 0:
            return False
        else:
            pass

        with self._lock:
            if cleaned not in self._nodes:
                self._nodes[cleaned] = BackendNode(url=cleaned)
                return True
            else:
                return False

    def remove_node(self, url: str) -> bool:
        """
        Unregister a backend node from the cluster.

        :param url: Worker URL to remove.
        :return: True if removed, False if not found or cannot remove only node.
        """
        cleaned: str = url.rstrip("/")
        with self._lock:
            if cleaned in self._nodes and len(self._nodes) > 1:
                del self._nodes[cleaned]
                return True
            else:
                return False

    def drain_node(self, url: str) -> bool:
        """
        Mark a node as DRAINING so it finishes active work but accepts no new assignments.

        :param url: Worker URL to drain.
        :return: True if found and set to DRAINING, False otherwise.
        """
        cleaned: str = url.rstrip("/")
        with self._lock:
            target_node: Optional[BackendNode] = self._nodes.get(cleaned, None)
            if target_node is not None:
                target_node.set_state(state=NodeState.DRAINING)
                return True
            else:
                return False

    def undrain_node(self, url: str) -> bool:
        """
        Restore a DRAINING node back to ONLINE status.

        :param url: Worker URL to restore.
        :return: True if found and restored, False otherwise.
        """
        cleaned: str = url.rstrip("/")
        with self._lock:
            target_node: Optional[BackendNode] = self._nodes.get(cleaned, None)
            if target_node is not None:
                target_node.set_state(state=NodeState.ONLINE)
                return True
            else:
                return False

    def get_node(self, url: str) -> Optional[BackendNode]:
        """
        Lookup a specific backend node by URL.

        :param url: Target worker URL.
        :return: BackendNode instance or None.
        """
        cleaned: str = url.rstrip("/")
        with self._lock:
            return self._nodes.get(cleaned, None)

    def list_nodes(self) -> List[BackendNode]:
        """
        Get snapshot list of all registered backend nodes.

        :return: List of BackendNode instances.
        """
        with self._lock:
            result: List[BackendNode] = list()
            for n in self._nodes.values():
                result.append(n)
            return result

    def get_available_nodes(self) -> List[BackendNode]:
        """
        Get list of nodes eligible for receiving new work (ONLINE or DEGRADED).

        :return: List of available BackendNode instances.
        """
        with self._lock:
            available: List[BackendNode] = list()
            for n in self._nodes.values():
                if n.is_available():
                    available.append(n)
                else:
                    pass
            return available

    def select_backend(self, strategy: Optional[DispatchStrategy] = None) -> str:
        """
        Select the optimal backend URL for a new simulation session according to dispatch policy.

        :param strategy: Optional strategy override; uses cluster default if None.
        :return: Chosen backend root URL string.
        """
        with self._lock:
            if len(self._nodes) == 0:
                return "http://127.0.0.1:8000"
            else:
                pass

            active_strategy: DispatchStrategy = strategy if strategy is not None else self._strategy

            # 1. Filter healthy/available nodes
            available_nodes: List[BackendNode] = list()
            for node in self._nodes.values():
                if node.is_available():
                    available_nodes.append(node)
                else:
                    pass

            # 2. Fall back to all nodes if all are currently OFFLINE
            candidate_pool: List[BackendNode] = available_nodes if len(available_nodes) > 0 else list(self._nodes.values())

            # 3. Apply selected strategy
            if active_strategy == DispatchStrategy.ROUND_ROBIN:
                selected_node: BackendNode = candidate_pool[self._round_robin_index % len(candidate_pool)]
                self._round_robin_index = (self._round_robin_index + 1) % len(candidate_pool)
                return selected_node.get_url()

            elif active_strategy == DispatchStrategy.LEAST_LATENCY:
                best_node: BackendNode = candidate_pool[0]
                best_latency: float = best_node.get_latency_ms()
                for node in candidate_pool:
                    curr_latency: float = node.get_latency_ms()
                    if curr_latency < best_latency:
                        best_latency = curr_latency
                        best_node = node
                    else:
                        pass
                return best_node.get_url()

            else:
                # Default: LEAST_SESSIONS (with latency tie-breaker)
                best_node = candidate_pool[0]
                best_sessions: int = best_node.get_active_sessions()
                best_latency = best_node.get_latency_ms()

                for node in candidate_pool:
                    curr_sessions: int = node.get_active_sessions()
                    curr_latency = node.get_latency_ms()
                    if curr_sessions < best_sessions:
                        best_sessions = curr_sessions
                        best_latency = curr_latency
                        best_node = node
                    elif curr_sessions == best_sessions:
                        if curr_latency < best_latency:
                            best_latency = curr_latency
                            best_node = node
                        else:
                            pass
                    else:
                        pass
                return best_node.get_url()

    async def probe_single_node(self, node: BackendNode, client: httpx.AsyncClient) -> None:
        """
        Perform one asynchronous HTTP health check ping against a specific node.

        :param node: Target BackendNode instance to probe.
        :param client: Asynchronous HTTP client.
        :return: None.
        """
        probe_url: str = f"{node.get_url()}/api/circuits"
        start_time: float = time.perf_counter()

        try:
            resp = await client.get(probe_url, timeout=4.0)
            elapsed_ms: float = (time.perf_counter() - start_time) * 1000.0
            if resp.status_code == 200:
                node.record_success(latency_ms=elapsed_ms)
            else:
                node.record_failure(
                    error_msg=f"HTTP {resp.status_code}",
                    failure_threshold=self._failure_threshold,
                )
        except Exception as exc:
            node.record_failure(
                error_msg=f"Unreachable: {str(exc)}",
                failure_threshold=self._failure_threshold,
            )

    async def probe_all_nodes(self, client: httpx.AsyncClient) -> None:
        """
        Concurrently probe all registered cluster nodes using asyncio.gather.

        :param client: Asynchronous HTTP client.
        :return: None.
        """
        nodes: List[BackendNode] = self.list_nodes()
        tasks: List[Any] = list()
        for n in nodes:
            tasks.append(self.probe_single_node(node=n, client=client))

        if len(tasks) > 0:
            await asyncio.gather(*tasks, return_exceptions=True)
        else:
            pass

    async def sync_with_master_server(self, master_url: str, client: httpx.AsyncClient) -> List[str]:
        """
        Query master VeraGridServer instance to discover registered child worker services.

        :param master_url: Master node root URL.
        :param client: Asynchronous HTTP client.
        :return: List of discovered and registered worker URLs.
        """
        clean_master: str = master_url.rstrip("/")
        query_url: str = f"{clean_master}/registered_child_servers"
        newly_registered: List[str] = list()

        try:
            resp = await client.get(query_url, timeout=5.0)
            if resp.status_code == 200:
                data: Dict[str, Any] = resp.json()
                for key, worker_info in data.items():
                    if isinstance(worker_info, dict):
                        ip: Optional[str] = worker_info.get("ip", None)
                        port: Optional[int] = worker_info.get("port", None)
                        if ip is not None and port is not None:
                            constructed_url: str = f"http://{ip}:{port}"
                            added: bool = self.add_node(url=constructed_url)
                            if added:
                                newly_registered.append(constructed_url)
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
            else:
                pass
        except Exception:
            pass

        return newly_registered

    async def _heartbeat_worker_loop(self, client_getter: Callable[[], httpx.AsyncClient]) -> None:
        """
        Continuous background heartbeat task.

        :param client_getter: Callable returning the shared httpx.AsyncClient instance.
        :return: None.
        """
        while self._is_running:
            try:
                client: httpx.AsyncClient = client_getter()
                await self.probe_all_nodes(client=client)
            except asyncio.CancelledError:
                break
            except Exception:
                pass

            try:
                await asyncio.sleep(self._heartbeat_interval)
            except asyncio.CancelledError:
                break

    def start_heartbeat_worker(self, client_getter: Callable[[], httpx.AsyncClient]) -> None:
        """
        Launch the continuous background heartbeat task.

        :param client_getter: Callable returning the shared httpx.AsyncClient.
        :return: None.
        """
        if self._is_running:
            return
        else:
            pass

        self._is_running = True
        loop: asyncio.AbstractEventLoop = asyncio.get_event_loop()
        self._heartbeat_task = loop.create_task(self._heartbeat_worker_loop(client_getter=client_getter))

    def stop_heartbeat_worker(self) -> None:
        """
        Stop and cancel the background heartbeat task.

        :return: None.
        """
        self._is_running = False
        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()
            self._heartbeat_task = None
        else:
            pass


class ClusterManagerRegistry:
    """
    Singleton registry managing process-wide ClusterManager access.
    """

    __slots__ = ()

    _instance: Optional[ClusterManager] = None
    _init_lock: threading.Lock = threading.Lock()

    @classmethod
    def get_manager(cls) -> ClusterManager:
        """
        Get or initialize the shared ClusterManager singleton.

        :return: ClusterManager instance.
        """
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    cls._instance = ClusterManager()
                else:
                    pass
        else:
            pass

        return cls._instance

    @classmethod
    def set_manager(cls, manager: ClusterManager) -> None:
        """
        Override the ClusterManager singleton (useful for testing).

        :param manager: ClusterManager instance.
        :return: None.
        """
        with cls._init_lock:
            cls._instance = manager
