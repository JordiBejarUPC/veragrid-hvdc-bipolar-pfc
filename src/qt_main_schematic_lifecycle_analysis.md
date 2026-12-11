# Main GUI and schematic lifecycle analysis

This is a static audit of the current code, informed by `qt_stability_report.md` and `qt_window_lifecycle_report.md`. Those reports contain historical findings, some already addressed; this document identifies current paths. Native crashes cannot be attributed to any item here without a targeted reproduction.

## Priority-fix follow-up

Circuit replacement through grid reduction now uses the same worker and dynamic-editor preflight as new-project creation. OSM imports use a diagrams-owned pool that participates in shutdown, and disposal invalidates their map target. Group menus check scene and project identity after nested event loops. Replaced owned property models and temporary schematic and main-tab menus are scheduled for deletion. The findings below describe the audited state before these changes; the remaining findings still require separate work.

A later follow-up separates diagram-only removal from database deletion, clears compiled arrays when the active circuit changes, and revalidates the diagram tree after confirmation. Main-window shutdown now checks the dynamic-editor session, and managed-window closing stops at the first rejection. Qt has no generic side-effect-free close preflight, so windows closed before a later rejection cannot yet be restored atomically.

Qt native-object checks and deferred deletion are now centralized in `VeraGrid/Gui/dialog_lifecycle.py`; graphics actions use its shared scene-lifetime check.

## Ownership map

- `VeraGridMainGUI` is the parent for the main tabs, several directly retained dialogs, the persistent dynamic workspace, and many modal dialogs. Its `WindowManager` separately retains keyed secondary windows and floating main tabs. `WindowManager.show()` parents most windows to the main GUI, sets delete-on-close, and prunes invalid entries. Floating tabs are reattached on close and then scheduled for deletion.
- `_open_plot_dialogs` separately retains plot windows, pruning them on destruction; schematic device plots are created with the main GUI as Qt parent. Plot cleanup includes explicit rejection of a newly created plot if population fails.
- The diagrams tab retains schematic and map widgets in `diagram_widgets_list`. A diagram owns its view, scene, settings dialogs, models, and graphics registry. `dispose_diagram_widget()` calls `prepare_to_delete()`, removes the diagram from the layout, detaches its parent and schedules deletion. Schematic `clear()` drops several Python registries before `QGraphicsScene.clear()` destroys scene items.
- Dynamic-editor workspaces maintain a separate session of pages and detached workspaces. Project replacement in `new_project_now()` checks worker shutdown and asks that session to close its pages before replacing the circuit. Embedded editors are torn down by their workspace; standalone editors now request native deletion on accepted close (uncommitted change under investigation).
- Map tile workers have their own shutdown path and retain sources that fail to stop. OSM power import uses a distinct global thread-pool runnable and signal object.
- Synchronous dialogs generally use `exec_dialog_safely()`, which schedules deletion after the nested event loop; many callers inspect accepted results immediately afterward. `delete_dialog_safely()` also closes window children before scheduling deletion.

## Findings

### High: grid reduction bypasses the guarded project-replacement lifecycle

`src/VeraGrid/Gui/DataBase/database_tab.py:1090,1150` calls `VeraGridMainGUI.set_circuit()` with a reduced circuit. `src/VeraGrid/Gui/Main/VeraGridMain.py:3647` removes diagrams and replaces `self.circuit` directly, without the file-operation checks, `stop_project_threads()`, or `dynamic_editor_workspace_session.close_all_for_project_replacement()` used in `new_project_now()` at line 2108. An open dynamic page can therefore retain a working document and device references from the previous circuit, and known workers are not stopped by this path. This is a concrete divergence in lifecycle handling; a crash or data loss has not been demonstrated. Exercise it with an unsaved dynamic page, a detached workspace, a running worker, and both grid-reduction entry points. A coordinator should have one preflight and commit path for every circuit replacement and preserve cancellation semantics.

### High: map OSM import runnable is not part of shutdown ownership

`src/VeraGrid/Gui/Diagrams/MapWidget/grid_map_widget.py:863-888` starts `PowerImportWorker` in `QThreadPool.globalInstance()`. `prepare_to_delete()` at line 1675 stops the tile source but does not stop or wait for this runnable, and `VeraGridMainGUI.get_process_threads()` / `stop_all_threads()` do not include it. Success checks stored circuit and diagram identity (`grid_map_widget.py:937`), but failure at line 918 reports directly to the GUI; neither check establishes worker completion before application exit. The worker produces an independent circuit and Qt normally disconnects destroyed receivers, so this is not proof of a dangling callback or crash. It is an unowned-running-work gap during map deletion, replacement, and process shutdown. Add cancellation/retention and a bounded join or a documented completion barrier; test with a deliberately delayed import in a subprocess.

### High: nested schematic group menus use graphics after the scene may be destroyed

`src/VeraGrid/Gui/Diagrams/SchematicWidget/diagram_group_graphics.py:146-188` entered `QMenu.exec()`, then called methods on the graphics item and editor; rename and colour actions entered another nested dialog and then updated the same item. There was no native validity, scene, circuit, or project-generation check after either nested loop. Closing or replacing the diagram from a queued callback during the menu/dialog could invalidate the item or change the target before control resumed. Contrast the post-menu native-validity and scene checks in `virtual_node_graphics.py`. The dangerous reentrancy was statically evident; a native crash was not reproduced. The follow-up now guards both loops and tests scene deletion in child processes.

### Medium: bulk diagram removal performs duplicate work and propagates to the circuit

