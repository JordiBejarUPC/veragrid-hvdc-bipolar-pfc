# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
from typing import Tuple

from VeraGridEngine.enumerations import IeeeCigreDllPlatform
from VeraGridEngine.IO.manufacturer_native.binary_validation import _inspect_native_binary
from VeraGridEngine.IO.manufacturer_native.worker_artifact import _compiler_path


def hash_file(path: Path) -> str:
    """Hash one fixture input or output.

    :param path: Regular file.
    :return: Lowercase SHA-256.
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_fixture(compiler: Path,
                  source: Path,
                  output: Path,
                  definitions: Tuple[str, ...]) -> Tuple[str, ...]:
    """Compile one pinned PE32 fixture mode.

    :param compiler: Compiler managed by clang-tool-chain.
    :param source: Shared fixture source.
    :param output: Destination DLL.
    :param definitions: Exact ordered compile-time mode definitions.
    :return: Exact ordered arguments.
    """
    arguments: list[str] = list((
        "--target=i686-pc-windows-msvc", "-std=c11", "-O2", "-shared", "-Wall", "-Wextra",
        "-Werror", "-Wno-unused-command-line-argument", "-fuse-ld=lld-link", "-fno-ident",
        "-Xlinker", "/Brepro", "-Xlinker", "/nxcompat", "-Xlinker", "/dynamicbase",
    ))
    definition: str
    for definition in definitions:
        arguments.append("-D" + definition + "=1")
    arguments.extend(("-o", output.name, source.name))
    subprocess.run([str(compiler), *arguments], check=True, cwd=str(source.parent))
    suffix: str
    for suffix in (".lib", ".exp"):
        auxiliary: Path = output.with_suffix(suffix)
        if auxiliary.exists():
            auxiliary.unlink()
        else:
            pass
    return tuple(arguments)


def write_manifest(root: Path,
                   compiler: Path,
                   normal_arguments: Tuple[str, ...],
                   null_arguments: Tuple[str, ...],
                   qualified_arguments: Tuple[str, ...]) -> None:
    """Write source, mode, compiler, import and binary identities for all fixtures.

    :param root: Fixture directory.
    :param compiler: Compiler managed by clang-tool-chain.
    :param normal_arguments: NORMAL build arguments.
    :param null_arguments: NULL_GET_INFO build arguments.
    :param qualified_arguments: QUALIFIED build arguments.
    :return: None.
    """
    normal: Path = root / "fixture_normal_x86.dll"
    null_model: Path = root / "fixture_null_get_info_x86.dll"
    qualified: Path = root / "fixture_qualified_x86.dll"
    normal_size: int
    null_size: int
    qualified_size: int
    normal_imports: Tuple[str, ...]
    null_imports: Tuple[str, ...]
    qualified_imports: Tuple[str, ...]
    normal_size, normal_imports = _inspect_native_binary(
        normal, IeeeCigreDllPlatform.WINDOWS_X86, 64 * 1024 * 1024,
    )
    null_size, null_imports = _inspect_native_binary(
        null_model, IeeeCigreDllPlatform.WINDOWS_X86, 64 * 1024 * 1024,
    )
    qualified_size, qualified_imports = _inspect_native_binary(
        qualified, IeeeCigreDllPlatform.WINDOWS_X86, 64 * 1024 * 1024,
    )

    manifest: dict[str, object] = dict()
    manifest["schema_version"] = 1
    manifest["source_sha256"] = hash_file(root / "fixture.c")
    manifest["compiler_name"] = compiler.name
    manifest["compiler_sha256"] = hash_file(compiler)
    manifest["normal_arguments"] = list(normal_arguments)
    manifest["null_get_info_arguments"] = list(null_arguments)
    manifest["qualified_arguments"] = list(qualified_arguments)
    manifest["normal_imports"] = list(normal_imports)
    manifest["null_get_info_imports"] = list(null_imports)
    manifest["qualified_imports"] = list(qualified_imports)
    manifest["normal_size"] = normal_size
    manifest["null_get_info_size"] = null_size
    manifest["qualified_size"] = qualified_size
    manifest["normal_sha256"] = hash_file(normal)
    manifest["null_get_info_sha256"] = hash_file(null_model)
    manifest["qualified_sha256"] = hash_file(qualified)
    (root / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    """Build every fixture twice and publish only byte-identical PE32 results.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    source: Path = root / "fixture.c"
    compiler: Path = _compiler_path()
    normal: Path = root / "fixture_normal_x86.dll"
    null_model: Path = root / "fixture_null_get_info_x86.dll"
    qualified: Path = root / "fixture_qualified_x86.dll"

    # The protocol fixture preserves distinct nonzero ABI codes for the golden
    # lifecycle, while the two companion modes isolate their one intended case.
    normal_arguments: Tuple[str, ...] = build_fixture(compiler, source, normal, tuple())
    normal_bytes: bytes = normal.read_bytes()
    normal.unlink()
    if normal_arguments != build_fixture(compiler, source, normal, tuple()) or normal.read_bytes() != normal_bytes:
        raise RuntimeError("NORMAL PE32 fixture build is not reproducible")
    else:
        pass

    null_definitions: Tuple[str, ...] = ("NULL_GET_INFO",)
    null_arguments: Tuple[str, ...] = build_fixture(
        compiler, source, null_model, null_definitions,
    )
    null_bytes: bytes = null_model.read_bytes()
    null_model.unlink()
    if (
            null_arguments != build_fixture(compiler, source, null_model, null_definitions)
            or null_model.read_bytes() != null_bytes
    ):
        raise RuntimeError("NULL_GET_INFO PE32 fixture build is not reproducible")
    else:
        pass

    qualified_definitions: Tuple[str, ...] = ("QUALIFIED",)
    qualified_arguments: Tuple[str, ...] = build_fixture(
        compiler, source, qualified, qualified_definitions,
    )
    qualified_bytes: bytes = qualified.read_bytes()
    qualified.unlink()
    if (
            qualified_arguments != build_fixture(compiler, source, qualified, qualified_definitions)
            or qualified.read_bytes() != qualified_bytes
    ):
        raise RuntimeError("QUALIFIED PE32 fixture build is not reproducible")
    else:
        write_manifest(
            root,
            compiler,
            normal_arguments,
            null_arguments,
            qualified_arguments,
        )


if __name__ == "__main__":
    main()