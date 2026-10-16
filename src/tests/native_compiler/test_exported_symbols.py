"""Exercise real native compilation and static exports through the shared facade."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess

import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import CompilerName, NativeCompilerFramework
from VeraGridEngine.Utils.Compiler.interface import Compiler
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.local_llvm_interface import (
    LocalLlvmCompilerHandler, _build_local_llvm_compile_command,
)
from VeraGridEngine.Utils.Compiler.library_inspection import (
    parse_objdump_pe_exports as _parse_llvm_pe_exports,
    parse_objdump_elf_exports as _parse_llvm_elf_exports,
    parse_llvm_macho_exports as _parse_llvm_macho_exports,
    parse_msvc_pe_exports, parse_apple_macho_exports,
)
from VeraGridEngine.IO.native_compiler.pygslv_interface import PygslvCompilerHandler
from VeraGridEngine.IO.native_compiler.selected_interface import (
    load_saved_local_llvm_selection, resolve_native_compiler, resolve_native_compiler_toolset,
)


def test_native_handler_injection_preserves_facade(tmp_path: Path) -> None:
    """Keep native arguments, metadata and facade move/cleanup semantics.

    :param tmp_path: Isolated source/build/destination root.
    :return: None.
    """
    selection: NativeCompilerSelection | None = load_saved_local_llvm_selection()
    if selection is None:
        pytest.skip("No saved LLVM installation")
    else:
        pass
    toolset: NativeCompilerToolset = resolve_native_compiler_toolset(selection)
    logger: Logger = Logger()
    handler: LocalLlvmCompilerHandler = LocalLlvmCompilerHandler(toolset, logger)
    compiler: Compiler = Compiler(logger=logger, compiler_handler=handler)
    assert compiler.get_handler() is handler
    assert compiler.get_compiler_paths() == dict()
    assert compiler.get_compiler_status() == dict()
    assert compiler.get_selected_compiler() == CompilerName.CLANG
    assert handler.get_native_framework() == NativeCompilerFramework.LOCAL_LLVM
    source: Path = tmp_path / "facade.c"
    source.write_text("int ordinary_definition(void) { return 3; }\n", encoding="utf-8")
    output: Path = tmp_path / ("facade" + toolset.library_suffix)
    build: Path = tmp_path / "build"
    command: list[str] = _build_local_llvm_compile_command(toolset, [str(source)], [str(tmp_path)], output)
    assert command[1:1 + len(toolset.compiler_prefix_arguments)] == list(toolset.compiler_prefix_arguments)
    assert str(source.resolve()) in command and "-std=c99" in command
    assert compiler.compile([str(source)], str(build), output.name, str(output), True, [str(tmp_path)])
    assert output.is_file() and not build.exists()
    assert compiler.get_compiled_library_path() == str(output)
    assert not compiler.compile([str(tmp_path / "missing.c")], str(tmp_path / "bad-build"), output.name)
    assert compiler.get_compiled_library_path() is None
    # Uninjected callers retain executable discovery/status semantics, including failure.
    generic_paths: dict[CompilerName, str] = dict((name, str(tmp_path / ("unavailable-" + name.value))) for name in CompilerName)
    generic: Compiler = Compiler(compiler_name=CompilerName.GCC, compiler_paths=generic_paths)
    assert generic.get_requested_compiler() == CompilerName.GCC
    assert generic.get_handler() is None
    assert set(generic.get_compiler_paths()) == set(CompilerName)
    assert generic.get_compiler_status() != dict()
    with pytest.raises(RuntimeError, match="No compiler provider"):
        generic.get_exported_symbols(str(output))


@pytest.mark.parametrize("exported", (True, False))
def test_native_exports_reject_hidden_definitions(tmp_path: Path, exported: bool) -> None:
    """Distinguish named exports from an ordinary hidden native definition.

    :param tmp_path: Isolated compiler workspace.
    :param exported: Explicitly publish the test function or keep it hidden.
    :return: None.
    """
    compiler: Compiler | None = resolve_native_compiler()
    if compiler is None:
        pytest.skip("No saved LLVM installation")
    else:
        pass
    source: Path = tmp_path / "exports.c"
    attribute: str = "VG_EXPORT" if exported else "VG_HIDDEN"
    source.write_text(
        '#if defined(_WIN32)\n#define VG_EXPORT __declspec(dllexport)\n#define VG_HIDDEN\n'
        '#else\n#define VG_EXPORT __attribute__((visibility("default")))\n'
        '#define VG_HIDDEN __attribute__((visibility("hidden")))\n#endif\n'
        'VG_EXPORT int anchor(void) { return 1; }\n' + attribute + ' int inspected(void) { return 2; }\n',
        encoding="utf-8",
    )
    selection: NativeCompilerSelection | None = load_saved_local_llvm_selection()
    assert selection is not None
    toolset: NativeCompilerToolset = resolve_native_compiler_toolset(selection)
    output: Path = tmp_path / ("exports" + toolset.library_suffix)
    assert compiler.compile([str(source)], str(tmp_path / "build"), output.name, str(output), True)
    symbols: tuple[str, ...] = compiler.get_exported_symbols(str(output))
    assert "anchor" in symbols
    assert ("inspected" in symbols) == exported
    renamed: Path = output.with_name("renamed" + output.suffix)
    output.rename(renamed)
    renamed.unlink()
    assert not output.exists() and not renamed.exists()
    if toolset.package_platform == "win":
        # Cross-generation exercises the real ELF parser without claiming Linux execution.
        elf_path: Path = tmp_path / "exports.so"
        elf_command: list[str] = list((
            str(toolset.compiler_path), "--target=x86_64-unknown-linux-gnu",
            "--ld-path=" + str(toolset.linker_path), "-nostdlib", "-shared",
            "-fvisibility=hidden", str(source), "-o", str(elf_path),
        ))
        compilation: subprocess.CompletedProcess[str] = subprocess.run(elf_command, capture_output=True, text=True, check=False)
        assert compilation.returncode == 0, compilation.stderr
        inspection: subprocess.CompletedProcess[str] = subprocess.run(
            [str(toolset.objdump_path), "--dynamic-syms", str(elf_path)],
            capture_output=True, text=True, check=False,
        )
        assert inspection.returncode == 0, inspection.stderr
        elf_names: tuple[str, ...] = _parse_llvm_elf_exports(inspection.stdout)
        assert "anchor" in elf_names and ("inspected" in elf_names) == exported
    else:
        pass


def test_native_export_output_validation() -> None:
    """Reject malformed views and ignore imports, hidden and ordinal-only names.

    :return: None.
    """
    pe: str = 'lib.dll: file format coff-x86-64\n\tDLL\nMagic 020b (PE32+)\nEntry 0 1234 0040 Export Directory [.edata]\nExport Table:\n Ordinal      RVA  Name\n 1 0x1234 exported\n 2 0x1240\n\n'
    assert _parse_llvm_pe_exports(pe) == ("exported",)
    empty_pe: str = 'lib.dll: file format coff-x86-64\n\tDLL\nMagic 020b (PE32+)\nEntry 0 0000 0000 Export Directory [.edata]\n'
    assert _parse_llvm_pe_exports(empty_pe) == tuple()
    elf: str = 'lib.so: file format elf64-x86-64\nDYNAMIC SYMBOL TABLE:\n00001000 g DF .text 00000008 exported\n00000000 g DF *UND* 00000000 imported\n00001010 g DF .text 00000008 .hidden hidden\n00001020 l DF .text 00000008 local\n'
    assert _parse_llvm_elf_exports(elf) == ("exported",)
    assert _parse_llvm_macho_exports('lib.dylib:\nExports trie:\n0x1000 _exported\n') == ("exported",)
    gnu_pe: str = pe.replace("coff-x86-64", "pei-x86-64").replace("Export Table:\n Ordinal      RVA  Name\n 1 0x1234 exported\n 2 0x1240", "[Ordinal/Name Pointer] Table\n [ 0] exported")
    assert _parse_llvm_pe_exports(gnu_pe) == ("exported",)
    # The installed GNU 2.46 tool adds ordinal metadata and hexadecimal hints;
    # these fields must never enter the exported-symbol inventory as names.
    gnu_pe_with_hints: str = gnu_pe.replace(
        "[Ordinal/Name Pointer] Table\n [ 0] exported",
        "[Ordinal/Name Pointer] Table -- Ordinal Base 1\n Ordinal Hint Name\n [ 0] +base[ 1] 0000 exported",
    )
    assert _parse_llvm_pe_exports(gnu_pe_with_hints) == ("exported",)
    with pytest.raises(RuntimeError):
        _parse_llvm_pe_exports(gnu_pe_with_hints.replace("0000 exported", "0000"))
    with pytest.raises(RuntimeError):
        _parse_llvm_pe_exports(gnu_pe_with_hints.replace("0000 exported", "invalid-hint exported"))
    with pytest.raises(RuntimeError):
        _parse_llvm_pe_exports(gnu_pe_with_hints.replace("0000 exported", "0000 exported extra"))
    msvc: str = "File Type: DLL\n8664 machine (x64)\n20B magic # (PE32+)\nSection contains the following exports\nordinal hint RVA      name\n1 0 00001000 exported\n2 1 00001010 [NONAME]\n\nSummary\n"
    assert parse_msvc_pe_exports(msvc) == ("exported",)
    assert parse_msvc_pe_exports(msvc.replace("Summary", "SECTION HEADER #3\n.data name\nSummary")) == ("exported",)
    apple: str = "library [arm64]:\n    -exports:\n        offset      symbol\n        0x00001000 _exported\n        [re-export] _forwarded (from libSystem)\n"
    assert parse_apple_macho_exports(apple) == ("exported", "forwarded")
    with pytest.raises(RuntimeError):
        parse_msvc_pe_exports(msvc.replace("1 0 00001000 exported", "broken"))
    with pytest.raises(RuntimeError):
        parse_apple_macho_exports(apple + "broken\n")
    invalid: str
    for invalid in ("", "file format coff-x86-64", pe.replace("1 0x1234 exported", "broken export row"), pe.replace("Export Table:", "lost table")):
        with pytest.raises(RuntimeError):
            _parse_llvm_pe_exports(invalid)
    for invalid in ("", "DYNAMIC SYMBOL TABLE:\nbroken", elf + "garbage\n"):
        with pytest.raises(RuntimeError):
            _parse_llvm_elf_exports(invalid)
    for invalid in ("", "arbitrary:", "Exports trie:\nbroken"):
        with pytest.raises(RuntimeError):
            _parse_llvm_macho_exports(invalid)


def test_native_inspection_is_independent_of_binary_producer(tmp_path: Path) -> None:
    """Inspect a library compiled outside the shared facade.

    :param tmp_path: Isolated external-producer workspace.
    :return: None.
    """
    selection: NativeCompilerSelection | None = load_saved_local_llvm_selection()
    if selection is None:
        pytest.skip("No saved LLVM installation")
    else:
        pass
    toolset: NativeCompilerToolset = resolve_native_compiler_toolset(selection)
    source: Path = tmp_path / "external.c"
    source.write_text('#if defined(_WIN32)\n__declspec(dllexport)\n#endif\nint external_name(void) { return 1; }\n', encoding="utf-8")
    output: Path = tmp_path / ("external" + toolset.library_suffix)
    command: list[str] = list((str(toolset.compiler_path),))
    command.extend(toolset.compiler_prefix_arguments)
    command.extend(("-dynamiclib" if toolset.package_platform == "darwin" else "-shared", str(source), "-o", str(output)))
    result: subprocess.CompletedProcess[str] = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    compiler: Compiler | None = resolve_native_compiler(selection)
    assert compiler is not None
    assert "external_name" in compiler.get_exported_symbols(str(output))
    invalid: Path = tmp_path / ("invalid" + toolset.library_suffix)
    invalid.write_text("not a shared library", encoding="utf-8")
    with pytest.raises(RuntimeError):
        compiler.get_exported_symbols(str(invalid))


def test_optional_pygslv_does_not_switch_provider(tmp_path: Path) -> None:
    """A selected absent/broken package never falls back to saved LLVM.

    :param tmp_path: Explicit invalid executable root for a package provider.
    :return: None.
    """
    selection: NativeCompilerSelection = NativeCompilerSelection(NativeCompilerFramework.PYGSLV)
    handler: PygslvCompilerHandler = PygslvCompilerHandler()
    compiler: Compiler | None = resolve_native_compiler(selection)
    if handler.setup_valid:
        assert compiler is not None
        assert isinstance(compiler.get_handler(), PygslvCompilerHandler)
        assert compiler.get_selected_compiler() is None
    else:
        assert compiler is None
        assert len(handler.logger.entries) > 0
    assert resolve_native_compiler(NativeCompilerSelection(NativeCompilerFramework.PYGSLV, tmp_path)) is None


@pytest.mark.parametrize("case", ("complete", "missing", "hidden"))
def test_pygslv_real_compile_and_inspection(tmp_path: Path, case: str) -> None:
    """Qualify the real optional package only when installed with its API.

    :param tmp_path: Package compile/inspection workspace.
    :param case: Publish the inspected name, omit it or define it hidden.
    :return: None; absence stays an explicit skip, never substitute-provider success.
    """
    if importlib.util.find_spec("pygslv") is None:
        pytest.skip("Optional pygslv is not installed; execution qualification remains UNKNOWN")
    else:
        pass
    handler: PygslvCompilerHandler = PygslvCompilerHandler()
    assert handler.setup_valid, "Installed pygslv is broken or lacks its required API"
    compiler: Compiler = Compiler(compiler_handler=handler)
    source: Path = tmp_path / "package.c"
    source_text: str = '#if defined(_WIN32)\n#define VG_EXPORT __declspec(dllexport)\n#define VG_HIDDEN\n#else\n#define VG_EXPORT __attribute__((visibility("default")))\n#define VG_HIDDEN __attribute__((visibility("hidden")))\n#endif\nVG_EXPORT int package_anchor(void) { return 0; }\n'
    if case == "missing":
        pass
    else:
        source_text += ("VG_EXPORT" if case == "complete" else "VG_HIDDEN") + ' int package_export(void) { return 1; }\n'
    source.write_text(source_text, encoding="utf-8")
    assert compiler.compile([str(source)], str(tmp_path / "build"))
    output: str | None = compiler.get_compiled_library_path()
    assert output is not None
    names: tuple[str, ...] = compiler.get_exported_symbols(output)
    assert "package_anchor" in names
    assert ("package_export" in names) == (case == "complete")
