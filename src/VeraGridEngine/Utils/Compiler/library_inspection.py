"""Static shared-library export inspection owned by the compiler interface."""
from __future__ import annotations

from enum import Enum
from pathlib import Path
import platform
import re
import shutil
import subprocess

from VeraGridEngine.enumerations import CompilerName


class CompilerInspectionTool(Enum):
    """Command protocols supported by existing compiler installations."""

    OBJDUMP = "objdump"
    MSVC_LINK = "msvc_link"
    APPLE_DYLD_INFO = "apple_dyld_info"


def resolve_compiler_inspector(executable_path: str, driver: CompilerName | None) -> tuple[CompilerInspectionTool, Path] | None:
    """Find an installed inspector belonging to the selected compiler family.

    :param executable_path: Compiler executable already selected by the facade.
    :param driver: Existing compiler enum, or None for an in-process provider.
    :return: Existing command protocol and executable, or None when unavailable.
    """
    compiler: Path = Path(executable_path)
    if not compiler.is_absolute() and compiler.name == executable_path:
        resolved: str | None = shutil.which(executable_path)
        if resolved is None:
            return None
        else:
            compiler = Path(resolved)
    else:
        pass
    compiler = compiler.resolve()
    inspector: Path
    if driver == CompilerName.MSVC:
        inspector = compiler.parent / "link.exe"
        if inspector.is_file():
            return CompilerInspectionTool.MSVC_LINK, inspector
        else:
            return None
    elif driver in (CompilerName.GCC, CompilerName.CLANG):
        if platform.system() == "Windows":
            # Native siblings belong to the selected installation and can resolve
            # its DLLs; driver-reported MinGW objdump names may be Unix scripts.
            inspector_name: str
            for inspector_name in ("objdump.exe", "llvm-objdump.exe"):
                inspector = compiler.parent / inspector_name
                if inspector.is_file():
                    return CompilerInspectionTool.OBJDUMP, inspector
                else:
                    pass
        else:
            pass
        if platform.system() == "Darwin":
            candidate: str | None = shutil.which("dyld_info", path=str(compiler.parent)) or shutil.which("dyld_info")
            if candidate is None:
                return None
            else:
                return CompilerInspectionTool.APPLE_DYLD_INFO, Path(candidate)
        else:
            # Ask this driver for its tool; do not impose another provider's installation.
            try:
                result: subprocess.CompletedProcess[str] = subprocess.run(
                    [str(compiler), "-print-prog-name=objdump"], capture_output=True, text=True, check=False,
                )
            except OSError:
                return None
            else:
                name: str = result.stdout.strip()
                if result.returncode != 0 or not name or "\n" in name:
                    return None
                else:
                    inspector = Path(name)
                    if inspector.is_absolute() and inspector.is_file():
                        pass
                    else:
                        candidate = shutil.which(name, path=str(compiler.parent)) or shutil.which(name)
                        if candidate is None:
                            return None
                        else:
                            inspector = Path(candidate)
                    if platform.system() == "Windows" and inspector.suffix.lower() != ".exe":
                        # Do not send Unix wrappers to CreateProcess or introduce a shell.
                        return None
                    else:
                        return CompilerInspectionTool.OBJDUMP, inspector
    else:
        return None


def build_export_inspection_command(tool: CompilerInspectionTool, executable: Path, library: Path) -> list[str]:
    """Build the static inspection command for the host library format.

    :param tool: Protocol supplied by the selected compiler handler.
    :param executable: Existing inspector executable.
    :param library: Absolute shared-library path.
    :return: Explicit executable and arguments without a shell or loader.
    """
    command: list[str] = list((str(executable),))
    if tool == CompilerInspectionTool.MSVC_LINK:
        command.extend(("/dump", "/headers", "/exports"))
    elif tool == CompilerInspectionTool.APPLE_DYLD_INFO:
        command.extend(("-arch", "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64", "-exports"))
    else:
        if platform.system() == "Windows":
            command.append("--private-headers")
        elif platform.system() == "Linux":
            command.append("--dynamic-syms")
        else:
            command.extend(("--macho", "--arch=" + ("arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"), "--exports-trie"))
    command.append(str(library))
    return command


