"""Qualify FMU compilation through capabilities independently of provider identity."""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import CompilerName, FmuBinaryInterface
from VeraGridEngine.Utils.Compiler.interface import Compiler, CompilerInterface
from VeraGridEngine.Utils.Compiler.library_inspection import resolve_compiler_inspector
from VeraGridEngine.IO.fmu.compiler import (
    compile_fmu_shared_library, fmu_compiler_available, _native_library_suffix, _required_fmi_symbols,
)
from tests.FMI.fmi_test_support import build_test_fmi_compiler


class _UnbrandedCompilerHandler(CompilerInterface):
    """Delegate real operations without identifying a native provider."""

    __slots__ = ("_delegate", "_inspection_available")

    def __init__(self, delegate: CompilerInterface, inspection_available: bool = True) -> None:
        """Retain a real handler and an explicit capability failure mode.

        :param delegate: Installed handler performing actual native operations.
        :param inspection_available: Whether preflight permits static inspection.
        :return: None.
        """
        self._delegate: CompilerInterface = delegate
        self._inspection_available: bool = inspection_available
        super().__init__("unbranded", Logger(), delegate.executable_path)

    def _is_setup_valid(self) -> bool:
        """Preserve real setup evidence.

        :return: The delegate's setup status.
        """
        return self._delegate.setup_valid

    def compile(self, source_files: list[str], output_dir: str, lib_name: str = "", include_directories: list[str] | None = None) -> str:
        """Compile through the retained installed handler.

        :param source_files: Ordered native translation units.
        :param output_dir: Owned temporary build directory.
        :param lib_name: Requested native library filename.
        :param include_directories: Header search roots.
        :return: The real generated library path.
        """
        return self._delegate.compile(source_files, output_dir, lib_name, include_directories)

    def get_exported_symbols(self, library_path: str) -> tuple[str, ...]:
        """Inspect the actual library through the retained handler.

        :param library_path: Generated shared library.
        :return: Actual static named exports.
        """
        return self._delegate.get_exported_symbols(library_path)

    def supports_export_inspection(self) -> bool:
        """Expose behavior without native-provider metadata.

        :return: True when enabled and the delegate has an inspector.
        """
        return self._inspection_available and self._delegate.supports_export_inspection()


@pytest.mark.parametrize("case", ("complete", "missing", "hidden"))
def test_fmu_uses_compiler_capabilities(tmp_path: Path, case: str, compiler: Compiler | None = None) -> None:
    """Accept an unbranded real handler and reject absent or hidden FMI exports.

    :param tmp_path: Isolated native build directory.
    :param case: Complete, missing or defined-but-hidden FMI export inventory.
    :param compiler: Optional installed compiler supplied by the builtin test.
    :return: None; failures include any DLL reference that prevents immediate removal.
    """
    selected: Compiler | None = compiler if compiler is not None else build_test_fmi_compiler()
    if selected is None:
        pytest.skip("No installed compiler; native qualification UNKNOWN")
    else:
        pass
    delegate: CompilerInterface | None = selected.get_handler()
    if compiler is None and (delegate is None or not selected.supports_export_inspection()):
        pytest.skip("No installed static inspection tool; qualification UNKNOWN")
    else:
        pass
    assert delegate is not None
    assert fmu_compiler_available(selected)
    handler: _UnbrandedCompilerHandler = _UnbrandedCompilerHandler(delegate)
    assert handler.get_native_framework() is None
    unbranded: Compiler = Compiler(compiler_handler=handler)
    assert fmu_compiler_available(unbranded)
    symbols: tuple[str, ...] = _required_fmi_symbols(FmuBinaryInterface.FMI_TWO_CO_SIMULATION)
    lines: list[str] = list((
        "#if defined(_WIN32)", "#define EXPORT __declspec(dllexport)", "#define HIDDEN",
        "#else", '#define EXPORT __attribute__((visibility("default")))',
        '#define HIDDEN __attribute__((visibility("hidden")))', "#endif",
    ))
    symbol: str
    for symbol in symbols[:-1]:
        lines.append(f"EXPORT int {symbol}(void) {{ return 0; }}")
    if case == "missing":
        pass
    else:
        lines.append(("EXPORT" if case == "complete" else "HIDDEN") + f" int {symbols[-1]}(void) {{ return 0; }}")
    source: Path = tmp_path / "agnostic.c"
    source.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output: Path = tmp_path / ("agnostic" + _native_library_suffix())
    if case == "complete":
        assert compile_fmu_shared_library((source,), (tmp_path,), output, FmuBinaryInterface.FMI_TWO_CO_SIMULATION, compiler=unbranded) == output
    else:
        error: pytest.ExceptionInfo[RuntimeError]
        with pytest.raises(RuntimeError) as error:
            compile_fmu_shared_library((source,), (tmp_path,), output, FmuBinaryInterface.FMI_TWO_CO_SIMULATION, compiler=unbranded)
        assert str(error.value) == "The FMU binary is missing required symbols: " + symbols[-1]
    renamed: Path = output.with_name("released" + output.suffix)
    output.rename(renamed)
    renamed.unlink()
    assert not output.exists() and not renamed.exists()


