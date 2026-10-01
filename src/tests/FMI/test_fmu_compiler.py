# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import ctypes
import importlib.util
import math
from pathlib import Path
import os
import pickle
import platform
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from VeraGridEngine.enumerations import NativeCompilerFramework
from VeraGridEngine.IO.fmu.compiler import (
    FmuBinaryInterface,
    FmuCompilerSession,
    _binary_header_matches,
    _validate_binary_header,
    _close_owned_compiler_session,
    _dependency_inventory_violations,
    _missing_exported_symbols,
    _required_fmi_symbols,
    _runtime_dependency_violations,
    _validate_pygslv_binary,
    compile_fmu_shared_library,
    fmu_compiler_available,
)
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.selected_interface import resolve_native_compiler_toolset



















def _write_complete_fmi_two_cs_stub(source_path: Path) -> None:
    """Write a minimal C translation unit exporting every FMI 2 CS symbol.

    :param source_path: Destination C source path.
    :return: None.
    """

    symbols: tuple[str, ...] = _required_fmi_symbols(FmuBinaryInterface.FMI_TWO_CO_SIMULATION)
    lines: list[str] = [
        "#if defined(_WIN32)",
        "#define VG_EXPORT __declspec(dllexport)",
        "#else",
        "#define VG_EXPORT __attribute__((visibility(\"default\")))",
        "#endif",
    ]
    symbol: str
    for symbol in symbols:
        lines.append("VG_EXPORT int " + symbol + "(void) { return 0; }")
    source_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _build_synthetic_session_for_cleanup_failure(tmp_path: Path) -> FmuCompilerSession:
    """Build a non-executing session state whose workspace removal fails.

    :param tmp_path: Isolated test directory.
    :return: Session object used only for lifecycle guard tests.
    """

    workspace_path: Path = tmp_path / "workspace-is-a-file"
    workspace_path.write_bytes(b"not a directory")
    compiler_session: FmuCompilerSession = FmuCompilerSession.__new__(FmuCompilerSession)
    compiler_session._workspace_root = workspace_path
    compiler_session._creator_pid = os.getpid()
    compiler_session._creator_thread = threading.current_thread()
    compiler_session._compile_active = False
    compiler_session._closed = False
    return compiler_session








@pytest.mark.parametrize(
    ("header_text", "package_platform", "package_arch", "expected"),
    (
        ("file format coff-x86-64\narchitecture: x86_64", "win", "mingw-x86_64", True),
        ("file format elf64-x86-64\narchitecture: x86_64", "linux", "x86_64", True),
        ("/tmp/probe.dylib:\tfile format mach-o arm64\nMach header\nMH_MAGIC_64 ARM64 DYLIB", "darwin", "arm64", True),
        ("/tmp/probe.dylib:\tfile format mach-o 64-bit x86-64\nMach header", "darwin", "x86_64", True),
        ("/tmp/arm64/probe.dylib:\tfile format mach-o 64-bit x86-64\nLoad command arm64", "darwin", "arm64", False),
        ("/tmp/x86-64/probe.dylib:\tfile format mach-o arm64\nLoad command x86-64", "darwin", "x86_64", False),
        ("/tmp/probe.dylib:\tfile format mach-o 64-bit x86-64\nLoad command arm64", "darwin", "arm64", False),
        ("/tmp/probe.dylib:\tfile format mach-o arm64\n/tmp/probe.dylib:\tfile format mach-o 64-bit x86-64", "darwin", "arm64", False),
        ("/tmp/probe.dylib:\tfile format mach-o arm64 extra", "darwin", "arm64", False),
        ("Mach header\nMH_MAGIC_64 ARM64 DYLIB", "darwin", "arm64", False),
        ("file format elf64-x86-64\narchitecture: x86_64", "win", "mingw-x86_64", False),
    ),
)
def test_binary_header_matching(
    header_text: str,
    package_platform: str,
    package_arch: str,
    expected: bool,
) -> None:
    """Accept only the binary format and machine of the selected host row.

    :param header_text: Representative llvm-objdump header output.
    :param package_platform: Reviewed package platform.
    :param package_arch: Reviewed package architecture.
    :param expected: Expected comparison result.
    :return: None.
    """

    assert _binary_header_matches(header_text, package_platform, package_arch) is expected


