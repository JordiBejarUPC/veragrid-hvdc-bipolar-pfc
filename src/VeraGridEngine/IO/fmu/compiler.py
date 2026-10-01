# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from enum import Enum
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import threading

from VeraGridEngine.enumerations import NativeCompilerFramework
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.selected_interface import resolve_native_compiler_toolset


class FmuBinaryInterface(Enum):
    """Identify the FMI binary interface whose entry points must be exported."""

    FMI_ONE_CO_SIMULATION = "fmi_one_co_simulation"
    FMI_ONE_MODEL_EXCHANGE = "fmi_one_model_exchange"
    FMI_TWO_CO_SIMULATION = "fmi_two_co_simulation"
    FMI_TWO_MODEL_EXCHANGE = "fmi_two_model_exchange"
    FMI_THREE_CO_SIMULATION = "fmi_three_co_simulation"
    FMI_THREE_MODEL_EXCHANGE = "fmi_three_model_exchange"


def fmu_compiler_available(selection: NativeCompilerSelection | None = None) -> bool:
    """Return whether the selected provider resolves on this host.

    :param selection: Explicit provider selection or the package-backed default.
    :return: True only when the complete selected toolset authenticates.
    """

    if selection is None:
        resolved_selection: NativeCompilerSelection = NativeCompilerSelection(
            NativeCompilerFramework.CLANG_TOOL_CHAIN
        )
    else:
        resolved_selection = selection
    try:
        resolve_native_compiler_toolset(resolved_selection)
    except (OSError, RuntimeError, ValueError):
        return False
    else:
        return True


def _compile_command(
    toolset: NativeCompilerToolset,
    source_files: tuple[Path, ...],
    include_directories: tuple[Path, ...],
    output_path: Path,
) -> tuple[str, ...]:
    """Build one explicit compile-and-link command from a provider contract.

    :param toolset: Authenticated provider-owned native tools and prefix.
    :param source_files: Ordered generated C translation units.
    :param include_directories: Ordered generated and runtime include roots.
    :param output_path: Expected host-native shared library.
    :return: Immutable compiler argument sequence.
    """

    command: list[str] = [str(toolset.compiler_path)]
    command.extend(toolset.compiler_prefix_arguments)
    if toolset.package_platform == "darwin":
        command.extend(("-dynamiclib", "-fPIC"))
    else:
        command.append("-shared")
        if toolset.package_platform == "linux":
            command.append("-fPIC")
        else:
            if toolset.package_platform == "win":
                pass
            else:
                raise RuntimeError("The compiler platform is not part of the reviewed matrix")
    command.extend(("-std=c99", "-O2"))
    include_directory: Path
    for include_directory in include_directories:
        command.extend(("-I", str(include_directory.resolve())))
    command.extend(("-o", str(output_path.resolve())))
    source_file: Path
    for source_file in source_files:
        command.append(str(source_file.resolve()))
    if toolset.package_platform == "win":
        pass
    else:
        command.append("-lm")
    return tuple(command)


def _binary_header_matches(header_text: str, package_platform: str, package_arch: str) -> bool:
    """Compare parsed binary header text with one reviewed host row.

    :param header_text: ``llvm-objdump -f`` or Darwin ``-p`` output.
    :param package_platform: Reviewed package platform name.
    :param package_arch: Reviewed package architecture name.
    :return: Whether format and machine match.
    """

    normalized_text: str = header_text.lower()
    if package_platform == "win":
        return "coff-x86-64" in normalized_text and "architecture: x86_64" in normalized_text
    else:
        if package_platform == "linux":
            return "elf64-x86-64" in normalized_text and "architecture: x86_64" in normalized_text
        else:
            if package_platform == "darwin":
                # The Darwin -p output includes the filename and load commands.
                # Only its one file-format field may establish the machine.
                format_text: str | None = None
                header_line: str
                for header_line in normalized_text.splitlines():
                    if "\tfile format " in header_line:
                        if format_text is None:
                            format_text = header_line.rsplit("\tfile format ", 1)[1].strip()
                        else:
                            return False
                    else:
                        pass
                if package_arch == "arm64":
                    return format_text in ("mach-o arm64", "mach-o aarch64")
                else:
                    if package_arch == "x86_64":
                        return format_text in ("mach-o 64-bit x86-64", "mach-o x86-64")
                    else:
                        return False
            else:
                return False


