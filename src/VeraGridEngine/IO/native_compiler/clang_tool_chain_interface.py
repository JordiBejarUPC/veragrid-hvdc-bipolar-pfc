# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from importlib import metadata
from pathlib import Path
import subprocess

import clang_tool_chain

from VeraGridEngine.enumerations import NativeCompilerFramework
from VeraGridEngine.IO.native_compiler.compiler_interface import (
    NativeCompilerSelection,
    NativeCompilerToolset,
    _native_host_contract,
    _trusted_tool_paths,
)


def _resolve_package_macos_sdk() -> Path:
    """Resolve the native SDK selected by Apple's package-independent tool.

    :return: Canonical native macOS SDK directory.
    """

    sdk_result: subprocess.CompletedProcess[str] = subprocess.run(
        ("/usr/bin/xcrun", "--sdk", "macosx", "--show-sdk-path"),
        check=False,
        capture_output=True,
        text=True,
    )
    if sdk_result.returncode == 0 and len(sdk_result.stdout.strip()) > 0:
        sdk_path: Path = Path(sdk_result.stdout.strip())
        if sdk_path.is_absolute():
            resolved_sdk_path: Path = sdk_path.resolve(strict=True)
            if resolved_sdk_path.is_dir():
                return resolved_sdk_path
            else:
                raise FileNotFoundError("The macOS SDK reported by xcrun is unavailable")
        else:
            raise FileNotFoundError("The macOS SDK reported by xcrun is unavailable")
    else:
        raise RuntimeError("A native macOS SDK is required for native compilation")


def resolve_clang_tool_chain_toolset(selection: NativeCompilerSelection) -> NativeCompilerToolset:
    """Resolve the mandatory package through its public top-level API.

    :param selection: Explicit package-provider selection without local roots.
    :return: Authenticated native compiler toolset.
    """

    if selection.framework == NativeCompilerFramework.CLANG_TOOL_CHAIN:
        pass
    else:
        raise ValueError("The clang-tool-chain adapter received another provider")
    if selection.binary_root is None and selection.support_root is None and selection.sdk_root is None:
        pass
    else:
        raise ValueError("clang-tool-chain owns its roots; explicit roots belong to LOCAL_LLVM")
    package_platform, package_arch, target_triple, library_suffix, linker_name = _native_host_contract()
    binary_root: Path = Path(clang_tool_chain.get_platform_binary_dir())
    if package_platform == "win":
        tool_names: tuple[str, ...] = ("clang.exe", linker_name, "llvm-nm.exe", "llvm-objdump.exe")
        support_root: Path | None = binary_root.parent.resolve(strict=True)
        sdk_root: Path | None = None
    else:
        tool_names = ("clang", linker_name, "llvm-nm", "llvm-objdump")
        support_root = None
        if package_platform == "darwin":
            sdk_root = _resolve_package_macos_sdk()
        else:
            sdk_root = None
    tools, tool_hashes = _trusted_tool_paths(binary_root, tool_names)
    if package_platform == "darwin":
        target_result: subprocess.CompletedProcess[str] = subprocess.run(
            (str(tools[0]), "-dumpmachine"),
            check=False,
            capture_output=True,
            text=True,
        )
        observed_target: str = target_result.stdout.strip()
        valid_target: bool = bool(
            target_result.returncode == 0
            and observed_target.startswith(package_arch + "-apple-darwin")
        )
        if valid_target:
            target_triple = observed_target
        else:
            raise RuntimeError("The package-managed Clang reported an invalid native macOS target")
    else:
        pass
    compiler_prefix_arguments: list[str] = [
        "--target=" + target_triple,
        "--ld-path=" + str(tools[1]),
    ]
    if package_platform == "win" and support_root is not None:
        compiler_prefix_arguments.extend(("--sysroot=" + str(support_root), "-rtlib=compiler-rt"))
    else:
        if package_platform == "darwin" and sdk_root is not None:
            compiler_prefix_arguments.extend(("-isysroot", str(sdk_root)))
        else:
            pass
    return NativeCompilerToolset(
        framework=selection.framework,
        provider_version=metadata.version("clang-tool-chain"),
        binary_root=binary_root.resolve(strict=True),
        support_root=support_root,
        sdk_root=sdk_root,
        compiler_path=tools[0],
        linker_path=tools[1],
        nm_path=tools[2],
        objdump_path=tools[3],
        package_platform=package_platform,
        package_arch=package_arch,
        target_triple=target_triple,
        library_suffix=library_suffix,
        compiler_prefix_arguments=tuple(compiler_prefix_arguments),
        tool_hashes=tool_hashes,
    )