def parse_compiler_exports(output: str, tool: CompilerInspectionTool) -> tuple[str, ...]:
    """Normalize a successful inspector's output without applying FMI policy.

    :param output: Captured standard output of static inspection.
    :param tool: Protocol that produced the output.
    :return: Externally visible named exports in source-level spelling.
    """
    if tool == CompilerInspectionTool.MSVC_LINK:
        return parse_msvc_pe_exports(output)
    elif tool == CompilerInspectionTool.APPLE_DYLD_INFO:
        return parse_apple_macho_exports(output)
    elif platform.system() == "Windows":
        return parse_objdump_pe_exports(output)
    elif platform.system() == "Linux":
        return parse_objdump_elf_exports(output)
    else:
        return parse_llvm_macho_exports(output)


def parse_objdump_pe_exports(output: str) -> tuple[str, ...]:
    """Read named PE exports from the existing objdump private-header view.

    :param output: Successful GNU or LLVM ``objdump --private-headers`` output.
    :return: Export directory names; ordinary COFF definitions are excluded.
    :raises RuntimeError: When the output is malformed or is not native PE.
    """
    if not ("file format coff-x86-64" in output or "file format pei-x86-64" in output) or "(PE32+)" not in output or re.search(r"^\s*DLL\s*$", output, re.MULTILINE) is None:
        raise RuntimeError("objdump inspection did not report a native PE library")
    else:
        pass
    directory: re.Match[str] | None = re.search(r"^Entry 0\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+) Export Directory.*$", output, re.MULTILINE)
    names: list[str] = list()
    stripped: str
    match: re.Match[str] | None
    if directory is None:
        raise RuntimeError("objdump PE output is missing its export data directory")
    elif int(directory.group(1), 16) == 0 and int(directory.group(2), 16) == 0:
        return tuple()
    elif "[Ordinal/Name Pointer] Table" in output:
        # GNU emits named pointers separately from the ordinal address table.
        table: str = output.split("[Ordinal/Name Pointer] Table", 1)[1]
        # GNU 2.46 declares hexadecimal hints explicitly; require a following
        # name in that format so a truncated hint cannot become an export.
        has_hints: bool = re.search(r"^\s*Ordinal\s+Hint\s+Name\s*$", table, re.MULTILINE) is not None
        row_pattern: str = (
            r"\[\s*\d+\]\s+(?:\+base\[\s*\d+\]\s+)?"
            + (r"[0-9a-fA-F]+\s+" if has_hints else "") + r"(\S+)"
        )
        row: str
        for row in table.splitlines():
            stripped = row.strip()
            if not stripped:
                pass
            elif re.fullmatch(r"-- Ordinal Base \d+|Ordinal\s+Hint\s+Name", stripped) is not None:
                # The table suffix and column labels describe structure, not symbols.
                pass
            elif stripped.startswith("["):
                match = re.fullmatch(row_pattern, stripped)
                if match is None:
                    raise RuntimeError("Malformed GNU PE export row")
                else:
                    names.append(match.group(1))
            elif stripped.startswith(("The Function Table", "PE File Base Relocations", "Sections:")):
                break
            else:
                raise RuntimeError("Unrecognized GNU PE export output")
        return tuple(names)
    elif "Export Table:" not in output or "Ordinal      RVA  Name" not in output:
        raise RuntimeError("LLVM PE output is missing its declared export table")
    else:
        pass
    # LLVM presents names alongside addresses; ordinal-only entries stay unnamed.
    in_exports: bool = False
    line: str
    for line in output.splitlines():
        stripped = line.strip()
        if stripped == "Export Table:":
            in_exports = True
        elif in_exports:
            if not stripped:
                in_exports = False
            elif stripped.startswith(("DLL name:", "Ordinal base:", "Ordinal")):
                pass
            else:
                match = re.fullmatch(r"\d+\s+0x[0-9a-fA-F]+(?:\s+(\S+)(?:\s+.*)?)?", stripped)
                if match is None:
                    raise RuntimeError("Malformed LLVM PE export row")
                else:
                    if match.group(1) is not None:
                        names.append(match.group(1))
                    else:
                        # Valid ordinal-only exports have no source-level name.
                        pass
        else:
            pass
    return tuple(names)


def parse_objdump_elf_exports(output: str) -> tuple[str, ...]:
    """Read externally visible definitions from the ELF dynamic table.

    :param output: Successful GNU or LLVM ``objdump --dynamic-syms`` output.
    :return: Defined global/weak names with default visibility and version.
    :raises RuntimeError: When the dynamic table view is malformed.
    """
    if "file format elf64-x86-64" in output and "DYNAMIC SYMBOL TABLE:" in output:
        pass
    else:
        raise RuntimeError("objdump inspection did not report a native ELF dynamic table")
    names: list[str] = list()
    table: str = output.split("DYNAMIC SYMBOL TABLE:", 1)[1]
    line: str
    for line in table.splitlines():
        fields: list[str] = line.split()
        if not fields:
            pass
        elif len(fields) < 5 or re.fullmatch(r"[0-9a-fA-F]+", fields[0]) is None:
            raise RuntimeError("Malformed objdump ELF dynamic symbol row")
        elif fields[1] in ("g", "w", "u") and "*UND*" not in fields and ".hidden" not in fields and ".internal" not in fields and not fields[-2].startswith("("):
            names.append(fields[-1])
        else:
            pass
    return tuple(names)