def _validate_binary_header(output_path: Path, objdump_path: Path, package_platform: str, package_arch: str) -> None:
    """Reject a shared library whose format or machine differs from its host row.

    :param output_path: Compiled shared library.
    :param objdump_path: Absolute build-scoped ``llvm-objdump`` executable.
    :param package_platform: Reviewed package platform name.
    :param package_arch: Reviewed package architecture name.
    :return: None.
    """

    # The packaged LLVM -f rejects valid Mach-O dylibs; -p prints their
    # format and load commands. Keep the established -f check elsewhere.
    if package_platform == "darwin":
        inspection_flag: str = "-p"
    else:
        inspection_flag = "-f"
    inspection: subprocess.CompletedProcess[str] = subprocess.run((str(objdump_path), inspection_flag, str(output_path)), check=False, capture_output=True, text=True)
    if inspection.returncode == 0:
        pass
    else:
        diagnostic: str = (inspection.stdout + "\n" + inspection.stderr)[-4000:]
        raise RuntimeError("Unable to inspect the FMU binary header:\n" + diagnostic)
    if _binary_header_matches(inspection.stdout, package_platform, package_arch):
        pass
    else:
        raise RuntimeError("The FMU shared library has an unexpected format or machine architecture")


def _required_fmi_symbols(
    interface: FmuBinaryInterface,
    model_identifier: str | None = None,
) -> tuple[str, ...]:
    """Return the complete required symbol inventory for one FMI interface.

    :param interface: FMI binary interface being packaged.
    :param model_identifier: Explicit FMI 1 symbol prefix, when required.
    :return: Immutable required symbol inventory.
    """

    fmi_one_co_simulation_suffixes: tuple[str, ...] = (
        "fmiGetTypesPlatform", "fmiGetVersion", "fmiSetDebugLogging",
        "fmiInstantiateSlave", "fmiInitializeSlave", "fmiTerminateSlave",
        "fmiResetSlave", "fmiFreeSlaveInstance", "fmiSetReal",
        "fmiSetInteger", "fmiSetBoolean", "fmiSetString", "fmiGetReal",
        "fmiGetInteger", "fmiGetBoolean", "fmiGetString",
        "fmiSetRealInputDerivatives", "fmiGetRealOutputDerivatives",
        "fmiCancelStep", "fmiDoStep", "fmiGetStatus", "fmiGetRealStatus",
        "fmiGetIntegerStatus", "fmiGetBooleanStatus", "fmiGetStringStatus",
    )
    fmi_one_model_exchange_suffixes: tuple[str, ...] = (
        "fmiGetModelTypesPlatform", "fmiGetVersion", "fmiSetDebugLogging",
        "fmiInstantiateModel", "fmiFreeModelInstance", "fmiSetTime",
        "fmiSetContinuousStates", "fmiCompletedIntegratorStep", "fmiSetReal",
        "fmiSetInteger", "fmiSetBoolean", "fmiSetString", "fmiGetReal",
        "fmiGetInteger", "fmiGetBoolean", "fmiGetString", "fmiInitialize",
        "fmiGetDerivatives", "fmiGetEventIndicators", "fmiEventUpdate",
        "fmiGetContinuousStates", "fmiGetNominalContinuousStates",
        "fmiGetStateValueReferences", "fmiTerminate",
    )
    if interface in (
        FmuBinaryInterface.FMI_ONE_CO_SIMULATION,
        FmuBinaryInterface.FMI_ONE_MODEL_EXCHANGE,
    ):
        if model_identifier is not None and len(model_identifier) > 0:
            pass
        else:
            raise ValueError(
                "FMI 1 symbol validation requires an explicit model identifier"
            )
        if interface == FmuBinaryInterface.FMI_ONE_CO_SIMULATION:
            fmi_one_suffixes: tuple[str, ...] = fmi_one_co_simulation_suffixes
        else:
            fmi_one_suffixes = fmi_one_model_exchange_suffixes
        prefixed_symbols: list[str] = [""] * len(fmi_one_suffixes)
        suffix_index: int
        for suffix_index in range(len(fmi_one_suffixes)):
            prefixed_symbols[suffix_index] = (
                model_identifier + "_" + fmi_one_suffixes[suffix_index]
            )
        required_symbols: tuple[str, ...] = tuple(prefixed_symbols)
    else:
        required_symbols = tuple()
    fmi_three_symbols: tuple[str, ...] = (
        "fmi3GetVersion",
        "fmi3SetDebugLogging",
        "fmi3InstantiateModelExchange",
        "fmi3InstantiateCoSimulation",
        "fmi3InstantiateScheduledExecution",
        "fmi3FreeInstance",
        "fmi3EnterInitializationMode",
        "fmi3ExitInitializationMode",
        "fmi3EnterEventMode",
        "fmi3Terminate",
        "fmi3Reset",
        "fmi3GetFloat32",
        "fmi3GetFloat64",
        "fmi3GetInt8",
        "fmi3GetUInt8",
        "fmi3GetInt16",
        "fmi3GetUInt16",
        "fmi3GetInt32",
        "fmi3GetUInt32",
        "fmi3GetInt64",
        "fmi3GetUInt64",
        "fmi3GetBoolean",
        "fmi3GetString",
        "fmi3GetBinary",
        "fmi3GetClock",
        "fmi3SetFloat32",
        "fmi3SetFloat64",
        "fmi3SetInt8",
        "fmi3SetUInt8",
        "fmi3SetInt16",
        "fmi3SetUInt16",
        "fmi3SetInt32",
        "fmi3SetUInt32",
        "fmi3SetInt64",
        "fmi3SetUInt64",
        "fmi3SetBoolean",
        "fmi3SetString",
        "fmi3SetBinary",
        "fmi3SetClock",
        "fmi3GetNumberOfVariableDependencies",
        "fmi3GetVariableDependencies",
        "fmi3GetFMUState",
        "fmi3SetFMUState",
        "fmi3FreeFMUState",
        "fmi3SerializedFMUStateSize",
        "fmi3SerializeFMUState",
        "fmi3DeserializeFMUState",
        "fmi3GetDirectionalDerivative",
        "fmi3GetAdjointDerivative",
        "fmi3EnterConfigurationMode",
        "fmi3ExitConfigurationMode",
        "fmi3GetIntervalDecimal",
        "fmi3GetIntervalFraction",
        "fmi3GetShiftDecimal",
        "fmi3GetShiftFraction",
        "fmi3SetIntervalDecimal",
        "fmi3SetIntervalFraction",
        "fmi3SetShiftDecimal",
        "fmi3SetShiftFraction",
        "fmi3EvaluateDiscreteStates",
        "fmi3UpdateDiscreteStates",
        "fmi3EnterContinuousTimeMode",
        "fmi3CompletedIntegratorStep",
        "fmi3SetTime",
        "fmi3SetContinuousStates",
        "fmi3GetContinuousStateDerivatives",
        "fmi3GetEventIndicators",
        "fmi3GetContinuousStates",
        "fmi3GetNominalsOfContinuousStates",
        "fmi3GetNumberOfEventIndicators",
        "fmi3GetNumberOfContinuousStates",
        "fmi3EnterStepMode",
        "fmi3GetOutputDerivatives",
        "fmi3DoStep",
        "fmi3ActivateModelPartition",
    )
    fmi_two_common_symbols: tuple[str, ...] = (
        "fmi2GetTypesPlatform", "fmi2GetVersion", "fmi2SetDebugLogging", "fmi2Instantiate", "fmi2FreeInstance",
        "fmi2SetupExperiment", "fmi2EnterInitializationMode", "fmi2ExitInitializationMode", "fmi2Terminate", "fmi2Reset",
        "fmi2GetReal", "fmi2GetInteger", "fmi2GetBoolean", "fmi2GetString", "fmi2SetReal", "fmi2SetInteger",
        "fmi2SetBoolean", "fmi2SetString", "fmi2GetFMUstate", "fmi2SetFMUstate", "fmi2FreeFMUstate",
        "fmi2SerializedFMUstateSize", "fmi2SerializeFMUstate", "fmi2DeSerializeFMUstate", "fmi2GetDirectionalDerivative",
    )
    if len(required_symbols) > 0:
        pass
    else:
        if interface == FmuBinaryInterface.FMI_TWO_CO_SIMULATION:
            interface_symbols: tuple[str, ...] = (
                "fmi2SetRealInputDerivatives", "fmi2GetRealOutputDerivatives", "fmi2DoStep", "fmi2CancelStep", "fmi2GetStatus",
                "fmi2GetRealStatus", "fmi2GetIntegerStatus", "fmi2GetBooleanStatus", "fmi2GetStringStatus",
            )
            required_symbols = fmi_two_common_symbols + interface_symbols
        else:
            if interface == FmuBinaryInterface.FMI_TWO_MODEL_EXCHANGE:
                interface_symbols = (
                    "fmi2EnterEventMode", "fmi2NewDiscreteStates", "fmi2EnterContinuousTimeMode", "fmi2CompletedIntegratorStep",
                    "fmi2SetTime", "fmi2SetContinuousStates", "fmi2GetDerivatives", "fmi2GetEventIndicators",
                    "fmi2GetContinuousStates", "fmi2GetNominalsOfContinuousStates",
                )
                required_symbols = fmi_two_common_symbols + interface_symbols
            else:
                if (
                    interface == FmuBinaryInterface.FMI_THREE_CO_SIMULATION
                    or interface == FmuBinaryInterface.FMI_THREE_MODEL_EXCHANGE
                ):
                    required_symbols = fmi_three_symbols
                else:
                    raise RuntimeError("The FMI binary interface is unsupported")
    if len(required_symbols) == len(set(required_symbols)):
        return required_symbols
    else:
        raise RuntimeError("The required FMI symbol inventory contains duplicates")

