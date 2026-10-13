# VeraGridWeb

`VeraGridWeb` is the dedicated web CAD application, interactive power system simulation environment, and multi-backend server cluster gateway for VeraGrid.

It provides a high-performance, **zero-framework, plain JavaScript** web interface while maintaining complete architectural decoupling from the underlying computing infrastructure and database backend (`VeraGridServer`).

---

## Architecture Overview

```mermaid
flowchart TD
    subgraph Clients ["Web Browsers (Zero Framework Plain JS / HTML5)"]
        Browser["CAD Web Shell<br/>(SLD Canvas 2D, MapLibre GIS, Tables, WS Telemetry)"]
        ClusterUI["Cluster Management Panel<br/>(Real-Time Telemetry Modal & Strategy Switcher)"]
    end

    subgraph WebPackage ["src/VeraGridWeb (Gateway & Application Server - Port 3000)"]
        StaticServe["Static File Server (/app)"]
        WebSessions["Interactive WebSessionManager"]
        LocalAPIs["Circuits, Simulations & Telemetry Endpoints"]
        ClusterMgr["ClusterManager<br/>(Least-Sessions / Least-Latency / Round-Robin)"]
        Heartbeat["Background Heartbeat Probe<br/>(httpx.AsyncClient Lifespan Loop)"]
        ProxyRouter["Dynamic Session Proxy Router"]
        ServerConnector["VeraGridServerClient Connector (/api/db)"]
    end

    subgraph ServerCluster ["VeraGridServer Cluster (Pristine Computation Nodes)"]
        MasterNode["Master Node (Port 8000)<br/>Worker Registry (/registered_child_servers)<br/>PostgreSQL Grid Database (/api/db)"]
        Worker1["Worker Node 1 (Port 8001)<br/>GridCal Simulation Engine"]
        Worker2["Worker Node 2 (Port 8002)<br/>GridCal Simulation Engine"]
    end

    Browser -->|HTTP /app/| StaticServe
    Browser -->|Simulations & Circuits| ProxyRouter
    Browser -->|WebSocket Progress| LocalAPIs
    ClusterUI -->|Cluster Telemetry & Config| ClusterMgr
    Heartbeat -->|Async Health Probes| ServerCluster
    ClusterMgr -->|Auto-Discover Workers| MasterNode
    ProxyRouter -->|Dynamic Dispatch| ClusterMgr
    ClusterMgr -->|Route Session| MasterNode
    ClusterMgr -->|Route Session| Worker1
    ClusterMgr -->|Route Session| Worker2
    LocalAPIs --> WebSessions
    LocalAPIs --> ServerConnector
    ServerConnector -->|Fetch DB Models| MasterNode
```

---

## Architectural Separation: `VeraGridWeb` vs `VeraGridServer`

| Concern | `VeraGridWeb` | `VeraGridServer` |
| :--- | :--- | :--- |
| **Primary Role** | Interactive Web CAD, Visualization & Simulation UI | Database Persistence, Remote Batch Computing & Cluster Engine |
| **Frontend UI** | HTML5 Canvas 2D SLD, MapLibre GL GIS, Virtualized Tables | Administrative Console (`/admin`) |
| **Dependencies** | Plain JavaScript, FastAPI, Uvicorn, httpx, websockets | FastAPI, PostgreSQL driver, Cryptography (TLS), Uvicorn |
| **Session Model** | In-memory interactive circuit sessions with live coordinates | Disk/DB persistent grid models (`.veragrid` files) |
| **Telemetry** | Live WebSocket progress events (`/ws/telemetry/{session_id}`) | Batch execution logs and job status reporting |
| **Scalability** | Multi-backend cluster manager; dynamic load balancing | Master-Worker topology for distributed grid calculations |

---

## Multi-Backend Clustering & Dynamic Dispatch Engine

`VeraGridWeb` features an enterprise cluster orchestration engine in `src/VeraGridWeb/cluster/`:

1. **State Machine (`NodeState`)**:
   - `ONLINE`: Fully operational and accepting new simulation workloads.
   - `DEGRADED`: Node is responding with elevated latency (> 800 ms) or intermittent errors.
   - `OFFLINE`: Node is unreachable; automatically bypassed during dispatch.
   - `DRAINING`: Node finishes currently active sessions, but accepts zero new sessions (ideal for zero-downtime maintenance).

2. **Automated Circuit Breaking & Self-Healing**:
   - Detects worker failures using non-blocking asynchronous health probes (`httpx.AsyncClient`) running in FastAPI's `lifespan` loop.
   - Trips a node to `OFFLINE` after 3 consecutive ping failures.
   - Automatically recovers a node to `ONLINE` upon the next clean heartbeat ping.

3. **Pluggable Dispatch Strategies**:
   - `LEAST_SESSIONS` (*Default*): Routes new sessions to the worker node with the minimum number of active sessions. Ties are broken using the lowest ping latency.
   - `LEAST_LATENCY`: Dispatches sessions strictly to the fastest-responding worker node.
   - `ROUND_ROBIN`: Cycles sessions deterministically across healthy nodes.

4. **Master-Worker Auto-Discovery**:
   - Connects to the Master node's `/registered_child_servers` endpoint to automatically ingest and register worker nodes as they join the network.

---

## Frontend Architecture (Zero Frameworks, Pure Vanilla JS)

The web frontend located in `src/VeraGridWeb/static/` requires **zero node modules, zero build tools, and zero frontend frameworks**:

1. **CAD App Shell (`index.html`, `css/style.css`)**:
   - Technical dark engineering theme optimized for power system engineers and operators.
   - Top navigation bar with active circuit status pill, simulation controls, and cluster status pill (`🌐 1/1 Nodes`).

2. **Single-Line Diagram Engine (`js/sld_canvas.js`)**:
   - HTML5 Canvas 2D interactive renderer with sub-millisecond response.
   - Interactive bus dragging, pan and zoom, bus bar scaling.
   - Badges for Generators, Loads, Batteries, and Shunts with live hover tooltips.

3. **Geographic GIS Map (`js/gis_map.js`)**:
   - Interactive GIS map powered by MapLibre GL.
   - Uses free vector and raster basemaps (OpenFreeMap Dark, OpenFreeMap Light, OpenStreetMap) with zero API key requirements.
   - Dynamic GPU fragment shader recoloring of branches and buses based on power flow results:
     - $\le 30\%$: Light Load (`#06b6d4` Cyan)
     - $30\% - 80\%$: Normal (`#10b981` Green)
     - $80\% - 100\%$: Warning (`#f59e0b` Amber)
     - $> 100\%$: Overload (`#ef4444` Bold Red with $4.5\text{px}$ line expansion)
   - Interactive hover cards detailing voltage magnitude ($V_{\text{pu}}$ and $\text{kV}$), apparent branch flow ($S_m$ MVA), and percentage loading.

4. **Cluster Management Panel (`js/cluster_panel.js`)**:
   - Modal interface triggered from the top-bar cluster pill.
   - Real-time telemetry table: Node URL, State badge, Ping latency, Active sessions, Weight, Last ping timestamp.
   - Live controls: Drain/Undrain nodes, Remove nodes, Probe all immediately, Sync with Master server, Add worker URLs, and switch load balancing strategies.

5. **Virtualized Equipment Tables (`js/equipment_table.js`)**:
   - Pure DOM virtualized table for exploring Buses, Lines, Transformers, Generators, Loads, and Batteries.
   - Real-time text filtering and column sorting.

6. **Simulation & Telemetry Panel (`js/simulation_panel.js`)**:
   - Connects to native browser WebSockets (`/ws/telemetry/{session_id}`).
   - Displays real-time progress bars, solver convergence messages, and simulation elapsed time.

---

## REST & WebSocket API Surface