def test_macos_header_inspection_uses_private_headers(tmp_path: Path) -> None:
    """Reject a failed Darwin inspector before trusting any reported header.

    :param tmp_path: Isolated path for a deliberately invalid Mach-O file.
    :return: None.
    """

    # The interpreter is an executable which rejects the Darwin-only -p flag.
    # This exercises the nonzero inspector gate without a shell or mock tool.
    output_path: Path = tmp_path / "invalid.dylib"
    output_path.write_bytes(b"not a Mach-O binary")
    with pytest.raises(RuntimeError, match="Unable to inspect the FMU binary header"):
        _validate_binary_header(output_path, Path(sys.executable), "darwin", "arm64")


def test_fmi_symbol_inventories_are_complete_and_distinct() -> None:
    """Own complete, nonempty, interface-specific FMI symbol sets.

    :return: None.
    """

    fmi_one_cs_symbols: tuple[str, ...] = _required_fmi_symbols(
        FmuBinaryInterface.FMI_ONE_CO_SIMULATION,
        "CertifiedModel",
    )
    fmi_one_me_symbols: tuple[str, ...] = _required_fmi_symbols(
        FmuBinaryInterface.FMI_ONE_MODEL_EXCHANGE,
        "CertifiedModel",
    )
    assert len(fmi_one_cs_symbols) == 25
    assert len(fmi_one_me_symbols) == 24
    assert "CertifiedModel_fmiDoStep" in fmi_one_cs_symbols
    assert "CertifiedModel_fmiDoStep" not in fmi_one_me_symbols
    assert "CertifiedModel_fmiGetDerivatives" in fmi_one_me_symbols
    assert "CertifiedModel_fmiGetDerivatives" not in fmi_one_cs_symbols
    with pytest.raises(ValueError, match="explicit model identifier"):
        _required_fmi_symbols(FmuBinaryInterface.FMI_ONE_CO_SIMULATION)

    cs_symbols: tuple[str, ...] = _required_fmi_symbols(FmuBinaryInterface.FMI_TWO_CO_SIMULATION)
    me_symbols: tuple[str, ...] = _required_fmi_symbols(FmuBinaryInterface.FMI_TWO_MODEL_EXCHANGE)
    assert len(cs_symbols) == 34
    assert len(me_symbols) == 35
    assert "fmi2DoStep" in cs_symbols
    assert "fmi2DoStep" not in me_symbols
    assert "fmi2GetDerivatives" in me_symbols
    assert "fmi2GetDerivatives" not in cs_symbols

    darwin_inventory: str = "\n".join("_" + symbol + " T 0 0" for symbol in cs_symbols)
    assert _missing_exported_symbols(darwin_inventory, FmuBinaryInterface.FMI_TWO_CO_SIMULATION, "darwin") == tuple()

    fmi_one_inventory: str = "\n".join(
        "_" + symbol + " T 0 0" for symbol in fmi_one_cs_symbols
    )
    assert _missing_exported_symbols(
        fmi_one_inventory,
        FmuBinaryInterface.FMI_ONE_CO_SIMULATION,
        "darwin",
        "CertifiedModel",
    ) == tuple()


@pytest.mark.parametrize(
    ("dependency_text", "package_platform"),
    (
        ("The Import Tables:\n  DLL Name: KERNEL32.dll\nExport Table:\n", "win"),
        ("Dynamic Section:\n  NEEDED libc.so.6\n  NEEDED libm.so.6\n", "linux"),
        ("Mach header\nLoad command 0\n cmd LC_LOAD_DYLIB\n name /usr/lib/libSystem.B.dylib (offset 24)\n", "darwin"),
    ),
)
def test_runtime_dependency_parser_accepts_native_allowlists(dependency_text: str, package_platform: str) -> None:
    """Accept only recognized native structures with portable dependencies.

    :param dependency_text: Representative llvm-objdump dependency output.
    :param package_platform: Platform whose grammar and allowlist apply.
    :return: None.
    """

    assert _runtime_dependency_violations(dependency_text, package_platform) == tuple()


@pytest.mark.parametrize("package_platform", ("win", "linux", "darwin"))
def test_runtime_dependency_parser_fails_closed(package_platform: str) -> None:
    """Reject successful inspection output whose structure is unrecognized.

    :param package_platform: Platform grammar selected for the malformed text.
    :return: None.
    """

    violations: tuple[str, ...] = _runtime_dependency_violations("unrecognized output", package_platform)
    assert len(violations) == 1
    assert "unrecognized" in violations[0]