def _missing_exported_symbols(
    symbol_text: str,
    interface: FmuBinaryInterface,
    package_platform: str,
    model_identifier: str | None = None,
) -> tuple[str, ...]:
    """Compare an ``llvm-nm`` inventory with the required FMI interface.

    :param symbol_text: ``llvm-nm --format=posix`` output.
    :param interface: FMI binary interface being packaged.
    :param package_platform: Reviewed package platform name.
    :param model_identifier: Explicit FMI 1 symbol prefix, when required.
    :return: Required symbols absent from the binary.
    """

    exported_symbols: set[str] = set()
    output_line: str
    for output_line in symbol_text.splitlines():
        fields: list[str] = output_line.split()
        if len(fields) > 0:
            symbol_name: str = fields[0]
            if package_platform == "darwin" and symbol_name.startswith("_"):
                symbol_name = symbol_name[1:]
            else:
                pass
            exported_symbols.add(symbol_name)
        else:
            pass
    missing_symbols: list[str] = list()
    required_symbol: str
    for required_symbol in _required_fmi_symbols(interface, model_identifier):
        if required_symbol in exported_symbols:
            pass
        else:
            missing_symbols.append(required_symbol)
    return tuple(missing_symbols)


def _validate_exported_symbols(
    output_path: Path,
    nm_path: Path,
    interface: FmuBinaryInterface,
    package_platform: str,
    model_identifier: str | None = None,
) -> None:
    """Require the complete FMI symbol inventory for one interface.

    :param output_path: Compiled shared library.
    :param nm_path: Absolute build-scoped ``llvm-nm`` executable.
    :param interface: FMI binary interface being packaged.
    :param package_platform: Reviewed package platform name.
    :param model_identifier: Explicit FMI 1 symbol prefix, when required.
    :return: None.
    """

    inspection: subprocess.CompletedProcess[str] = subprocess.run((str(nm_path), "--defined-only", "--extern-only", "--format=posix", str(output_path)), check=False, capture_output=True, text=True)
    if inspection.returncode == 0:
        missing_symbols: tuple[str, ...] = _missing_exported_symbols(
            inspection.stdout,
            interface,
            package_platform,
            model_identifier,
        )
    else:
        diagnostic: str = (inspection.stdout + "\n" + inspection.stderr)[-4000:]
        raise RuntimeError("Unable to inspect the FMU exported symbols:\n" + diagnostic)
    if len(missing_symbols) == 0:
        pass
    else:
        raise RuntimeError("The FMU binary is missing required symbols: " + ", ".join(missing_symbols))


