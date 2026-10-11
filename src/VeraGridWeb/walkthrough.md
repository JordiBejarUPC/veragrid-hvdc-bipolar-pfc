# Walkthrough - Clean VeraGridWeb Architecture, Dynamic GIS Map, & Server Clustering

## Summary of Accomplishments

1. **Restored `src/VeraGridServer` to 100% Pristine State**:
   - All modifications, temporary endpoints, and static mounts in `src/VeraGridServer/` were completely removed.
   - All 10 original server tests in `src/tests/Server/` pass with zero failures.
   - `src/VeraGridServer` remains 100% untouched and pristine.

2. **Dedicated Web Package in `src/VeraGridWeb`**:
   - Full web application, interactive CAD shell, SLD Canvas, MapLibre GIS, Equipment Tables, and Telemetry.
   - Interactive simulation endpoints (`/api/circuits`, `/api/calculations`, `/ws/telemetry`).
   - Remote database and job connector (`VeraGridServerClient`) allowing `VeraGridWeb` to import models from `VeraGridServer`'s PostgreSQL database (`/api/db`) and dispatch batch jobs.
   - Comprehensive architectural documentation in [`src/VeraGridWeb/README.md`](file:///home/santi/Git/eRoots/VeraGrid/src/VeraGridWeb/README.md).

3. **Multi-Backend Server Clustering & Dynamic Dispatch Engine**:
   - **`ClusterManager` and Node State Machine**:
     - Explicit states: `ONLINE`, `DEGRADED`, `OFFLINE`, `DRAINING`.
     - Circuit breaker: trips nodes offline after 3 consecutive ping failures, automatically recovers to online upon clean heartbeat.
     - Draining mode: gracefully exhausts existing sessions without assigning new workloads.
   - **Pluggable Load Balancing Strategies**:
     - `LEAST_SESSIONS` (default): routes new simulation sessions to nodes with the fewest active sessions, tie-breaking by lowest ping latency.
     - `LEAST_LATENCY`: routes to the fastest-responding node.
     - `ROUND_ROBIN`: deterministic cyclic dispatching.
   - **Master-Worker Auto-Discovery & Health Probing**:
     - Syncs child workers automatically from master via `GET /registered_child_servers`.
     - Non-blocking asynchronous heartbeat loop in FastAPI `lifespan` via `httpx.AsyncClient`.
   - **Session Tracking**:
     - Tracks session allocations and deallocations in `src/VeraGridWeb/proxy.py` to keep load statistics accurate in real time.

4. **Frontend Cluster Management UI**:
   - **Top-Bar Status Pill**:
     - Quick cluster summary indicator (`🌐 1/1 Nodes`) integrated directly into the top bar.
     - Automatically updates every 8 seconds via background polling.
   - **Cluster Management Modal**:
     - Real-time node table displaying URLs, status badges (`ONLINE`, `DEGRADED`, `OFFLINE`, `DRAINING`), ping latencies (ms), active session counts, weights, and last ping timestamps.
     - Dynamic dispatch strategy selector (`Least Sessions`, `Least Latency`, `Round Robin`).
     - Live action buttons to Drain, Undrain, or Remove nodes.
     - "Probe All" button for on-demand immediate health checking.
     - "Sync Master" button to pull child worker nodes from the master server.
     - Add-node form to register new backend workers dynamically.

5. **GIS Map Dynamic Branch & Bus Recoloring**:
   - Data-driven WebGL layer paint expressions for instant $O(1)$ GPU recoloring.
   - Thermal loading magnitude calculations from complex flows with color scale ($\le 30\%$ Cyan, $30\%-80\%$ Green, $80\%-100\%$ Amber, $>100\%$ Red).
   - Removed key-requiring basemaps in favor of keyless OpenFreeMap Dark/Light and OpenStreetMap.

---

## Architectural Layout

```mermaid
flowchart TD
    subgraph Browser ["Web Browser (Zero Framework Vanilla JS)"]
        UI["CAD Web Shell<br/>SLD Canvas 2D + MapLibre GIS (OpenFreeMap Dark)"]
        ClusterUI["Cluster Management Panel<br/>Status Pill & Live Telemetry Modal"]
    end

    subgraph VeraGridWeb ["src/VeraGridWeb Gateway (Port 3000)"]
        Static["Static Files (/app)"]
        ClusterMgr["ClusterManager<br/>Least-Sessions / Least-Latency / Round-Robin"]
        Heartbeat["Background Heartbeat Probe<br/>AsyncClient (Lifespan Loop)"]
        Proxy["Dynamic Proxy Router (/api/circuits, /api/calculations)"]
        ClusterAPI["Cluster Admin REST API (/api/cluster/*)"]
    end

    subgraph BackendCluster ["VeraGridServer Cluster (Pristine Backend Nodes)"]
        Master["Master Node (Port 8000)<br/>Worker Registry (/registered_child_servers)"]
        Worker1["Worker Node 1 (Port 8001)<br/>GridCal Engine Solvers"]
        Worker2["Worker Node 2 (Port 8002)<br/>GridCal Engine Solvers"]
    end

    UI -->|Serve Shell| Static
    ClusterUI -->|Monitor & Configure| ClusterAPI
    ClusterAPI --> ClusterMgr
    Heartbeat -->|Async Pings / Health| BackendCluster
    ClusterMgr -->|Auto-Discover Workers| Master
    UI -->|Simulations & Sessions| Proxy
    Proxy -->|Dynamic Dispatch| ClusterMgr
    ClusterMgr -->|Route Session| Master
    ClusterMgr -->|Route Session| Worker1
    ClusterMgr -->|Route Session| Worker2
```

---

## Test Verification Evidence

### 1. VeraGridWeb Test Suite (19/19 Passed)
```bash
uv run pytest src/tests/Web/ -v
```
Output:
```
src/tests/Web/test_cluster_orchestration.py::test_backend_node_state_machine_and_circuit_breaking PASSED [  5%]
src/tests/Web/test_cluster_orchestration.py::test_cluster_manager_registration_and_deregistration PASSED [ 10%]
src/tests/Web/test_cluster_orchestration.py::test_dispatch_least_sessions_strategy PASSED [ 15%]
src/tests/Web/test_cluster_orchestration.py::test_dispatch_least_latency_strategy PASSED [ 21%]
src/tests/Web/test_cluster_orchestration.py::test_dispatch_round_robin_strategy PASSED [ 26%]
src/tests/Web/test_cluster_orchestration.py::test_node_draining_workflow PASSED [ 31%]
src/tests/Web/test_cluster_orchestration.py::test_cluster_api_endpoints_end_to_end PASSED [ 36%]
src/tests/Web/test_cluster_orchestration.py::test_cluster_master_sync_endpoint PASSED [ 42%]
src/tests/Web/test_cluster_orchestration.py::test_proxy_session_allocation_tracking PASSED [ 47%]
src/tests/Web/test_web_gateway.py::test_web_gateway_settings_configuration PASSED [ 52%]
src/tests/Web/test_web_gateway.py::test_session_router_mappings_and_path_extraction PASSED [ 57%]
src/tests/Web/test_web_gateway.py::test_static_files_and_shell_served PASSED [ 63%]
src/tests/Web/test_web_gateway.py::test_web_gateway_backends_management_api PASSED [ 68%]
src/tests/Web/test_web_gateway.py::test_veragrid_web_circuit_endpoints_and_gis_map PASSED [ 73%]
src/tests/Web/test_web_gateway.py::test_veragrid_web_power_flow_simulation_execution PASSED [ 78%]
src/tests/Web/test_web_gateway.py::test_web_gateway_backend_unreachable_502_error PASSED [ 84%]
src/tests/Web/test_web_gateway.py::test_server_client_database_and_jobs_connector PASSED [ 89%]
src/tests/Web/test_web_gateway.py::test_websocket_forwarding_pipes PASSED [ 94%]
src/tests/Web/test_web_gateway.py::test_veragrid_web_gis_map_simulation_results_enrichment PASSED [100%]

======================== 19 passed, 2 warnings in 4.92s ========================
```

### 2. Pristine VeraGridServer Test Suite (10/10 Passed)
```bash
uv run pytest src/tests/Server/ -v
```
Output:
```
src/tests/Server/test_file_management_end_to_end.py::test_single_model_crud_via_file_management_api PASSED [ 10%]
src/tests/Server/test_file_management_end_to_end.py::test_multiple_models_crud_via_file_management_api PASSED [ 20%]
src/tests/Server/test_file_management_end_to_end.py::test_invalid_model_payload_error_handling PASSED [ 30%]
src/tests/Server/test_file_management_end_to_end.py::test_nonexistent_model_error_handling PASSED [ 40%]
src/tests/Server/test_file_operation_locks.py::test_file_operation_locks PASSED [ 50%]
src/tests/Server/test_server_gui_power_flow.py::test_server_gui_power_flow PASSED [ 60%]
src/tests/Server/test_server_static_assets.py::test_server_static_assets PASSED [ 70%]
src/tests/Server/test_server_static_assets.py::test_circuit_schematic_endpoint PASSED [ 80%]
src/tests/Server/test_server_static_assets.py::test_circuit_map_endpoint PASSED [ 90%]
src/tests/Server/test_server_static_assets.py::test_circuit_devices_endpoint PASSED [100%]

================== 10 passed, 4 warnings in 111.29s (0:01:51) ==================
```