def test_runtime_dependency_parser_rejects_rpath_and_foreign_library() -> None:
    """Reject runtime search paths and libraries outside the Linux closure.

    :return: None.
    """

    dependency_text: str = "Dynamic Section:\n  RUNPATH /tmp/build\n  NEEDED libpython3.11.so\n"
    violations: tuple[str, ...] = _runtime_dependency_violations(dependency_text, "linux")
    assert "forbidden runtime search path" in violations
    assert "undeclared runtime dependency: libpython3.11.so" in violations
    assert _dependency_inventory_violations(("libpython3.11.so",), "linux") == (
        "undeclared runtime dependency: libpython3.11.so",
    )


def test_default_provider_uses_clang_only_when_pygslv_absent() -> None:
    """Use packaged Clang only for a genuinely missing top-level pygslv.

    :return: None.
    """

    if importlib.util.find_spec("pygslv") is None:
        if fmu_compiler_available(NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)):
            compiler_session: FmuCompilerSession = FmuCompilerSession()
            try:
                assert compiler_session._pygslv_module is None
                assert compiler_session._toolset is not None
                assert compiler_session._toolset.framework == NativeCompilerFramework.CLANG_TOOL_CHAIN
            finally:
                compiler_session.close()
        else:
            pytest.skip("clang_tool_chain is unavailable on this host")
    else:
        pytest.skip("pygslv is installed on this host")


def test_default_provider_reports_missing_both() -> None:
    """Report both provider names when neither optional package exists.

    :return: None.
    """

    if importlib.util.find_spec("pygslv") is None and importlib.util.find_spec("clang_tool_chain") is None:
        with pytest.warns(RuntimeWarning, match="pygslv is absent"):
            assert not fmu_compiler_available()
        with pytest.raises(RuntimeError, match="Neither pygslv nor clang_tool_chain"):
            FmuCompilerSession()
    else:
        pytest.skip("At least one FMU compiler provider is installed")


def test_default_provider_prefers_pygslv_and_preserves_failure(tmp_path: Path) -> None:
    """Keep a real pygslv compiler error instead of retrying Clang.

    :param tmp_path: Isolated invalid C source and output directory.
    :return: None.
    """

    if importlib.util.find_spec("pygslv") is None:
        pytest.skip("The corrected pygslv wheel is unavailable")
    else:
        compiler_session: FmuCompilerSession = FmuCompilerSession()
        source_path: Path = tmp_path / "invalid.c"
        source_path.write_text("this is not valid C\n", encoding="utf-8")
        try:
            assert compiler_session._pygslv_module is not None
            assert compiler_session._toolset is None
            with pytest.raises(RuntimeError, match="GSLV failed to compile"):
                compiler_session.compile_shared_library(
                    (source_path,), (tmp_path,), tmp_path / ("invalid" + compiler_session._library_suffix),
                    FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
                )
            assert not compiler_session._compile_active
        finally:
            compiler_session.close()


def test_pygslv_inspection_rejects_invalid_binary_facts(tmp_path: Path) -> None:
    """Fail before FMI policy when embedded LLVM rejects a nonbinary file.

    :param tmp_path: Isolated deliberately invalid shared-library path.
    :return: None.
    """

    if importlib.util.find_spec("pygslv") is None:
        pytest.skip("The corrected pygslv wheel is unavailable")
    else:
        compiler_session: FmuCompilerSession = FmuCompilerSession()
        invalid_path: Path = tmp_path / ("invalid" + compiler_session._library_suffix)
        invalid_path.write_bytes(b"not a shared library")
        try:
            pygslv_module = compiler_session._pygslv_module
            assert pygslv_module is not None
            inspection = pygslv_module.inspect_shared_library(str(invalid_path))
            assert not inspection.valid
            with pytest.raises(RuntimeError, match="Unable to inspect"):
                _validate_pygslv_binary(
                    inspection, pygslv_module, FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
                    compiler_session._package_platform, compiler_session._package_arch, None,
                )
        finally:
            compiler_session.close()