def _runtime_dependency_violations(dependency_text: str, package_platform: str) -> tuple[str, ...]:
    """Parse dependencies and reject malformed or nonportable inventories.

    :param dependency_text: ``llvm-objdump -p`` output.
    :param package_platform: Reviewed package platform name.
    :return: Structural, runtime-path, and dependency violations.
    """

    violations: list[str] = list()
    upper_text: str = dependency_text.upper()
    if "RPATH" in upper_text or "RUNPATH" in upper_text:
        violations.append("forbidden runtime search path")
    else:
        pass
    dependencies: list[str] = list()
    output_lines: list[str] = dependency_text.splitlines()
    if package_platform == "win":
        imports_seen: bool = False
        exports_seen: bool = False
        inside_imports: bool = False
        output_line: str
        for output_line in output_lines:
            stripped_line: str = output_line.strip()
            if stripped_line == "The Import Tables:":
                imports_seen = True
                inside_imports = True
            else:
                if stripped_line == "Export Table:":
                    exports_seen = True
                    inside_imports = False
                else:
                    pass
            if inside_imports and stripped_line.lower().startswith("dll name:"):
                dependencies.append(stripped_line.split(":", 1)[1].strip())
            else:
                pass
        structure_valid: bool = imports_seen and exports_seen
    else:
        if package_platform == "linux":
            structure_valid = "Dynamic Section:" in dependency_text
            output_line = ""
            for output_line in output_lines:
                stripped_line = output_line.strip()
                if stripped_line.startswith("NEEDED"):
                    fields: list[str] = stripped_line.split()
                    if len(fields) == 2:
                        dependencies.append(fields[1])
                    else:
                        structure_valid = False
                else:
                    pass
        else:
            if package_platform == "darwin":
                structure_valid = "Mach header" in dependency_text and "Load command" in dependency_text
                pending_name: bool = False
                for output_line in output_lines:
                    stripped_line = output_line.strip()
                    dependency_commands: tuple[str, ...] = (
                        "cmd LC_LOAD_DYLIB",
                        "cmd LC_LOAD_WEAK_DYLIB",
                        "cmd LC_REEXPORT_DYLIB",
                        "cmd LC_LAZY_LOAD_DYLIB",
                        "cmd LC_LOAD_UPWARD_DYLIB",
                    )
                    if stripped_line in dependency_commands:
                        if pending_name:
                            structure_valid = False
                        else:
                            pending_name = True
                    else:
                        unknown_dylib_command: bool = (
                            stripped_line.startswith("cmd LC_")
                            and stripped_line.endswith("DYLIB")
                            and stripped_line != "cmd LC_ID_DYLIB"
                        )
                        if unknown_dylib_command:
                            structure_valid = False
                        else:
                            pass
                        if pending_name and stripped_line.startswith("name "):
                            name_fields: list[str] = stripped_line.split()
                            if len(name_fields) >= 2:
                                dependencies.append(name_fields[1])
                                pending_name = False
                            else:
                                structure_valid = False
                        else:
                            pass
                if pending_name:
                    structure_valid = False
                else:
                    pass
            else:
                structure_valid = False
    if structure_valid:
        pass
    else:
        violations.append("unrecognized " + package_platform + " dependency table")

    dependency_name: str
    for dependency_name in dependencies:
        if package_platform == "win":
            normalized_name: str = dependency_name.lower()
            allowed: bool = (
                normalized_name == "kernel32.dll" or normalized_name == "msvcrt.dll" or normalized_name == "ucrtbase.dll"
                or normalized_name.startswith("api-ms-win-crt-") and normalized_name.endswith(".dll")
                or normalized_name.startswith("api-ms-win-core-") and normalized_name.endswith(".dll")
            )
        else:
            if package_platform == "linux":
                allowed = dependency_name in ("libc.so.6", "libm.so.6", "libgcc_s.so.1")
            else:
                if package_platform == "darwin":
                    allowed = dependency_name == "/usr/lib/libSystem.B.dylib"
                else:
                    allowed = False
        if allowed:
            pass
        else:
            violations.append("undeclared runtime dependency: " + dependency_name)
    return tuple(violations)


