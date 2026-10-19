# VeraGridWeb

VeraGridWeb serves the browser workspace and forwards model operations to
VeraGridServer. **The authoritative model is a `MultiCircuit` in the server
process.** The gateway and browser do not create their own electrical models.

## Run locally

Start both processes in separate terminals. First start the model server:

```bash
python -m VeraGridServer.run --host 127.0.0.1 --port 8000 \
    --secure false --pwd '<server-password>'
```

Then start the gateway with the same private server credential:

```bash
python -m VeraGridWeb.run --host 127.0.0.1 --port 3000 \
    --server-url http://127.0.0.1:8000 --server-api-key '<server-password>'
```

Open `http://127.0.0.1:3000/app/`. The credential stays in the gateway; it is
not sent to the browser. Server database configuration is required for **Server
models**, but file upload, new circuits and object editing work without PostgreSQL.
Add the existing database settings to the server command when using stored models.
Browser sign-in does not start the model server. A “Backend unavailable” error
means the gateway cannot reach that server; check that both processes are running.
Interactive circuits, calculations, database access and telemetry use the first
configured backend. They do not fail over to another server with an unrelated
in-memory model. Existing cluster administration remains available.

## Editing workspace

- **Server models** lists stored files and their models. Opening one reconstructs
  its `MultiCircuit` on VeraGridServer. **Open Grid** uploads a local file there.
- **Equipment** discovers all collections from engine templates, including empty
  ones. Columns, units, descriptions, enum options, reference choices and
  editability come from engine property declarations and dependency lists.
- Double-click a writable cell, or focus it and press Enter. Enter or leaving the
  editor commits; Escape cancels. Boolean fields always show checkboxes; click once or use Space to toggle them.
  Enum fields use selectors. Reference
  fields select actual server objects by ID. Numbers retain their full precision. Headers sort the entire matching collection locally.
- **Add object** creates an engine-default object in the selected collection.
  Connect initially unassigned references through the table.
- Tables expose the full collection with continuous, virtualized scrolling and no pagination.
  Insertion order is the default. Adding an object clears sorting/filtering and scrolls to its new last row.
  Search matches device name, code or ID.
- **Schematic** supports pan/zoom and bus dragging. Positions are stored in the
  engine's schematic diagram. Double-click a bus to open its equipment row.
- **Map** supports navigation and Shift-dragging buses to change their geographic
  coordinates. Double-click a bus to open its equipment row.
- Accepted electrical edits clear previous results and refresh the network views.
  Editing while a study is running is rejected. Stale model revisions are rejected
  rather than overwriting another accepted edit.
- **Export** downloads the edited circuit, including schematic positions, as a
  `.veragrid` file for reopening in desktop VeraGrid.

## Current limits

This is the first editing implementation, not complete Qt editor parity.
Structured subobjects are visible but read-only; profile cells currently expose
snapshot values. Profile/structured editors, device deletion, undo/redo, bulk
paste, full schematic equipment placement/routing and map corridor editing remain
to be implemented.

**Edits remain in the live server session until exported.** Opening a database
model does not write edits back to PostgreSQL. Server restart recovery, explicit
database save with conflict protection, and per-user model ownership are still
required. Use one server process for interactive sessions; independent server
worker processes do not share `MultiCircuit` instances.

## API

Circuit and calculation routes live in VeraGridServer and require its `API-Key`
header. The gateway supplies that header when forwarding browser requests.

| Route | Purpose |
| --- | --- |
| `POST /api/circuits/new` | Create a server-owned circuit |
| `POST /api/circuits/upload` | Open an uploaded grid |
| `POST /api/circuits/database/{file_idtag}?model_idtag=…` | Open a stored model |
| `GET /api/circuits/{session_id}/object-types` | Discover engine collections |
| `GET /api/circuits/{session_id}/objects/{DeviceType}?query=…` | Read metadata and rows |
| `PATCH /api/circuits/{session_id}/objects/{DeviceType}` | Commit typed cells |
| `POST /api/circuits/{session_id}/objects/{DeviceType}` | Create an engine-default object |
| `PATCH /api/circuits/{session_id}/diagrams/schematic/{idtag}` | Save bus position |
| `GET /api/circuits/{session_id}/export` | Download the edited model |

Device type identifiers are engine enum member names, such as `BusDevice`.
A cell batch contains `revision` and `edits`; each edit contains `idtag`,
`property`, and `value`. Enum values use member names, references use device
IDs or null. All cells are validated before setters run. Rejected engine setters
restore applied cell values. Positions contain `revision`, `x`, and `y`.

## Checks

```bash
node --test src/tests/Web/test_web_ui.mjs
python -m pytest src/tests/Web/ \
    src/tests/Server/test_server_static_assets.py \
    src/tests/Server/test_file_operation_locks.py -q
```

The editor suite checks all engine collections, typed values, invalid batches,
references, stale revisions, authentication, gateway forwarding, and export/reopen
of equipment and diagram edits. Live PostgreSQL and browser interaction require
separate verification.

The equipment grid uses locally vendored Tabulator 6.6.1 (MIT). See
[the vendor notice](static/vendor/tabulator/README.md). No CDN or npm runtime is required.

## Schematic editing

The schematic uses locally vendored JointJS **core 4.3.3** (MPL-2.0), with SVG
symbols, named terminal ports, orthogonal connections, branch vertex handles,
voltage colors, selection, zoom/pan, viewport culling and SVG viewport export.
[Vendor provenance and license](static/vendor/joint/README.md).
The [JointJS energy examples](https://www.jointjs.com/energy-network-diagrams)
informed the interaction design; no commercial JointJS+ plugins or demo assets
are included.

Choose a schematic in the toolbar. **+ Schematic** creates an empty view;
**From grid** creates a compact view of existing equipment. Each view is an engine
`SchematicDiagram` inside the server's `MultiCircuit`, referencing the same
physical devices. Use the palette to place buses, select two buses for a branch,
or select one bus to attach an injection. Select/move drags equipment; selecting
a branch exposes route vertices. Double-click equipment (or select it and press
Enter) opens its engine property table. Escape cancels the drawing tool.

Supported drawing tools are buses, AC/DC/HVDC lines, two-winding transformers,
switches, generators, loads, batteries and shunts. Symbols use conventional
single-line geometry; exact IEC 60617 symbol-record verification is still
outstanding. Three-winding and converter symbols, multi-selection and undo/redo
are not implemented in this editor yet. Orthogonal routing does not guarantee
obstacle avoidance or crossing-free layouts.

Additional server routes:

| Route | Purpose |
| --- | --- |
| `GET /api/circuits/{session_id}/schematics` | List schematic views |
| `POST /api/circuits/{session_id}/schematics` | Create a view with a name, revision and optional `include_existing` |
| `GET /api/circuits/{session_id}/diagrams/schematic?diagram_id=…` | Read one view |
| `POST /api/circuits/{session_id}/schematics/{diagram_id}/devices` | Create and connect an engine device atomically |

Position updates also accept `diagram_id` and optional `vertices` (`[[x,y],…]`).
They apply to buses, injections and branch routes, preserve other views, and
retain valid simulation results. Creating electrical equipment invalidates
simulation results. Both operations require the current model revision. Exporting
the `.veragrid` model preserves diagrams and their layout data.
