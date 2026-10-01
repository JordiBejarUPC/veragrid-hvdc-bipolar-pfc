# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from VeraGridEngine.enumerations import NativeCompilerFramework
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.local_llvm_interface import resolve_local_llvm_toolset

try:
    from VeraGridEngine.IO.native_compiler.clang_tool_chain_interface import resolve_clang_tool_chain_toolset
except ImportError:
    def resolve_clang_tool_chain_toolset(selection: NativeCompilerSelection) -> NativeCompilerToolset:
        """Report that the selected optional package provider cannot be imported.

        :param selection: Explicit package-provider selection.
        :return: This function never returns a compiler toolset.
        """

        raise RuntimeError(
            "The clang_tool_chain provider is unavailable in this Python environment"
        )


def resolve_native_compiler_toolset(selection: NativeCompilerSelection) -> NativeCompilerToolset:
    """Resolve exactly the selected provider without fallback.

    :param selection: Explicit provider selection.
    :return: Authenticated compiler toolset from that provider only.
    """

    if selection.framework == NativeCompilerFramework.CLANG_TOOL_CHAIN:
        return resolve_clang_tool_chain_toolset(selection)
    else:
        if selection.framework == NativeCompilerFramework.LOCAL_LLVM:
            return resolve_local_llvm_toolset(selection)
        else:
            raise ValueError("Unsupported native compiler provider")