def test_pygslv_compiles_headers_and_math_fmu(tmp_path: Path) -> None:
    """Compile source plus header and load math calls from the FMU library.

    :param tmp_path: Isolated source, header and output directories.
    :return: None.
    """

    if importlib.util.find_spec("pygslv") is None:
        pytest.skip("The corrected pygslv wheel is unavailable")
    else:
        include_root: Path = tmp_path / "include"
        include_root.mkdir()
        header_path: Path = include_root / "math_probe.h"
        header_path.write_text(
            "#include <math.h>\n#define VG_MATH(x) (log(x) + sqrt(x) + pow(x, 3.1))\n",
            encoding="utf-8",
        )
        source_path: Path = tmp_path / "complete.c"
        _write_complete_fmi_two_cs_stub(source_path)
        source_text: str = source_path.read_text(encoding="utf-8")
        source_path.write_text(
            '#include "math_probe.h"\n' + source_text
            + "VG_EXPORT double fmu_math_probe(double x) { return VG_MATH(x); }\n",
            encoding="utf-8",
        )
        compiler_session: FmuCompilerSession = FmuCompilerSession()
        try:
            output_path: Path = tmp_path / ("math_fmu" + compiler_session._library_suffix)
            compiler_session.compile_shared_library(
                (source_path,), (include_root, tmp_path), output_path,
                FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
            )
            library: ctypes.CDLL = ctypes.CDLL(str(output_path))
            math_probe = library.fmu_math_probe
            math_probe.argtypes = [ctypes.c_double]
            math_probe.restype = ctypes.c_double
            observed: float = math_probe(2.0)
            expected: float = math.log(2.0) + math.sqrt(2.0) + math.pow(2.0, 3.1)
            assert math.isclose(observed, expected, rel_tol=1e-12)
        finally:
            compiler_session.close()


def test_fmu_compiler_import_order_keeps_highspy_before_pygslv() -> None:
    """Keep the declared HiGHS native-library load order in a fresh test run.

    :return: None.
    """

    if importlib.util.find_spec("pygslv") is None:
        pytest.skip("The corrected pygslv wheel is unavailable")
    else:
        loaded_modules: tuple[str, ...] = tuple(sys.modules)
        assert "highspy" in loaded_modules
        assert "pygslv" in loaded_modules
        assert loaded_modules.index("highspy") < loaded_modules.index("pygslv")


def test_compiler_rejects_empty_inputs(tmp_path: Path) -> None:
    """Reject a compilation request without source or include ownership.

    :param tmp_path: Isolated output directory supplied by pytest.
    :return: None.
    """

    output_path: Path = tmp_path / "empty.dll"
    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    with pytest.raises(ValueError, match="requires source files and include directories"):
        compile_fmu_shared_library(
            tuple(), tuple(), output_path, FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
            compiler_session=compiler_session,
        )


def test_compiler_rejects_missing_source(tmp_path: Path) -> None:
    """Reject a declared C translation unit that does not exist.

    :param tmp_path: Isolated source and output directory supplied by pytest.
    :return: None.
    """

    missing_source: Path = tmp_path / "missing.c"
    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    with pytest.raises(FileNotFoundError, match="compilation source is missing"):
        compile_fmu_shared_library(
            (missing_source,), (tmp_path,), tmp_path / "missing.dll", FmuBinaryInterface.FMI_TWO_MODEL_EXCHANGE,
            compiler_session=compiler_session,
        )


@pytest.mark.skipif(not fmu_compiler_available(), reason="The approved compiler package is unavailable on this host")
def test_compiler_rejects_binary_without_fmi_symbols(tmp_path: Path) -> None:
    """Compile a valid shared library and reject its absent FMI 1 contract.

    :param tmp_path: Isolated source, build, and output directory from pytest.
    :return: None.
    """

    source_path: Path = tmp_path / "not_an_fmu.c"
    source_path.write_text("int ordinary_function(void) { return 0; }\n", encoding="utf-8")
    system_name: str = platform.system().lower()
    if system_name == "windows":
        library_suffix: str = ".dll"
    else:
        if system_name == "linux":
            library_suffix = ".so"
        else:
            if system_name == "darwin":
                library_suffix = ".dylib"
            else:
                pytest.fail("The approved compiler package reports an unsupported host")
                library_suffix = ""
    with pytest.raises(RuntimeError, match="missing required symbols"):
        compile_fmu_shared_library(
            (source_path,),
            (tmp_path,),
            tmp_path / ("not_an_fmu" + library_suffix),
            FmuBinaryInterface.FMI_ONE_CO_SIMULATION,
            "MissingSymbols",
        )