### 1. Cluster Administration (`/api/cluster`)
- `GET /api/cluster/nodes`: List all cluster worker nodes with live health telemetry.
- `POST /api/cluster/nodes`: Dynamically register a new worker node URL and weight.
- `DELETE /api/cluster/nodes`: Remove a node from the cluster pool.
- `POST /api/cluster/nodes/drain`: Mark a node as `DRAINING` for zero-downtime maintenance.
- `POST /api/cluster/nodes/undrain`: Restore a drained node to active service.
- `GET /api/cluster/strategy`: Get the current load balancing dispatch strategy.
- `PUT /api/cluster/strategy`: Update the dispatch strategy (`least_sessions`, `least_latency`, `round_robin`).
- `POST /api/cluster/probe`: Trigger an immediate asynchronous probe of all nodes.
- `POST /api/cluster/sync`: Query the master server and auto-discover worker nodes.

### 2. Circuit Management (`/api/circuits`)
- `POST /api/circuits/new`: Create a new empty circuit session.
- `POST /api/circuits/upload`: Upload `.veragrid`, `.gridcal`, `.raw`, or `.m` file.
- `POST /api/circuits/demo/{demo_name}`: Load pre-packaged benchmark (e.g. `ieee14`).
- `GET /api/circuits`: List active circuit sessions.
- `GET /api/circuits/{session_id}/diagrams/schematic`: Retrieve SLD coordinates (nodes, branches, injections).
- `GET /api/circuits/{session_id}/diagrams/map`: Retrieve GeoJSON `FeatureCollection` for GIS visualization.
- `GET /api/circuits/{session_id}/devices/{device_type}`: Retrieve tabular equipment properties.
- `DELETE /api/circuits/{session_id}`: Delete an active circuit session.

### 3. Calculations & Simulations (`/api/calculations`)
- `POST /api/calculations/{session_id}/run`: Start an asynchronous power flow or simulation run.
- `GET /api/calculations/{session_id}/status`: Poll execution status (`IDLE`, `RUNNING`, `COMPLETED`, `FAILED`).
- `GET /api/calculations/{session_id}/results`: Retrieve structured numerical solver results.
- `POST /api/calculations/{session_id}/cancel`: Request cancellation of an ongoing simulation.

### 4. Live Telemetry (`/ws/telemetry`)
- `WebSocket /ws/telemetry/{session_id}`: Stream real-time progress events from the simulation solver.

### 5. Remote Server Integration (`/api/server`)
- `GET /api/server/status`: Check health and connectivity of the connected `VeraGridServer`.
- `GET /api/server/files`: List stored grid models in the `VeraGridServer` PostgreSQL database.
- `POST /api/server/import/{file_idtag}`: Download and import a model from `VeraGridServer` directly into a `VeraGridWeb` session.

### 6. Authentication & Organizations (`/api/auth`)
- `GET /api/auth/config`: Retrieve public auth configuration (Google Client ID).
- `POST /api/auth/register`: Register new user account and create or join an organization.
- `POST /api/auth/login`: Authenticate with email/username and password.
- `POST /api/auth/google`: Sign in with Google ID token (auto-creates personal organization if first-time login).
- `GET /api/auth/me`: Retrieve current session status, user profile, and organization information.
- `POST /api/auth/logout`: Invalidate session and clear HTTP-only cookie.
- `GET /api/auth/organization/users`: List members belonging to the caller's organization.

---

## How to Operate VeraGridWeb (User Guide)

Operating the web application is intuitive and designed for engineers:

### Step 1: Open or Create a Grid Network
1. Click **📂 Open Grid** in the top navigation bar.
2. Select any power grid file from your local machine:
   - Supported formats: `.veragrid`, `.gridcal`, `.raw` (PSS/E), `.m` (MATPOWER), or `.zip`.
3. Alternatively, click **+ New** to start with a blank canvas.

### Step 2: Explore the Network Views
Use the left sidebar navigation icons to switch between views:
- **⚡ Schematic**: Interactive Single-Line Diagram. Drag nodes to customize layout, use scroll wheel to zoom, or click **⛶ Fit** to center the network.
- **🗺️ GIS Map**: Real-world geospatial map. Shows transmission corridors and substations referenced to GPS coordinates. Switch between **Free Dark**, **Free Light**, or **OpenStreetMap** basemaps from the dropdown without needing any API keys.
- **📋 Equipment**: High-speed table view. Inspect and search Buses, Lines, Transformers, Generators, Loads, and Batteries.
- **📊 Results**: Summary cards showing solver convergence, elapsed time, max/min voltages, and console telemetry.