@pytest.mark.parametrize("compiler_name", (CompilerName.GCC, CompilerName.CLANG, CompilerName.MSVC))
@pytest.mark.parametrize("case", ("complete", "missing", "hidden"))
def test_fmu_retains_builtin_compilers(tmp_path: Path, pytestconfig: pytest.Config, compiler_name: CompilerName, case: str) -> None:
    """Exercise each installed builtin without substituting another compiler.

    :param tmp_path: Isolated actual native compilation directory.
    :param pytestconfig: Optional paths to already installed compiler executables.
    :param compiler_name: Builtin compiler family under qualification.
    :param case: FMI export inventory to generate.
    :return: None; unavailable genuine compilers are explicit qualification skips.
    """
    configured: str | None = pytestconfig.getoption("fmi_test_" + compiler_name.name.lower())
    executable: str | None = configured if configured is not None else shutil.which("cl.exe" if compiler_name == CompilerName.MSVC else compiler_name.value)
    if executable is None:
        pytest.skip("Genuine " + compiler_name.name + " unavailable; execution qualification UNKNOWN")
    else:
        pass
    if compiler_name == CompilerName.GCC:
        version: subprocess.CompletedProcess[str] = subprocess.run([executable, "--version"], capture_output=True, text=True, check=False)
        if configured is None and "clang" in version.stdout.lower():
            pytest.skip("Discovered gcc is a Clang alias; genuine GNU GCC qualification UNKNOWN")
        else:
            assert version.returncode == 0 and "clang" not in version.stdout.lower(), "A Clang gcc alias is not GNU GCC evidence"
    else:
        pass
    paths: dict[CompilerName, str] = dict((name, str(tmp_path / ("absent-" + name.value))) for name in CompilerName)
    paths[compiler_name] = executable
    selected: Compiler = Compiler(compiler_name=compiler_name, compiler_paths=paths)
    assert selected.get_selected_compiler() == compiler_name, str(selected.logger)
    path_executable: str | None = shutil.which(Path(executable).name)
    if path_executable is not None:
        assert resolve_compiler_inspector(Path(executable).name, compiler_name) == resolve_compiler_inspector(path_executable, compiler_name)
    else:
        pass
    test_fmu_uses_compiler_capabilities(tmp_path, case, selected)


def test_fmu_rejects_missing_inspector_without_build(tmp_path: Path) -> None:
    """Fail capability preflight before creating native build artifacts.

    :param tmp_path: Isolated source directory whose output must remain absent.
    :return: None.
    """
    selected: Compiler | None = build_test_fmi_compiler()
    if selected is None:
        pytest.skip("No installed compiler; preflight qualification UNKNOWN")
    else:
        pass
    delegate: CompilerInterface | None = selected.get_handler()
    if delegate is None:
        pytest.skip("No installed compiler handler; preflight qualification UNKNOWN")
    else:
        pass
    compiler: Compiler = Compiler(compiler_handler=_UnbrandedCompilerHandler(delegate, False))
    assert not fmu_compiler_available(compiler)
    source: Path = tmp_path / "unused.c"
    source.write_text("int unused(void) { return 0; }\n", encoding="utf-8")
    output: Path = tmp_path / ("unused" + _native_library_suffix())
    with pytest.raises(RuntimeError, match="does not support static export inspection"):
        compile_fmu_shared_library((source,), (tmp_path,), output, FmuBinaryInterface.FMI_TWO_CO_SIMULATION, compiler=compiler)
    assert not output.exists() and not (tmp_path / "compiler_build").exists()
