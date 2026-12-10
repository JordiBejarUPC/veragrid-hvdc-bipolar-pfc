# PowerFactory 2024 jobs on VM100

How to run PowerFactory from a VM100 compute job, and what PowerFactory 2024
needs to run the PowerFactory 2025 GB DGS files. Server access and the compute
API itself are in `VM100_API_UBUNTU.md` at the repository root. These points
were verified between 2 and 3 December 2026.

## The wrapper that works

- VM100 has **only PowerFactory 2024**. Its Python binding matches
  `C:\Program Files\Python312\python.exe`, with the binding under
  `C:\Program Files\DIgSILENT\PowerFactory 2024\Python\3.12`.
- Start Python from PowerShell with `Start-Process ... -RedirectStandardOutput
  output\python.log -RedirectStandardError output\python_stderr.log -NoNewWindow
  -PassThru`.
- **Do not pipe Python through `*>&1 | Tee-Object`.** Jobs that did so seemed to
  hang after PowerFactory started, until the gateway timeout.
- Do not use `$ErrorActionPreference = 'Stop'` around Python's stderr either: it
  aborts the wrapper on the first warning and cuts the traceback short.
- **On timeout the gateway returns no output files.** Add a watchdog: wait for
  Python with `WaitForExit` for less than the job timeout, kill it if needed, and
  exit 0 so `output/` is still returned.
- Print progress with `flush=True` (or run `python -u`) so a stopped job still
  shows its last step.
- A working copy is
  `trunk/power_factory_validation/elmtr4_20261202/job/scripts/run.ps1`.

## PowerFactory 2024 API notes

- PowerFactory projects persist in the job user's PowerFactory account between
  jobs. Import into a uniquely named project and delete it at the start of the
  next run, so no state carries over.
- Start it with `powerfactory.GetApplicationExt("PC")` after
  `os.add_dll_directory` on the PowerFactory folder. Start-up takes about 20 s.
- **Never list projects with `GetContents("*.IntPrj", 1)`.** The recursive search
  is very slow. List the user's top level instead.
- Import a DGS with a `ComImport` created in the user folder: `fFile` is the path
  and `targpath` the user. Return code -10 means "finished with errors", which
  can still produce a usable project. Read the output window to see what was
  dropped.
- `SetAttribute`'s return value is not a success flag. Read the value back.
- To export a DGS, the export definition needs monitors (`IntMon`) for every class
  wanted. The standard VeraGrid definition has none for ElmTr4/TypTr4.

## PowerFactory 2025 DGS files in PowerFactory 2024

The GB DGS files are exported from 2025, and 2024 imports them with gaps:

- `tqs = 0` on TypSym is rejected. It means "no q-axis transient winding", and
  the types import as round rotor (`iturbo = 1`). Set `iturbo = 0` (salient pole,
  which ignores `tqs`) and any positive `tqs` to pass the type check. **Do not
  just set a small `tqs` on a round rotor:** it adds a winding faster than the
  subtransient one, and from 30 ms on the RMS run stops converging, with power
  flipping sign every step.
- Q(P) curves are missing, so the two West Coast HVDC terminals need constant Q
  at the DGS `m:Q:bus1` value.
- The study case imports with `iopt_lim = 0`. The original used reactive limits, so set 1.
- The PV frame slot filters `ElmPvsys*`, but the plants are ElmGenstat. Widen the
  filter and reassign the generator.
- Controllers of out-of-service machines must be taken out of service as well.
- **Every ElmDsl imports with an empty `parameterNames`, so all DSL parameters
  evaluate as 0.** Signs of this: "Variable X exceeds lower limit 0" warnings and
  absurd initial states, for example gov_GOV with pt = 0 and xR ≈ 1e7. To fix
  it, set each model's `typ_id` to `None` and back, read the rebuilt
  `parameterNames`, and write the DGS values by name. PowerFactory rebuilds the
  order from the diagram (gov_GOV: `TR,F,R,…`, not the DGS's `WG,TG,…`), so
  never copy the values by position. Setting a `BlkDef`'s `sParams` does not
  stick.

With these fixes the GB load flow matches the DGS results to 3e-4 pu, and RMS
initialisation succeeds. `trunk/power_factory_validation/gb_governor_valve_limit/job`
holds the full job.