def _validate_runtime_dependencies(output_path: Path, objdump_path: Path, package_platform: str) -> None:
    """Reject build-only, malformed, or undeclared shared-library dependencies.

    :param output_path: Compiled shared library.
    :param objdump_path: Absolute build-scoped ``llvm-objdump`` executable.
    :param package_platform: Reviewed package platform name.
    :return: None.
    """

    inspection: subprocess.CompletedProcess[str] = subprocess.run((str(objdump_path), "-p", str(output_path)), check=False, capture_output=True, text=True)
    if inspection.returncode == 0:
        violations: tuple[str, ...] = _runtime_dependency_violations(inspection.stdout, package_platform)
    else:
        diagnostic: str = (inspection.stdout + "\n" + inspection.stderr)[-4000:]
        raise RuntimeError("Unable to inspect the FMU runtime dependencies:\n" + diagnostic)
    if len(violations) == 0:
        pass
    else:
        raise RuntimeError("The FMU binary failed dependency validation: " + "; ".join(violations))


class FmuCompilerSession:
    """Own one authenticated selected-provider toolset for an FMI batch."""

    __slots__ = (
        "_workspace_root", "_toolset", "_compiler_path", "_nm_path", "_objdump_path",
        "_package_platform", "_package_arch", "_library_suffix", "_creator_pid",
        "_creator_thread", "_compile_active", "_closed",
    )

    def __init__(self, selection: NativeCompilerSelection | None = None) -> None:
        """Create and authenticate one selected-provider compiler session.

        :param selection: Explicit provider selection or the package-backed default.
        :return: None.
        """

        if selection is None:
            resolved_selection: NativeCompilerSelection = NativeCompilerSelection(
                NativeCompilerFramework.CLANG_TOOL_CHAIN
            )
        else:
            resolved_selection = selection
        self._toolset: NativeCompilerToolset = resolve_native_compiler_toolset(resolved_selection)
        self._workspace_root: Path = Path(
            tempfile.mkdtemp(
                prefix="veragrid_fmu_compiler_session_",
                dir=Path(tempfile.gettempdir()),
            )
        )
        self._compiler_path: Path = self._toolset.compiler_path
        self._nm_path: Path = self._toolset.nm_path
        self._objdump_path: Path = self._toolset.objdump_path
        self._package_platform: str = self._toolset.package_platform
        self._package_arch: str = self._toolset.package_arch
        self._library_suffix: str = self._toolset.library_suffix
        self._creator_pid: int = os.getpid()
        self._creator_thread: threading.Thread = threading.current_thread()
        self._compile_active: bool = False
        self._closed: bool = False

    def __reduce_ex__(self, protocol: int) -> object:
        """Reject serialization because tool ownership is process-local.

        :param protocol: Pickle protocol requested by the caller.
        :return: This method never returns.
        """

        if protocol >= 0:
            raise TypeError("FMI compiler sessions cannot be serialized")
        else:
            raise TypeError("Invalid serialization protocol for FMI compiler session")

    def _assert_owner(self) -> None:
        """Require the creating process and exact creating thread object.

        :return: None.
        """

        if os.getpid() == self._creator_pid and threading.current_thread() is self._creator_thread:
            pass
        else:
            raise RuntimeError("FMI compiler session use is restricted to its creating process and thread")

    def _assert_tools_unchanged(self) -> None:
        """Reauthenticate all executable tools before each compilation.

        :return: None.
        """

        self._toolset.assert_unchanged()

    def close(self) -> None:
        """Remove only session-owned state and mark the session closed.

        :return: None.
        """

        self._assert_owner()
        if self._compile_active:
            raise RuntimeError("Cannot close an FMI compiler session during compilation")
        else:
            pass
        if self._closed:
            return
        else:
            if self._workspace_root.exists():
                shutil.rmtree(self._workspace_root)
            else:
                pass
        if self._workspace_root.exists():
            raise RuntimeError("FMI compiler session cleanup did not remove its workspace")
        else:
            self._closed = True

    def compile_shared_library(
        self,
        source_files: tuple[Path, ...],
        include_directories: tuple[Path, ...],
        output_path: Path,
        interface: FmuBinaryInterface,
        model_identifier: str | None = None,
    ) -> Path:
        """Compile and validate one library through this authenticated session.

        :param source_files: Ordered generated C translation units.
        :param include_directories: Ordered generated and runtime include roots.
        :param output_path: Expected host-native shared-library path.
        :param interface: FMI interface whose complete symbols must be present.
        :param model_identifier: Explicit FMI 1 symbol prefix, when required.
        :return: Validated shared-library path.
        """

        self._assert_owner()
        if self._closed:
            raise RuntimeError("Cannot use a closed FMI compiler session")
        else:
            pass
        if self._compile_active:
            raise RuntimeError("FMI compiler session compilation cannot be reentered")
        else:
            pass
        if len(source_files) > 0 and len(include_directories) > 0:
            pass
        else:
            raise ValueError("FMI compilation requires source files and include directories")
        source_file: Path
        for source_file in source_files:
            if source_file.is_file():
                pass
            else:
                raise FileNotFoundError("FMI compilation source is missing: " + str(source_file))
        include_directory: Path
        for include_directory in include_directories:
            if include_directory.is_dir():
                pass
            else:
                raise FileNotFoundError("FMI compilation include directory is missing: " + str(include_directory))
        self._assert_tools_unchanged()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.suffix.lower() == self._library_suffix:
            pass
        else:
            raise ValueError("The requested FMU binary suffix does not match the native host")
        self._compile_active = True
        try:
            command: tuple[str, ...] = _compile_command(
                self._toolset,
                source_files,
                include_directories,
                output_path,
            )
            compilation: subprocess.CompletedProcess[str] = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                cwd=output_path.parent,
            )
            if compilation.returncode == 0:
                pass
            else:
                diagnostic: str = (compilation.stdout + "\n" + compilation.stderr)[-4000:]
                raise RuntimeError("Clang failed to compile the FMI shared library:\n" + diagnostic)
            if output_path.is_file():
                pass
            else:
                raise FileNotFoundError("Clang completed without producing the FMI shared library")
            _validate_binary_header(output_path, self._objdump_path, self._package_platform, self._package_arch)
            _validate_exported_symbols(output_path, self._nm_path, interface, self._package_platform, model_identifier)
            _validate_runtime_dependencies(output_path, self._objdump_path, self._package_platform)
            return output_path
        finally:
            self._compile_active = False


