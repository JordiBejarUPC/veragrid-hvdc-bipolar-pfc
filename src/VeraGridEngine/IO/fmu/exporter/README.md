# VeraGrid FMU Export

Non-invasive FMI 2.0 Co-Simulation export pipeline for VeraGrid symbolic `Block` models.

Current design goals:

- keep the existing Python runtime untouched
- snapshot and reconstruct `Block` models through `to_dict()` / `Block.parse()`
- flatten models on an isolated copy
- build one deterministic export IR shared by XML and C generation
- generate a standalone C runtime template for the resulting FMU

The maintained exporter lives in `VeraGridEngine.IO.fmu`.

## Native compiler setup

FMU export uses `pygslv` first when it is installed and healthy. Otherwise,
select an external LLVM installation. The Python packages `clang` and
`libclang` do not supply the required compiler executables. VeraGrid authenticates
the compiler and support roots from the selected external installation.

The selected `bin` directory must contain `clang`, `ld.lld` (or `ld64.lld` on
macOS), `llvm-nm`, and `llvm-objdump` from the same installation. Windows also
requires a MinGW/UCRT support root that can link for
`x86_64-w64-windows-gnu`. Linux uses the host LLVM toolchain; macOS requires
a native SDK. VeraGrid checks a real shared-library link before reporting FMU
compilation as available. No `PATH` or environment-variable search is used.

Select and remember LLVM through either Co-Simulation or Model Exchange CLI.
For example, on Windows:

```powershell
python -m VeraGridEngine.IO.fmu.exporter.cli --pilot rms --output pilot.fmu `
  --llvm-bin-dir 'C:\LLVM-MinGW\bin' --llvm-support-dir 'C:\LLVM-MinGW' `
  --remember-llvm
```

The Model Exchange CLI accepts the same `--llvm-bin-dir`,
`--llvm-support-dir`, `--llvm-sdk-dir`, and `--remember-llvm` options. The
manufacturer-native importer offers a folder picker and shares the saved
machine-local selection. The profile is stored under the user's `.VeraGrid`
folder, never in a model. If neither `pygslv` nor usable selected LLVM is
available, FMU compilation is unavailable; manufacturer-native x64 execution
also requires the selected LLVM to verify or rebuild its worker cache.

When LLVM is updated, its tool hashes change and the manufacturer worker gets
a new cache identity. Recheck the selected installation with an FMU export;
if the bin or support paths move, select them again in the GUI or rerun a CLI
with `--remember-llvm`.

The RMS pilot command above exports a `FrequencyLoadBuild` model as an FMI 2.0
Co-Simulation FMU. FMPy can validate the resulting archive and execute its
binary. Compiler availability is checked separately from model-specific
pilot validation.

Windows host note:

- the validation helpers extract FMUs into the FMU output folder instead of `%TEMP%`, which avoids Windows Application Control policies that block unsigned DLL loads from temporary directories
- hosts that insist on extracting FMUs internally (for example some Simulink setups) may still need a trusted extraction directory via `TEMP` / `TMP`, or a code-signing / allow-list rule for the generated FMU DLLs