`src/VeraGrid/Gui/Diagrams/base_diagram_widget.py:913-927` first removes the graphic from `graphics_manager`, then calls `remove_element()` (which itself calls `delete_element_utility_function()`), then explicitly calls `delete_element_utility_function()` again with its default `propagate=True`. The latter calls `DiagramsTabWidget.call_delete_db_element()` (`diagrams_tab.py:2450`), which visits other diagrams and calls `circuit.delete_element()`. Thus a method described as removing graphics invokes the database deletion path, and the outer `delete_from_all_diagrams()` loop can repeat propagation. Its current callers in database deletion and device fusion may already intend device removal; do not assume those flows silently delete otherwise-live devices without testing them. The duplicate traversal is nevertheless explicit and makes the diagram-only vs circuit-delete contract fragile. Test multiple schematics and a map with a counting circuit and verify exactly-once detach, propagation and database deletion.

### Medium: schematic property models accumulate for the lifetime of the diagram

`src/VeraGrid/Gui/Diagrams/base_diagram_widget.py:1064-1087` creates an `ObjectsModel` parented to `object_editor_table` on each selection and installs it using `setModel()`. Replacing a model does not delete the old model, so previous models remain Qt children of the table until that table is destroyed. They retain their object lists and associated data. A small offscreen Qt check confirmed that three replacements with table-parented models leave three models alive. Repeated selections can grow memory and retain old devices; it has not been shown to crash. Detach and explicitly schedule the previous owned model for deletion, taking care not to delete shared or externally owned models, and test repeated selections.

### Medium: parented per-invocation menus accumulate

`src/VeraGrid/Gui/Diagrams/base_diagram_widget.py:1048-1058` creates `QMenu(self)` for each canvas context menu and returns from `exec()` without deleting it. `src/VeraGrid/Gui/Main/window_manager.py:384-417` does the same with a menu parented to the tab bar. Their actions and signal connections remain children until the parent is deleted. A direct offscreen Qt check confirmed three parented menus remain after the Python local is replaced. In addition, the tab menu resumes after a nested event loop and acts on captured `widget` without checking that the tab and parent are still alive. Use parent-owned deferred menu cleanup and validate captured objects after `exec()`, following the virtual-node example.

### Medium: compiled-arrays window can display a previous circuit after replacement

The main GUI retains the parent-owned `compiled_arrays_window` (`VeraGridMain.py:1858-1870`); reopening it only synchronizes the slider. `CompiledArraysModule` retains its `grid` (`CompiledArraysWindow/compiled_arrays_model.py:136`), and the window keeps the compiled object for later viewing/export (`compiled_arrays_window_gui.py:64-80,124-142,186-196`). The `new_project_now()` and `set_circuit()` replacement paths do not close or invalidate it. If arrays were compiled before replacing a project, the open window can retain and export old data while the main GUI shows a new circuit. Reproduce via two different circuits and verify that replacement clears or rebinds the snapshot, table, and export action.

### Medium: shutdown coverage is split across registries

`VeraGridMainGUI.closeEvent()` (`VeraGridMain.py:4214`) stops known project threads, closes `WindowManager` windows, then stops tile sources/known threads. Main-owned dialogs and `_open_plot_dialogs` are not in `WindowManager.close_all()`; they rely on Qt parent destruction or their own close handling. `WindowManager.close_all()` closes windows one at a time even after one refuses, so a cancelled application close can leave earlier windows closed. Parent ownership is a legitimate Qt cleanup mechanism and this observation alone does not demonstrate a leak; the risk is inconsistent pre-close validation and untracked background work. Inventory each direct window and runnable in a shared coordinator, validate all vetoes before destructive teardown, and test cancellation without changing existing Qt ownership.

### Medium: diagram removal resumes after a modal confirmation without revalidating the project

`src/VeraGrid/Gui/Diagrams/diagrams_tab.py:1455-1530` captures selected diagrams, runs a confirmation dialog, then disposes matching widgets and removes diagram objects from `self.main_gui.circuit`. A queued project replacement or diagram mutation during the nested loop can make the captured selection belong to an old project. This is a conditional reentrancy risk, not a demonstrated normal interaction. Capture the original circuit and validate identity and membership after the dialog returns; cover replacement/cancellation in a subprocess.

## Consolidation approach

A complete rewrite would be large. Qt must remain the owner of its widget and graphics-item children; a coordinator should track semantic lifetimes and workers, not compete with Qt deletion. Start with one project-replacement preflight used by new/open/reduce/scenario paths and a common registry of project-bound windows and async jobs. Then integrate shutdown/veto checks and migrate window families one at a time, retaining adapters to the existing `WindowManager`, plot registry, dynamic session, and map worker APIs. Independently repair the confirmed accumulation and duplicated deletion paths with focused tests. Do not mix every graphics item into one global registry: scene ownership and project identity are different responsibilities.

## Evidence and limits

The menu/model retention observations were checked with an offscreen Qt script that created three parented objects of each type and observed all three still alive after replacement. Other findings are source inspection and describe plausible sequences, not crash reproductions. Existing `test_window_manager.py`, `test_plot_lifecycle_regressions.py`, `test_map_line_plot_lifecycle.py`, context-menu tests and `test_dynamic_editor_workspace.py` provide useful starting points. The previous dynamic-editor investigation reproduced native failures in long runs and found closed standalone editor windows accumulating; a targeted fix and test are present in the working tree, and the combined catalog/editor run passed 514 tests. This does not establish that it resolves every Qt crash.