def _close_owned_compiler_session(
    compiler_session: FmuCompilerSession,
    primary_error: BaseException | None,
) -> None:
    """Close an owned session without replacing an earlier work failure.

    :param compiler_session: Session owned by the current wrapper.
    :param primary_error: Earlier compilation failure, when present.
    :return: None.
    """

    try:
        compiler_session.close()
    except BaseException as cleanup_error:
        if primary_error is None:
            raise
        else:
            raise primary_error from cleanup_error
    if primary_error is None:
        pass
    else:
        raise primary_error


def compile_fmu_shared_library(
    source_files: tuple[Path, ...],
    include_directories: tuple[Path, ...],
    output_path: Path,
    interface: FmuBinaryInterface,
    model_identifier: str | None = None,
    compiler_session: FmuCompilerSession | None = None,
) -> Path:
    """Compile and validate one host-native FMI shared library.

    :param source_files: Ordered generated C translation units.
    :param include_directories: Ordered generated and runtime include roots.
    :param output_path: Expected host-native shared-library path.
    :param interface: FMI interface whose complete symbols must be present.
    :param model_identifier: Explicit FMI 1 symbol prefix, when required.
    :param compiler_session: Optional authenticated extraction reused by an explicit batch.
    :return: Validated shared-library path.
    """

    if compiler_session is None:
        owned_session: FmuCompilerSession = FmuCompilerSession()
        try:
            result_path: Path = owned_session.compile_shared_library(
                source_files, include_directories, output_path, interface, model_identifier,
            )
        except BaseException as primary_error:
            _close_owned_compiler_session(owned_session, primary_error)
            raise RuntimeError("Unreachable compiler-session failure path")
        else:
            _close_owned_compiler_session(owned_session, None)
            return result_path
    else:
        return compiler_session.compile_shared_library(
            source_files, include_directories, output_path, interface, model_identifier,
        )
