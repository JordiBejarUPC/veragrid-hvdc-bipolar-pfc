# Protection coordination: implementation handoff

This file is a development handoff for a future session. The user-facing theory, API, examples, screenshots and limitations are in [Protection Coordination](md_source/protection_coordination.md). Read that guide and inspect the current code before changing behavior; this handoff describes the state at the end of this work, not a specification of unverified capabilities.

## Context and current state

The request was to build a substantial, native VeraGrid protection proof of concept, with editable devices, simulation drivers, database and schematic integration, examples and human-readable documentation. OpenDSS-C at `/home/santi/Git/GitHub/OpenDSS-C` was supplied as a reference; OpenDSS import/integration was explicitly removed from scope. The implementation does not require OpenDSS at runtime.

At the time of writing, the protection work is included in commit `bd27c0987f` (`base protections WIP`). The worktree also contains unrelated changes and untracked files: check `git status` before making changes and preserve them. In particular, an unrelated tracked change in `src/VeraGridEngine/Compilers/Gslv/Simulations/power_flow_3ph.py` was present. Do not reset or stage unrelated work.

This is a **steady-state proof of concept**, not a validated replacement for a commercial protection package or a manufacturer relay. There is no evidence of comprehensive numerical equivalence with OpenDSS. One narrow comparison exists in `src/tests/ProtectionCoordination/test_protection_curve.py::test_opendss_current_curve_trip_time`: it compares a single inverse-time case to a local OpenDSS-C control-queue result with a 0.51 s tolerance because the export rounds the queue time. It skips if the hard-coded executable is unavailable. Do not infer broader agreement from it or assume it ran in the latest checks.

## Device and simulation design

- Persistent protection devices live in `src/VeraGridEngine/Devices/Protection/`: `OvercurrentRelayDevice`, `RecloserDevice`, `FuseDevice`, `ProtectionCoordinationPair`, and the embedded `TimeCurrentCurve` and `TimeVoltageCurve` values. The pointer devices monitor a branch and a chosen terminal; their controlled switch is a separate reference and can be on another branch. Device settings use properties for validation. Curve value objects are device-owned data; study-time helpers belong under Simulations, not Devices.
- Protection studies live in `src/VeraGridEngine/Simulations/ProtectionCoordination/`. Start with `protection_coordination_driver.py`, `protection_sequence_driver.py` and `protection_coordination.py`; the remaining modules implement the element models, curves, reclosing, switching and event logic.
- The model includes phase and ground overcurrent, instantaneous and inverse/definite-time characteristics, IEC/IEEE analytical curves, 46, 27, 59, 32R, 47, 67 and 21 elements, tabulated reset curves, fuses, reclosers and voltage-supervised reclosing. Read the guide and code for each feature's actual assumptions and available settings.
- Protection quantities are derived from solved power-flow/short-circuit results at the monitored terminal. They are not an implicit link to state-estimation measurement objects. The current is on the terminal's primary base; reduced branches can make individual currents indeterminate.
- **Coordination** evaluates each selected primary/backup pair against each declared, valid solved fault, using the original fault conditions. It compares primary clearing with backup operation; missing or invalid results are not a pass. **Operation sequence** evaluates one selected fault per run and recalculates after switch changes on a copied circuit; it can model fuse poles, reclosing and fault clearing. Rerun power flow and short circuit when the study inputs change.
- Sequence devices need suitable controlled switches; individual fuse-pole operation needs the phase-domain fault method and the switch restrictions documented in the guide. Switching sequences are successive steady states, not EMT simulations. Detailed CT saturation, communications, breaker failure and manufacturer-specific logic are not generally modeled.

## Interface and schematic