### Step 3: Run a Power Flow Simulation
1. Select the simulation algorithm in the top bar dropdown:
   - `Power Flow` (AC power flow)
   - `Optimal Power Flow` (OPF)
   - `Short Circuit`
2. Click **▶ Run**.
3. Watch the progress bar update in real time at the bottom status bar via WebSocket streaming.
4. When finished, switch to the **🗺️ GIS Map** or **⚡ Schematic** to see branches and buses dynamically recolored according to their percentage loading (Cyan $\rightarrow$ Green $\rightarrow$ Amber $\rightarrow$ Red).
5. Hover over any branch or substation to see exact flow values in MVA, loading %, and voltage in kV.

### Step 4: Manage Backend Workers in the Cluster
1. Click the **🌐 X/Y Nodes** pill in the top bar to open the **Backend Server Cluster** dialog.
2. Review real-time node statistics (ping latency, active sessions, and health status).
3. If a worker node needs maintenance, click **Drain** next to it so it stops taking new sessions.
4. To add a new compute server, enter its URL (e.g., `http://192.168.1.50:8001`) into the form and click **+ Add Node**.
5. Switch the dispatch strategy dropdown between `Least Sessions`, `Least Latency`, or `Round Robin`.

### Step 5: User Sign In, Organizations & Cloud Sync
1. Click **👤 Sign In** in the top navigation bar.
2. Sign in with your work email/password or click **Sign in with Google**.
3. First-time Google users automatically receive a personal organization.
4. When authenticated, the top pill displays your name and organization (e.g., `👤 Alice (Acme Power)`).
5. Click your user pill to view profile details, organization membership, or sign out.

---

## Step-by-Step Guide: Deploying VeraGridWeb Online

Here is a dummy-proof guide to deploying `VeraGridWeb` online for public or corporate access.

### Deployment Method A: Ubuntu / Debian Virtual Server (Recommended)

Follow these steps on a cloud virtual machine (e.g. Hetzner, DigitalOcean, AWS EC2, Linode):

#### Step 1: Connect to your Server & Install Prerequisites
SSH into your cloud server:
```bash
ssh root@your-server-ip
```

Update system packages and install Git, Nginx, and `uv`:
```bash
apt update && apt upgrade -y
apt install -y git nginx curl

# Install uv (high-performance Python manager)
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.cargo/env
```

#### Step 2: Clone the Repository & Sync Virtual Environment
```bash
mkdir -p /opt/veragrid
cd /opt/veragrid
git clone https://github.com/eRootsAnalytics/VeraGrid.git .

# Sync python environment using uv
uv sync
```

#### Step 3: Configure Systemd Services for Automatic Startup

Create a systemd service for the backend compute engine (`VeraGridServer`):
```bash
cat << 'EOF' > /etc/systemd/system/veragrid-server.service
[Unit]
Description=VeraGridServer Computation Engine
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/veragrid
ExecStart=/root/.local/bin/uv run python -m VeraGridServer.run --host 127.0.0.1 --port 8000 --secure false
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

Create a systemd service for the web interface and gateway (`VeraGridWeb`):
```bash
cat << 'EOF' > /etc/systemd/system/veragrid-web.service
[Unit]
Description=VeraGridWeb Gateway and CAD Frontend
After=network.target veragrid-server.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/veragrid
ExecStart=/root/.local/bin/uv run python -m VeraGridWeb.run --host 127.0.0.1 --port 3000 --server-url http://127.0.0.1:8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

Enable and start both services:
```bash
systemctl daemon-reload
systemctl enable --now veragrid-server
systemctl enable --now veragrid-web

# Verify both are active:
systemctl status veragrid-server
systemctl status veragrid-web
```

#### Step 4: Configure Nginx as Reverse Proxy with WebSocket Support

