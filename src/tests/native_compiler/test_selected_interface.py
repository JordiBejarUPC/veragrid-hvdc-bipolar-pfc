from pathlib import Path

import pytest

from VeraGridEngine.enumerations import NativeCompilerFramework
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.selected_interface import resolve_native_compiler_toolset


def _package_selection() -> NativeCompilerSelection:
    """Create the stable default package selection.

    :return: Explicit clang-tool-chain selection.
    """

    return NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)


def _local_selection_from_package() -> NativeCompilerSelection:
    """Expose installed package roots as an explicit local LLVM selection.

    :return: LOCAL_LLVM selection with every host-required root.
    """

    package_toolset: NativeCompilerToolset = resolve_native_compiler_toolset(_package_selection())
    return NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=package_toolset.binary_root,
        support_root=package_toolset.support_root,
        sdk_root=package_toolset.sdk_root,
    )


def test_local_llvm_requires_absolute_binary_root() -> None:
    """Reject a local provider selection whose binary root is relative."""

    selection: NativeCompilerSelection = NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=Path("llvm-bin"),
    )
    with pytest.raises(ValueError, match="absolute"):
        resolve_native_compiler_toolset(selection)


def test_local_llvm_rejects_incomplete_tool_root(tmp_path: Path) -> None:
    """Reject an explicit root that does not contain the complete toolset."""

    selection: NativeCompilerSelection = NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=tmp_path,
    )
    with pytest.raises(FileNotFoundError, match="required native compiler tool"):
        resolve_native_compiler_toolset(selection)


def test_explicit_provider_failure_does_not_fallback(tmp_path: Path) -> None:
    """Keep a failed LOCAL_LLVM selection from falling back to the package."""

    selection: NativeCompilerSelection = NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=tmp_path,
    )
    with pytest.raises(FileNotFoundError):
        resolve_native_compiler_toolset(selection)
    package_toolset: NativeCompilerToolset = resolve_native_compiler_toolset(_package_selection())
    assert package_toolset.framework == NativeCompilerFramework.CLANG_TOOL_CHAIN


def test_local_llvm_resolves_explicit_toolset() -> None:
    """Resolve and authenticate an explicitly rooted local LLVM toolset."""

    toolset: NativeCompilerToolset = resolve_native_compiler_toolset(_local_selection_from_package())
    assert toolset.framework == NativeCompilerFramework.LOCAL_LLVM
    assert toolset.compiler_path.is_file()
    assert len(toolset.tool_hashes) == 4
    toolset.assert_unchanged()


def test_clang_tool_chain_resolves_complete_toolset() -> None:
    """Resolve and authenticate the mandatory package-backed toolset."""

    toolset: NativeCompilerToolset = resolve_native_compiler_toolset(_package_selection())
    assert toolset.framework == NativeCompilerFramework.CLANG_TOOL_CHAIN
    assert toolset.compiler_path.is_file()
    assert toolset.linker_path.is_file()
    assert toolset.nm_path.is_file()
    assert toolset.objdump_path.is_file()
    toolset.assert_unchanged()