def parse_llvm_macho_exports(output: str) -> tuple[str, ...]:
    """Read source-level names from the Mach-O exports trie view.

    :param output: Successful native-architecture objdump exports-trie output.
    :return: Exported names with the Mach-O linker underscore removed once.
    :raises RuntimeError: When an export row cannot be interpreted.
    """
    if "Exports trie:" in output:
        pass
    else:
        raise RuntimeError("LLVM Mach-O output is missing its exports trie view")
    names: list[str] = list()
    line: str
    for line in output.splitlines():
        stripped: str = line.strip()
        if stripped.startswith("0x"):
            match: re.Match[str] | None = re.fullmatch(r"0x[0-9a-fA-F]+\s+(\S+)(?:\s+.*)?", stripped)
            if match is None:
                raise RuntimeError("Malformed LLVM Mach-O export row")
            else:
                name: str = match.group(1)
                names.append(name[1:] if name.startswith("_") else name)
        elif not stripped or stripped.endswith(":") or stripped == "Exports trie:":
            pass
        else:
            raise RuntimeError("Unrecognized LLVM Mach-O export output")
    return tuple(names)


def parse_msvc_pe_exports(output: str) -> tuple[str, ...]:
    """Read names from the installed MSVC linker's PE export view.

    :param output: Successful ``link /dump /headers /exports`` output.
    :return: Named exports, excluding ordinal-only entries.
    :raises RuntimeError: For a non-native DLL or malformed export table.
    """
    if "File Type: DLL" in output and "8664 machine (x64)" in output and "20B magic # (PE32+)" in output:
        pass
    else:
        raise RuntimeError("MSVC inspection did not report a native PE library")
    names: list[str] = list()
    in_exports: bool = False
    declared: bool = "Section contains the following exports" in output
    table_present: bool = False
    line: str
    for line in output.splitlines():
        stripped: str = line.strip()
        if re.fullmatch(r"ordinal\s+hint\s+RVA\s+name", stripped):
            in_exports = True
            table_present = True
        elif in_exports:
            if not stripped:
                pass
            elif stripped == "Summary" or stripped.startswith("SECTION HEADER #"):
                in_exports = False
            else:
                match: re.Match[str] | None = re.fullmatch(r"\d+\s+[0-9A-Fa-f]+\s+(?:[0-9A-Fa-f]+\s+)?(\S+)(?:\s+.*)?", stripped)
                if match is None:
                    raise RuntimeError("Malformed MSVC PE export row")
                elif match.group(1) == "[NONAME]":
                    pass
                else:
                    names.append(match.group(1))
        else:
            pass
    if declared and not table_present:
        raise RuntimeError("MSVC output is missing its declared export table")
    elif not declared and re.search(r"^\s*0 \[\s*0\] RVA \[size\] of Export Directory", output, re.MULTILINE) is None:
        raise RuntimeError("MSVC output is missing its export data directory")
    else:
        return tuple(names)


def parse_apple_macho_exports(output: str) -> tuple[str, ...]:
    """Read Apple's dyld_info export view for the requested host architecture.

    :param output: Successful ``dyld_info -arch ... -exports`` output.
    :return: Export names with the linker underscore removed once.
    :raises RuntimeError: When the declared export view is absent or malformed.
    """
    if "-exports:" in output and "offset" in output and "symbol" in output:
        pass
    else:
        raise RuntimeError("Apple inspection is missing its export view")
    names: list[str] = list()
    table: str = output.split("-exports:", 1)[1]
    line: str
    for line in table.splitlines():
        stripped: str = line.strip()
        if not stripped or re.fullmatch(r"offset\s+symbol", stripped):
            pass
        else:
            match: re.Match[str] | None = re.fullmatch(r"(?:0x[0-9a-fA-F]+|\[re-export\])\s+(\S+)(?:\s+.*)?", stripped)
            if match is None:
                raise RuntimeError("Malformed Apple Mach-O export row")
            else:
                name: str = match.group(1)
                names.append(name[1:] if name.startswith("_") else name)
    return tuple(names)
