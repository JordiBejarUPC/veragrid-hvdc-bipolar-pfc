# FMU Rewrite Plan

## Initial findings

- `src/VeraGridEngine/IO/fmu` contains 66 Python files and approximately 38,800 lines.
- There are two largely duplicated exporters: `exporter/` and `exporter_me/`.
- The Model Exchange exporter imports Co-Simulation code through wildcard re-exports, which indicates that the split is artificial.
- `src/VeraGridEngine/IO/fmu/compiler.py` owns a second compiler system instead of using `VeraGridEngine/Utils/Compiler/interface.py`.
- The importer is coupled to RMS, EMT, GUI template editing, and device persistence; it cannot be deleted wholesale without preserving those contracts.
- The repository currently contains extensive unrelated untracked files. They must remain untouched.

## Rewrite goals

Replace the current FMU implementation with one coherent, minimal implementation while preserving behavior that is demonstrably required by engine integrations, public APIs, examples, and tests.

The rewrite will not add dependencies, retain speculative features, or keep parallel legacy implementations after migration.

This is a rewrite, not a cleanup pass over the existing implementation. Existing code is not presumed correct merely because it exists. The replacement must be designed from the verified FMI and VeraGrid contracts, then the old implementation must be removed.

## Rewrite quality rules

The replacement must comply with the eRoots engineering rules from the start:

- Remove optional-import probing and import-time feature detection unless a specific, documented deployment contract requires it.
- Remove wildcard imports, compatibility re-export layers, dynamic imports, and string-based dispatch.
- Remove speculative fallback paths and duplicated implementations.
- Use explicit imports and typed APIs.
- Use enums for FMI versions, interface modes, platforms, and other finite choices.
- Avoid global state and environment-variable configuration.
- Keep functions typed, documented, and explicit about all states.
- Prefer light classes with `__slots__` and fixed ownership over dictionary-heavy data passing.
- Do not introduce dataclasses, Pydantic models, factories, or abstractions without multiple verified users.
- Do not preserve an old API solely because it is easy to alias; preserve it only when a real caller or documented contract requires it.
- Delete dead code and dead documentation as soon as its replacement is validated.

Any exception to these rules must be justified by a concrete FMI, platform, or VeraGrid integration requirement and covered by a validation gate.

## 1. Freeze the real contract

Inventory and classify:

- Public FMU imports used by RMS and EMT simulations.
- GUI-facing importer and template APIs.
- Exporter APIs, CLIs, examples, and tests.
- Supported FMI versions and modes:
  - FMI 1, FMI 2, and FMI 3.
  - Co-Simulation.
  - Model Exchange.
- Supported host platforms and compiler outputs.

Add contract tests only where existing behavior is genuinely required. Anything unused, undocumented, or speculative is excluded.

## 2. Define the replacement architecture

The final package has a small number of clear responsibilities:

```text
IO/fmu/
├── archive.py             # FMU zip safety, staging, and packaging
├── compiler.py            # Thin adapter over Utils.Compiler.interface.Compiler
├── interface.py           # Canonical FMI-facing model and public API
├── config.py              # Shared typed export configuration
├── metadata.py            # Canonical metadata and XML operations
├── versions.py            # FMI version enum and version dispatch
├── fmi3/                  # FMI 3 XML/API adapter
├── runtime/               # Execution of already-built FMUs
│   ├── session.py         # FMPy-backed FMI session ownership
│   ├── co_simulation.py  # doStep coordination
│   └── model_exchange.py # VeraGrid-owned integration coordination
├── devices/               # VeraGrid RMS/EMT integration and persistence
└── tests/                 # Small package-level contract checks only
```

The former `exporter/`, `exporter_me/`, and `importer/` directories have been removed. Their implementation responsibilities now live in `interface_core/`, `interface_model_exchange/`, `runtime/`, and `devices/`; callers use the public `interface.py` entry point.

The exact module names may change after the dependency audit, but the ownership boundaries should remain this simple.

Design rules:

- Use one public interface for Co-Simulation and Model Exchange. The generated C and XML backends remain separate internally where the FMI lifecycle contracts differ, but mode selection is owned by the one typed interface.
- Select interface and version behavior through enums and typed configuration.
- Do not use wildcard compatibility modules.
- Do not duplicate IR, XML writers, expression renderers, packagers, or compiler logic.
- Do not generate Python source or dynamically import source code in the importer.
- Do not add dependencies.
- Reuse `VeraGridEngine/Utils/Compiler/interface.py` instead of maintaining a second compiler abstraction.
- Treat FMPy as an explicit required dependency, not an optional capability.
- Import FMPy directly wherever the FMU implementation needs it; do not use `try/except ImportError`, `find_spec()`, or silent feature degradation.

## 3. Make FMPy explicit

FMPy is the supported FMI Python binding and validation toolkit for this package. It may be used for:

- FMI 1/2/3 model-description parsing where the shared implementation is appropriate.
- Native FMI session bindings.
- FMU extraction and simulation validation.
- Export and interoperability tests.

FMPy must be declared in the project dependency definition and imported directly. The rewrite must not contain optional FMPy imports, import probing, fallback behavior, or multiple competing FMI binding implementations.

The dependency boundary must remain visible: FMPy is an explicit implementation dependency, while the FMI version adapters and VeraGrid simulation coordination remain owned by VeraGrid.

## 4. Rewrite the compiler boundary first

Use only the `Compiler` class from `VeraGridEngine/Utils/Compiler/interface.py` as the FMU compiler entry point. The FMU package may translate its target platform, source files, output directory, and shared-library requirements into the `Compiler` API, but it must not own another compiler abstraction.

Responsibilities:

- Compile explicit C source paths into a shared library.
- Select platform-specific flags.
- Produce the expected FMI binary layout.
- Validate the generated binary format and required FMI symbols.
- Return structured failure information through the existing `Logger` conventions.

The shared `Compiler` implementation may be extended where the FMU contract genuinely requires it, but compiler selection and execution must remain owned there. FMU code must not call compiler handlers directly or inspect/install alternative compiler providers itself.

Remove every FMU compiler path that bypasses `Compiler`, including:

- `IO/fmu/compiler.py`.
- Direct `pygslv` integration.
- Direct LLVM/Clang toolset resolution.
- Direct native compiler selection and saved-toolchain profiles.
- Exporter build helpers that invoke subprocesses independently.
- Model Exchange exporter build helpers that invoke subprocesses independently.
- Compiler fallback and availability logic duplicated inside FMU modules.

This phase must be independently testable with a tiny C shared-library build.

## 5. Replace the FMI interface layer

Implement one model-to-FMU pipeline behind the FMI interface layer:

```text
Block
  → snapshot/normalization
  → flattening
  → typed export model
  → FMI XML + generated C
  → compiler adapter
  → archive/package validation
```

Preserve only model transformations that existing tests demonstrate are needed.

The interface layer should support:

- Co-Simulation and Model Exchange through one IR.
- FMI 1, FMI 2, and FMI 3 metadata where required.
- Event indicators and continuous states.
- Deterministic model identifiers and archive contents.
- Optional binary compilation.
- FMPy validation where already part of the test contract.

Delete the parallel `exporter_me` implementation once its behavior is covered by the unified exporter.

## 6. Replace the importer and runtime

Keep externally required behavior, but collapse the current module graph into clear layers:

```text
FMU archive
  → safe staging
  → modelDescription parsing
  → native binary validation
  → FMI session
  → Co-Simulation/Model Exchange coordinator
  → RMS/EMT adapter
```

Preserve and verify:

- FMI metadata parsing.
- Native binary loading and symbol validation.
- FMI 3 numeric runtime protocol.
- Co-Simulation stepping.
- Model Exchange accepted/candidate transaction.
- Event localization and rollback/reconstruction semantics.
- RMS and EMT integration.
- Device persistence and template APIs.

Remove duplicated lifecycle ownership and keep one coordinator for Model Exchange transaction state.

## 7. Migrate consumers

Update:

- RMS simulation problems.
- EMT driver and problem code.
- Manufacturer-native importer.
- FMU template editor.
- Examples and CLI entry points.
- FMI tests.