- The main study integration is in `src/VeraGrid/Gui/Main/SubClasses/simulations.py`. Protection coordination and operation sequence are available through the Simulations menu and the Short Circuit toolbar dropdown. Results are integrated with the session/results framework.
- The database exposes protection devices and coordination pairs. The schematic branch context menus provide add/edit/delete actions. `src/VeraGrid/Gui/Diagrams/SchematicWidget/Branches/line_graphics_template.py` owns `ProtectionMarkerItem` and the shared branch behavior; `switch_graphics.py` and the other branch graphics call the shared menu.
- Each protection device has a distinct selectable/draggable schematic tag. Double-click edits it; its context menu provides editing and deletion. The blue dotted connection identifies the monitored terminal and the orange dashed connection identifies the controlled switch when that switch is drawn. These are functional links, not conductor/CT wiring. Symbols use IEEE function labels, but **have not been verified for IEC 60617 compliance**; a fuse is currently a labeled device beside the branch, not an inline fuse symbol.
- Each displayed tag has a per-diagram `GraphicLocation`. Its `x` and `y` store an offset from the sampled monitored terminal; dragging updates it, and redraw/reopen restores it. Distinct diagrams can position the same device differently. Protection deletion removes its saved locations. When changing this, check multiple diagrams, branch movement, trip-link movement, save/reload and reference-blocked deletion.
- The relay/recloser curve editor is in `Gui/DeviceEditors/RelayDeviceEditor/`. A dropdown selects the curve; a movable splitter separates a live preview from the table. Current curves use log-log current/pickup versus time; voltage curves are stepped. The plot previews the **tabulated table**, including unapplied edits; it does not plot analytical timing modes. The fuse editor remains in `FuseDeviceEditor/`.
- `CurveNumberDelegate` in the relay editor is shared by the relay/recloser and fuse curve tables. It accepts finite numeric entry, including scientific notation, without intentionally rounding the text. Full curve validation and atomic application still happen on Apply.
- `src/VeraGrid/Gui/DeviceEditors/protection_chart_view.py` applies the live application palette to the editor, time-current, voltage, directional and distance charts. It updates backgrounds, axes, labels and grids without deliberately resetting series visibility or styles. The editor rebuilds axes on edits and reapplies the theme.

## User constraints for future work

- Follow repository `AGENTS.md` and preserve the user's manual edits. All new files must be added to Git, but do not stage unrelated existing changes. Do not add dependencies without user approval.
- New dialogs must be designed from `.ui` files, with their package and manual `update_gui_file.py` script; regenerate the `_gui.py` file rather than hand-editing it. The user explicitly forbids `QDialogButtonBox` in this work. Buttons should be icon-only, with their function in the tooltip; long explanatory labels should be tooltips. Preserve functional validation messages.
- New icons should follow the application's look, have SVG and PNG sources, and only PNG entries should be added to `icons.qrc`. Existing protection icons and resource entries are under `src/VeraGrid/Gui/Icons/`.
- Prefer meaningful full-feature tests over trivial or implementation-mirroring tests. The user asked not to spend excessive time on testing at the expense of progress. Do not claim standard compliance, numerical parity or tests that have not actually been established.

## Examples, documentation and checks

- Native examples: `examples/protection/relay_coordination.veragrid` and `examples/protection/fuse_recloser.veragrid`, with builder `examples/protection/build_examples.py`. The examples contain device/fault settings and schematics; run power flow and short circuit after opening them. There is also `examples/protection_coordination.py` for the Python API.
- Human documentation: `doc/md_source/protection_coordination.md`, linked from `doc/index.rst`, with images in `doc/md_source/figures/protection/`. Refresh the corresponding screenshots when the interface changes. The prior screenshots were captured from the actual application widgets; temporary capture scripts under `/tmp` are not repository artifacts and may no longer exist.
- Main coverage: `src/tests/ProtectionCoordination/test_protection_curve.py`, `src/tests/GUI/test_protection_relay_editor.py`, and protection cases in `src/tests/GUI/test_schematic_fluid_node_lines.py`. GUI tests use Qt and can run headlessly with `QT_QPA_PLATFORM=offscreen`.
- The most recent theme work ran six targeted GUI tests covering relay curve editing/presets, coordination and voltage/directional/distance plots, numeric entry, and palette changes: **6 passed, 4 deselected**. A subsequent focused palette/series-visibility check passed. Earlier focused schematic checks passed for individual devices, dragging, deletion and save/reopen across diagrams. The complete repository test suite was not run in these latest turns.
- For a focused check from the repository root:

  ```bash
  QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q src/tests/GUI/test_protection_relay_editor.py -k 'relay_editor_curves_roundtrip or curve_presets_drive_recloser_and_fuse_after_roundtrip or dialog_to_coordination_report or voltage_curve_dialog_with_fault_markers or protection_curve_numeric_editing or protection_charts_follow_palette_changes'
  ```

  Run relevant schematic and engine feature tests when changing those paths. The user explicitly values working end-to-end behavior across real cases.

## Reasonable next work, if requested

Compare more equivalent circuits and events with OpenDSS-C using explicit tolerances and separately compare fault currents, trip/melt times, event ordering and switching. Review protection symbol placement and IEC 60617 against licensed references before claiming compliance. Improve analytical-curve preview and device-specific UX if requested. None of these items should be represented as already complete or undertaken as an unsolicited change.
