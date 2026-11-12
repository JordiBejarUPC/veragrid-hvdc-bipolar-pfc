# How to Make a Code Audit (VeraGrid)

A practical checklist distilled from auditing `src/VeraGridEngine`, focusing on real bugs, type coherence, eRoots engineering rules, and safe, complexity-reducing fixes.

---

## 1. Define Scope & Signal-to-Noise Bar

- **Report only real issues.** Do not pad the audit with theoretical or low-value lint noise (e.g., false-positive style nits). Every reported item should be verified against actual code and control flow.
- **Scale by real findings, not filler.** Work systematically across subsystems (`Devices/`, `DataStructures/`, `Compilers/`, `Simulations/`, `Topology/`, `IO/`, `Utils/`) until all genuine issues are surfaced.
- **Write the audit report next to the audited target** (e.g. `AUDIT_REPORT.md` inside the target folder) with clickable file/line references and concise, concrete descriptions.

---

## 2. What to Hunt First

1. **Author `TODO`s as High-Priority Issues**
   - Search for maintainer `TODO`s (e.g., `TODO`, `SANPEN`, `FIXME`) early. They often point directly to known broken assumptions, stale workarounds, dead parameters, or missing methods (such as `Line.get_tau` relying on `self.template` instead of `self.ys`/`self.ysh`).
2. **Linters & Static Type Checkers (PyCharm / Pyright / AST Scans)**
   - Use PyCharm inspections or `pyright` to catch:
     - **Contract / interface mismatches:** e.g. a device class (`UPFC`, etc.) missing methods or attributes expected by `Compilers/circuit_to_data.py` or result classes.
     - **Undefined or possibly unbound variables:**
       - Using a variable inside `except:` that was only assigned inside `try:` after the failing call (e.g. `zip_file_pointer.close()` inside `except zipfile.BadZipFile:` when `ZipFile(...)` raised before returning).
       - Variables assigned in only one arm of `if/else` or inside a loop that may not execute before downstream use.
     - **Type inference mismatches:** e.g. unannotated container attributes (`self._data` in `Vector.__init__`) causing the IDE/type checker to infer a narrow union from the first branch (`list[int | float | str | None | bool]`).
   - Always verify static warnings against runtime control flow to filter out false positives.
3. **Classic Hidden Python Bugs**
   - **Order-of-evaluation / mutation bugs:** overwriting a variable before using its original value (e.g. overwriting `den = [c / den[-1] ...]` before `num = [c / den[-1] ...]`, which divides `num` by `1.0`).
   - **Copy-paste / wrong-side bugs:** e.g. reading `bus_from.Vnom` on the `"to"` side.
   - **Accidental indentation / detached methods:** module-level helpers placed in the middle of a class, severing subsequent methods into nested functions.
   - **Dead / inconsistent API parameters across sibling classes:** e.g. stale `bus_dict` in `DcLine.copy()` not matching other branch `.copy()` signatures.
   - **Silent data loss in container helpers:** e.g. fast-pathing `isinstance(value, list)` with `list()` without checking `len(value) == 0`, wiping non-empty fill values.

---

## 3. Audit for eRoots Analytics Rules (`AGENTS.md` / `GEMINI.md`)

Check both correctness and house-style compliance:

- **`hasattr`, `getattr`, `setattr` outside `EditableDevice`:**
  - Flag every `hasattr` / `getattr` / `setattr` outside `Devices/Parents/editable_device.py` (and true dynamic-property dispatch).
  - Replace with `isinstance(...)`, `is not None`, or direct attribute access wherever types are known.
- **Forbidden constructs:**
  - Global/environment variables (`os.environ`).
  - Nested functions and `lambda`s (hoist pure helpers to module level when appropriate, especially in Numba-compiled code).
  - Bare `except:` clauses, mid-file or in-function imports, `**` argument unpacking, `continue` statements, and `if` without explicit `else`.
  - Enum `.value` comparisons instead of comparing enum members directly.
- **Typing & documentation:**
  - Type hints on all function arguments, return types, and variable declarations.
  - Clear ReStructuredText docstrings and comments explaining *why* each algorithmic step happens (units, cancellations, invariants).
  - Explicit `dict()`, `list()`, `set()` initialization.

---

## 4. Discipline When Fixing Issues

- **Reduce complexity — never increase it:**
  - Delete dead code and redundant abstractions rather than adding layers.
  - **Do not create trivial wrapper functions** (e.g. a one-line `_has_phase` helper) that add call overhead and obscure simple direct lookups in hot paths. Follow zero-overhead programming.
- **Do not blindly rewrite mathematical/physical formulas:**
  - Preserve exact mathematical equivalence unless fixing a proven bug.
  - When simplifying or rewriting domain formulas (e.g. `get_tau`, OPF derivatives, normalization), verify units/signs/cancellations and document the derivation in comments.
- **Review your own diff ruthlessly:**
  - Before moving on, inspect every modified file and newly introduced `def` for over-engineering, redundant wrappers, missed call sites (e.g. renaming a helper in a multi-branch function), or unintended behavior changes.
- **Verify with targeted `pytest` suites after every batch:**
  - Run the relevant subsystem tests (`tests/Devices`, `tests/PowerFlow`, `tests/ThreePhasePowerFlow`, `tests/RMS`, `tests/EMT`, `tests/Topology`, `tests/NonLinearOPF`, `tests/FileFormats/...`, etc.) and resolve any failures before proceeding.