Maintain compatibility shims only where they cost almost nothing and have real callers. Otherwise delete old import paths instead of preserving dead aliases.

## 8. Delete the old implementation

After migration and tests pass, remove:

- Duplicate exporter modules.
- Wildcard compatibility and re-export layers.
- The obsolete compiler implementation.
- Direct `pygslv`, LLVM, and native-toolchain integration from FMU modules.
- Optional FMPy imports and FMPy fallback paths.
- Dead configuration and profile paths.
- Unused validation and debug-resource machinery.
- Documentation describing removed architectures.

No parallel legacy implementation should remain in the final package.

## 9. Validation gates

Each phase must pass a focused gate:

1. Public import and contract tests.
2. Direct FMPy import and FMI binding smoke test.
3. `Compiler` smoke test and binary inspection.
4. Co-Simulation export with FMPy execution.
5. Model Exchange export with state and event behavior.
6. FMI metadata and version tests.
7. Runtime protocol and session tests.
8. RMS integration tests.
9. EMT integration tests.
10. The full FMI test directory.
11. Existing repository checks relevant to changed files.

Every commit must use the repository commit-message format:

```text
Concise subject

Why: ...

Scope: ...

Validation: ...

Tests: ...

Risks: ...
```

## Execution strategy

The rewrite should proceed incrementally to keep each boundary verifiable, but the final target is replacement: one coherent FMU implementation rather than a cleaner-looking version of the current duplication.

## Current implementation status

- Complete: FMU compiler provider selection now routes through `Utils.Compiler.interface.Compiler`.
- Complete: FMPy is imported explicitly in the FMU implementation.
- Complete: Shared `ExportConfig` represents both Co-Simulation and Model Exchange modes at `IO/fmu/config.py`.
- Complete: Public `interface.export_model_as_fmu()` dispatches the selected FMI mode.
- Complete: The public Python interface is the only FMU export entry point; CLI modules were deleted.
- Complete: FMU-side wildcard compatibility modules and direct LLVM/`pygslv` compiler paths removed.
- Complete: The old `exporter/`, `exporter_me/`, and `importer/` package paths were removed from the source tree.
- Complete: Runtime/device ownership is split into `runtime/` and `devices/`; FMI 3 model-description parsing is under `fmi3/` and shared FMI 1/2/3 metadata is at `metadata.py`.
- Complete: FMU compiler tests were rewritten around the shared `Compiler` contract instead of deleted provider internals.
- Verified: FMI Co-Simulation export, shared-library compilation, and FMPy archive validation pass in a direct smoke test.
- Verified: FMI Model Exchange export and shared-library compilation pass in a direct smoke test.
- Verified: The complete FMI test suite passes: 641 passed, 6 skipped.
- Complete: Migrated transformation code uses direct symbolic model imports and access; the compatibility façade and obsolete probing paths were deleted.
- Complete: FMU implementation classes use explicit light classes with `__slots__`; no dataclasses are present in the FMU tree.

## Further refactor: owner-facing package names — current status

The meaningless `runtime/` namespace has now been removed. Its responsibilities
are root-level modules named `bindings.py`, `model_description.py`,
`co_simulation.py`, `model_exchange.py`, `sessions.py`, `workers.py`,
`worker_host.py`, `protocol.py`, `inspection.py`, `staging.py`, `host.py`,
`profile.py`, `coordinator.py`, and `native_binary.py`. All source, examples,
GUI code, and FMI tests now import those explicit names.

The remaining table below is the original target for the next consolidation
step. It is not a claim that those future merges have already been completed.

The current rewrite is functionally coherent but still exposes implementation
names that are poor application architecture: `interface_core`,
`interface_model_exchange`, `export_ir`, `procedural_to_c`, `runtime_profile`,
and `runtime_worker_host`. The next refactor changes names and ownership without
changing FMI behavior.

The package should be readable from the application owner’s point of view:

```text
IO/fmu/
├── interface.py              # only public export entry point
├── settings.py               # export mode, step, tolerance, and output settings
├── versions.py               # FMI version selection and validation
├── platform.py               # host/platform and binary layout
├── compiler.py               # adapter to Utils.Compiler.interface.Compiler
├── archive.py                # FMU archive creation and safe staging
├── description.py            # shared modelDescription data and XML
├── fmi3_description.py       # FMI 3-only modelDescription details
├── export/
│   ├── __init__.py
│   ├── common.py              # Block snapshot, flattening, symbols, expressions
│   ├── co_simulation.py      # Co-Simulation model and generated C/XML
│   └── model_exchange.py     # Model Exchange model and generated C/XML
├── simulation/
│   ├── __init__.py
│   ├── metadata.py           # imported FMU metadata parsing
│   ├── archive.py            # inspection and extraction policy
│   ├── binary.py             # native library and FMI symbol checks
│   ├── session.py            # FMI session ownership
│   ├── co_simulation.py      # doStep execution
│   ├── model_exchange.py     # solver/event coordination
│   ├── worker.py             # FMI 3 worker process
│   ├── worker_host.py        # worker lifecycle and limits
│   └── worker_protocol.py    # worker request/response messages
└── devices/
    ├── __init__.py
    ├── api.py                # attach an FMU to a VeraGrid device
    ├── configuration.py     # persistence records
    ├── templates.py         # automatic RMS/EMT template construction
    └── emt.py               # EMT boundary adapter
```

Rename mapping:

| Current name | Owner-facing name | Decision |
|---|---|---|
| `config.py` + `export_platform.py` | `settings.py` + `platform.py` | Keep configuration and platform concepts explicit. |
| `interface_core/` | `export/` | Remove the meaningless “core” name. |
| `interface_model_exchange/` | `export/model_exchange.py` | Make Model Exchange a mode, not a second interface family. |
| `export_ir.py` | `common.py` or a private section of the mode module | “IR” is implementation jargon; do not expose it as package architecture. |
| `build.py`, `expr_to_c.py`, `procedural_to_c.py`, `diff_to_c.py` | `co_simulation.py` / `model_exchange.py` private generation sections | These are code-generation details, not application concepts. |
| `runtime/` | `simulation/` | The package executes FMUs as simulations. |
| `runtime/model_description.py` | `simulation/metadata.py` | Metadata is what the caller consumes. |
| `runtime/inspection.py` + `runtime/staging.py` | `simulation/archive.py` | One archive responsibility. |
| `runtime/runtime_profile.py` | `simulation/worker.py` private policy | The profile is not an application object. |
| `runtime/runtime_coordinator.py` | `simulation/model_exchange.py` | There is one Model Exchange coordinator; name it by behavior. |
| `runtime/runtime_worker_host.py` | `simulation/worker_host.py` | Remove redundant `runtime_` prefix. |
| `devices/device_api.py` + `user_api.py` | `devices/api.py` | There is one device-facing API. |
| `devices/device_config.py` | `devices/configuration.py` | Say persistence/configuration, not “device config”. |
| `devices/template_api.py` | `devices/templates.py` | The public concept is templates. |
| `devices/emt_boundary.py` | `devices/emt.py` | Short, domain-specific name. |
| `interface_core/real_pilots.py` and `host_validation.py` | `tests/fmu_support/` | These are validation fixtures, not production FMU architecture. |

Execution order:

1. Move pilots and host-validation helpers into test/example support and remove
   them from the installed FMU package.
2. Rename the public configuration/platform/metadata concepts.
3. Collapse both export directories into `export/`, keeping Co-Simulation and
   Model Exchange as explicit mode modules.
4. Rename `runtime/` to `simulation/` and remove duplicated prefixes.
5. Collapse device APIs into `devices/api.py`, `configuration.py`,
   `templates.py`, and `emt.py`.
6. Update imports, documentation, and tests; run the full FMI suite after each
   boundary migration.
7. Delete every old path and reject old names with import-audit tests.

The refactor is complete only when a new application developer can identify the
export path, simulation path, and VeraGrid device path without knowing terms
such as IR, procedural lowering, runtime profile, or worker host.
