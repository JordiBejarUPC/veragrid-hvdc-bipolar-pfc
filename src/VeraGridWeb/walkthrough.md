# Editing workspace walkthrough

The current architecture and setup are described in [README.md](README.md).
Circuit sessions, calculations and telemetry now belong to VeraGridServer.
VeraGridWeb serves the browser interface and proxies requests to that server.

1. Start VeraGridServer and VeraGridWeb with matching server credentials.
2. Open a local grid, select a stored server model, or create a blank circuit.
3. Open Equipment and choose an engine collection. Add an object if needed.
4. Double-click a writable cell. Inspect its units and definition in the header.
5. Edit scalar properties or choose enum/reference values. Enter commits and
   Escape cancels. Rejected edits display an error and reload server values.
6. Drag schematic buses to save their diagram positions. Shift-drag map buses
   to save geographic coordinates. Double-click a bus in either view to edit it
   in the table.
7. Run a study against the edited server model. Electrical edits discard prior
   results, and edits during a running study are rejected.
8. Export and reopen the `.veragrid` file in desktop VeraGrid.

Changes currently remain in a live server session until exported; database save,
recovery, structured/profile editors and complete Qt CAD parity remain pending.