def test_macho_dependency_parser_rejects_weak_external_library() -> None:
    """Apply the same allowlist to weak and reexported Mach-O dependencies.

    :return: None.
    """

    dependency_text: str = (
        "Mach header\n"
        "Load command 0\n"
        " cmd LC_LOAD_WEAK_DYLIB\n"
        " name /opt/vendor/libexternal.dylib (offset 24)\n"
    )
    violations: tuple[str, ...] = _runtime_dependency_violations(
        dependency_text,
        "darwin",
    )
    assert "undeclared runtime dependency: /opt/vendor/libexternal.dylib" in violations


@pytest.mark.skipif(
    not fmu_compiler_available(),
    reason="The approved compiler package is unavailable on this host",
)
def test_compiler_rejects_foreign_library_suffix(tmp_path: Path) -> None:
    """Reject a foreign output suffix before compiling generated source.

    :param tmp_path: Isolated source and output root supplied by pytest.
    :return: None.
    """

    source_path: Path = tmp_path / "model.c"
    source_path.write_text("int model(void) { return 0; }\n", encoding="utf-8")
    system_name: str = platform.system().lower()
    if system_name == "windows":
        foreign_suffix: str = ".so"
    else:
        foreign_suffix = ".dll"
    with pytest.raises(ValueError, match="suffix does not match"):
        compile_fmu_shared_library(
            (source_path,),
            (tmp_path,),
            tmp_path / ("model" + foreign_suffix),
            FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        )


@pytest.mark.skipif(
    not fmu_compiler_available(NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)),
    reason="The clang_tool_chain package is unavailable on this host",
)
def test_compiler_session_reuses_one_extraction_and_closes(tmp_path: Path) -> None:
    """Compile twice through shared tools and remove only session state.

    :param tmp_path: Isolated source and binary directory.
    :return: None.
    """

    source_path: Path = tmp_path / "complete.c"
    _write_complete_fmi_two_cs_stub(source_path)
    compiler_session: FmuCompilerSession = FmuCompilerSession(
        selection=NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)
    )
    library_suffix: str = compiler_session._library_suffix
    workspace_root: Path = compiler_session._workspace_root
    toolchain_root: Path = compiler_session._toolset.binary_root
    try:
        first_path: Path = compiler_session.compile_shared_library(
            (source_path,), (tmp_path,), tmp_path / ("first" + library_suffix), FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        )
        second_path: Path = compiler_session.compile_shared_library(
            (source_path,), (tmp_path,), tmp_path / ("second" + library_suffix), FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        )
        assert first_path.is_file()
        assert second_path.is_file()
        assert workspace_root.is_dir()
    finally:
        compiler_session.close()
    assert not workspace_root.exists()
    assert toolchain_root.is_dir()
    compiler_session.close()
    assert compiler_session._closed


def test_compiler_session_rejects_use_after_close(tmp_path: Path) -> None:
    """Reject a compile before touching inputs when the session is closed.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    compiler_session._closed = True
    with pytest.raises(RuntimeError, match="closed"):
        compiler_session.compile_shared_library(tuple(), tuple(), tmp_path / "unused.dll", FmuBinaryInterface.FMI_TWO_CO_SIMULATION)


def test_compiler_session_rejects_cross_thread_use_and_close(tmp_path: Path) -> None:
    """Reject compile and close from a different Thread object.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    with ThreadPoolExecutor(max_workers=1) as executor:
        compile_future = executor.submit(
            compiler_session.compile_shared_library,
            tuple(), tuple(), tmp_path / "unused.dll", FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        )
        close_future = executor.submit(compiler_session.close)
        with pytest.raises(RuntimeError, match="creating process and thread"):
            compile_future.result()
        with pytest.raises(RuntimeError, match="creating process and thread"):
            close_future.result()