Create an Nginx configuration file at `/etc/nginx/sites-available/veragrid`:
```nginx
server {
    listen 80;
    server_name your-domain.com; # Replace with your actual domain or server IP

    client_max_body_size 100M;

    # Forward all web and API traffic to VeraGridWeb on port 3000
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        # WebSocket headers (crucial for /ws/telemetry streaming)
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }
}
```

Enable the site and restart Nginx:
```bash
ln -s /etc/nginx/sites-available/veragrid /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx
```

#### Step 5: Secure with Free SSL Certificate (HTTPS)
Install Certbot and acquire an SSL certificate via Let's Encrypt:
```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d your-domain.com
```

Now open `https://your-domain.com/app` in your browser. Your production-grade VeraGrid CAD environment is live!

---

### Deployment Method B: Docker & Multi-Worker Cluster

For a distributed multi-worker deployment scaling across several CPU cores or containers, you can use `docker-compose.yml`:

```yaml
version: '3.8'

services:
  # VeraGridWeb Gateway & Frontend
  web:
    build:
      context: .
      dockerfile: Dockerfile.web
    ports:
      - "3000:3000"
    environment:
      - SERVER_URL=http://master:8000
      - BACKENDS=http://master:8000,http://worker1:8001,http://worker2:8002
      - DISPATCH_STRATEGY=least_sessions
    depends_on:
      - master
      - worker1
      - worker2

  # Master Compute Node
  master:
    build:
      context: .
      dockerfile: Dockerfile.server
    command: python -m VeraGridServer.run --host 0.0.0.0 --port 8000 --secure false

  # Worker Compute Node 1
  worker1:
    build:
      context: .
      dockerfile: Dockerfile.server
    command: python -m VeraGridServer.run --host 0.0.0.0 --port 8001 --secure false

  # Worker Compute Node 2
  worker2:
    build:
      context: .
      dockerfile: Dockerfile.server
    command: python -m VeraGridServer.run --host 0.0.0.0 --port 8002 --secure false
```

Start the cluster with a single command:
```bash
docker compose up -d
```

Scale worker nodes dynamically as compute demand increases:
```bash
docker compose up -d --scale worker1=4
```

---

## How to Test Locally on Your PC

Testing `VeraGridWeb` locally on your machine requires zero complex setup:

### 1. Instant Automated Verification (CLI)
Run the dedicated local verification script:
```bash
uv run python -m VeraGridWeb.verify_local
```
This automatically verifies:
- PBKDF2-HMAC-SHA256 password hashing & salt verification.
- RFC 7519 HS256 JWT signature encoding, decoding, and expiration.
- Built-in Administrator credentials login.
- User registration with auto-provisioned **Personal Organization**.
- Google Auth OpenID Connect auto-provisioning with **Personal Organization**.
- Active session introspection and profile extraction via `/api/auth/me`.

### 2. Full Test Suites
```bash
# 1. Run all VeraGridWeb tests (25 tests covering auth, multi-tenancy, clusters, GIS, & gateway)
uv run pytest src/tests/Web/ -v

# 2. Run pristine VeraGridServer tests (10 tests covering database, jobs, & locks)
uv run pytest src/tests/Server/ -v
```

### 3. Interactive Browser Testing
Launch the local web server:
```bash
uv run python -m VeraGridWeb.run --port 3000
```
Open **`http://localhost:3000/app`** in your browser:
- **Test Google Sign-In**: Click **👤 Sign In** at top right $\rightarrow$ Click **Sign in with Google**. Enter any email (e.g. `engineer@gridpower.com`). You will be logged in immediately with your auto-created **Personal Organization** (`engineer's Personal Organization`).
- **Test Standard Account Creation**: Click **Create Account** $\rightarrow$ enter your name, email, and password. Your personal organization is generated automatically.
- **Test Admin Login**: Sign in with email `admin` and password `admin` to access the default organization.
- **Test Cluster Modal**: Click the **🌐 Nodes** pill in the top navigation bar to inspect cluster health, toggle load balancing strategies, or add worker node URLs.