def test_compiler_session_rejects_pid_mismatch(tmp_path: Path) -> None:
    """Reject an inherited session whose creator process differs.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    compiler_session._creator_pid = os.getpid() + 1
    with pytest.raises(RuntimeError, match="creating process and thread"):
        compiler_session.close()


def test_compiler_session_rejects_serialization(tmp_path: Path) -> None:
    """Reject pickle transport of process-local executable ownership.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    with pytest.raises(TypeError, match="cannot be serialized"):
        pickle.dumps(compiler_session)






def test_compiler_session_rejects_reentry_and_close_during_compile(tmp_path: Path) -> None:
    """Reject reentry and cleanup while the session is marked active.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    compiler_session._compile_active = True
    with pytest.raises(RuntimeError, match="reentered"):
        compiler_session.compile_shared_library(tuple(), tuple(), tmp_path / "unused.dll", FmuBinaryInterface.FMI_TWO_CO_SIMULATION)
    with pytest.raises(RuntimeError, match="during compilation"):
        compiler_session.close()


def test_compiler_session_cleanup_failure_is_retriable(tmp_path: Path) -> None:
    """Keep cleanup retryable until the exact workspace is absent.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    with pytest.raises(OSError):
        compiler_session.close()
    assert not compiler_session._closed
    compiler_session._workspace_root.unlink()
    compiler_session._workspace_root.mkdir()
    compiler_session.close()
    assert compiler_session._closed


def test_owned_session_cleanup_failure_preserves_primary_error(tmp_path: Path) -> None:
    """Raise the work error from cleanup when both operations fail.

    :param tmp_path: Isolated synthetic state directory.
    :return: None.
    """

    compiler_session: FmuCompilerSession = _build_synthetic_session_for_cleanup_failure(tmp_path)
    primary_error: ValueError = ValueError("primary compilation failure")
    with pytest.raises(ValueError, match="primary compilation failure") as captured:
        _close_owned_compiler_session(compiler_session, primary_error)
    assert isinstance(captured.value.__cause__, OSError)


@pytest.mark.skipif(
    not fmu_compiler_available(NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)),
    reason="The clang_tool_chain package is unavailable on this host",
)
def test_compiler_session_remains_reusable_after_compile_failure(tmp_path: Path) -> None:
    """Clear active state after failure so a valid compile can follow.

    :param tmp_path: Isolated source and binary directory.
    :return: None.
    """

    source_path: Path = tmp_path / "model.c"
    source_path.write_text("this is invalid C\n", encoding="utf-8")
    compiler_session: FmuCompilerSession = FmuCompilerSession(
        selection=NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)
    )
    library_suffix: str = compiler_session._library_suffix
    try:
        with pytest.raises(RuntimeError, match="Clang failed"):
            compiler_session.compile_shared_library(
                (source_path,), (tmp_path,), tmp_path / ("invalid" + library_suffix), FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
            )
        assert not compiler_session._compile_active
        _write_complete_fmi_two_cs_stub(source_path)
        valid_path: Path = compiler_session.compile_shared_library(
            (source_path,), (tmp_path,), tmp_path / ("valid" + library_suffix), FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        )
        assert valid_path.is_file()
    finally:
        compiler_session.close()

@pytest.mark.skipif(
    not fmu_compiler_available(NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)),
    reason="The clang_tool_chain package is unavailable on this host",
)
def test_fmu_compiler_session_uses_local_llvm(tmp_path: Path) -> None:
    """Compile and validate one FMI binary through explicit LOCAL_LLVM roots.

    :param tmp_path: Isolated source and output directory.
    :return: None.
    """

    package_toolset: NativeCompilerToolset = resolve_native_compiler_toolset(
        NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)
    )
    local_selection: NativeCompilerSelection = NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=package_toolset.binary_root,
        support_root=package_toolset.support_root,
        sdk_root=package_toolset.sdk_root,
    )
    source_path: Path = tmp_path / "local_complete.c"
    _write_complete_fmi_two_cs_stub(source_path)
    compiler_session: FmuCompilerSession = FmuCompilerSession(selection=local_selection)
    try:
        output_path: Path = tmp_path / ("local_complete" + compiler_session._library_suffix)
        compiled_path: Path = compiler_session.compile_shared_library(
            source_files=(source_path,),
            include_directories=(tmp_path,),
            output_path=output_path,
            interface=FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        )
        assert compiled_path.is_file()
        assert compiler_session._toolset.framework == NativeCompilerFramework.LOCAL_LLVM
    finally:
        compiler_session.close()
