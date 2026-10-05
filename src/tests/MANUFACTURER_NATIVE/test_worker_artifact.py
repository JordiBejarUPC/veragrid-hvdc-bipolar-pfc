# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from VeraGridEngine.enumerations import IeeeCigreDllPlatform, NativeCompilerFramework
from VeraGridEngine.IO.manufacturer_native.worker_artifact import (
    ManufacturerNativeWorkerPreparation,
    _host_platform,
    _worker_sources,
    prepare_manufacturer_native_runtime,
    resolve_manufacturer_native_worker,
    verify_manufacturer_native_worker,
)
from VeraGridEngine.IO.native_compiler.compiler_interface import NativeCompilerSelection, NativeCompilerToolset
from VeraGridEngine.IO.native_compiler.selected_interface import resolve_native_compiler_toolset


@pytest.fixture
def _supported_worker_host() -> IeeeCigreDllPlatform:
    """Admit worker runtime tests through the existing host selector.

    :return: Supported host platform, or a pytest skip for an unsupported host.
    """
    try:
        platform: IeeeCigreDllPlatform = _host_platform()
    except RuntimeError as error:
        pytest.skip(str(error))
    else:
        return platform


def test_worker_source_package_is_complete_and_source_only() -> None:
    """Require every reviewed C unit and exclude compiled artifacts.

    :return: None.
    """
    sources: tuple[Path, ...] = _worker_sources()
    names: set[str] = {source.name for source in sources}
    expected_names: set[str] = {
        "worker.c",
        "platform_windows.c",
        "platform_linux.c",
        "adapter_ieee_cigre_v1_1.c",
        "adapter_ieee_cigre_v1_0.c",
        "adapter_iec_ese.c",
        "platform.h",
        "platform_hash.c",
        "protocol.h",
        "protocol.c",
        "adapter_ieee_cigre_v1_1.h",
        "adapter_common.h",
        "adapter_ieee_cigre_v1_0.h",
        "adapter_iec_ese.h",
    }

    assert names == expected_names
    source: Path
    for source in sources:
        assert source.is_file()
        assert not source.is_symlink()
        assert source.suffix in (".c", ".h")
        assert "SPDX-License-Identifier: MPL-2.0" in source.read_text(encoding="utf-8")


@pytest.mark.usefixtures("_supported_worker_host")
def test_prepare_then_resolve_reuses_verified_content_cache() -> None:
    """Prepare explicitly once and resolve the identical artifact without compilation.

    :return: None.
    """
    first = prepare_manufacturer_native_runtime(timeout_seconds=60.0)
    second = prepare_manufacturer_native_runtime(timeout_seconds=60.0)
    resolved = resolve_manufacturer_native_worker()

    assert first.artifact.cache_key == second.artifact.cache_key
    assert second.compiled is False
    assert resolved.cache_key == first.artifact.cache_key
    assert resolved.content_sha256 == first.artifact.content_sha256
    assert resolved.executable_path == first.artifact.executable_path


@pytest.mark.usefixtures("_supported_worker_host")
def test_worker_verification_rejects_changed_executable(tmp_path: Path) -> None:
    """Reject cached worker bytes that differ from the immutable manifest.

    :param tmp_path: Private pytest directory used for the tampered copy.
    :return: None.
    """
    prepared = prepare_manufacturer_native_runtime(timeout_seconds=60.0)
    source_manifest: Path = prepared.artifact.executable_path.parent / "manifest.json"
    copied_executable: Path = tmp_path / prepared.artifact.executable_path.name
    copied_manifest: Path = tmp_path / "manifest.json"
    shutil.copyfile(prepared.artifact.executable_path, copied_executable)
    shutil.copyfile(source_manifest, copied_manifest)
    with copied_executable.open("ab") as stream:
        stream.write(b"tampered")

    manifest: object = json.loads(copied_manifest.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    with pytest.raises(RuntimeError, match="manifest identity differs"):
        verify_manufacturer_native_worker(
            executable_path=copied_executable,
            manifest_path=copied_manifest,
            expected_platform=prepared.artifact.platform,
            expected_cache_key=prepared.artifact.cache_key,
        )


@pytest.mark.usefixtures("_supported_worker_host")
def test_worker_artifact_uses_local_llvm() -> None:
    """Build and resolve the worker with an explicit LOCAL_LLVM provider."""

    package_toolset: NativeCompilerToolset = resolve_native_compiler_toolset(
        NativeCompilerSelection(NativeCompilerFramework.CLANG_TOOL_CHAIN)
    )
    local_selection: NativeCompilerSelection = NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=package_toolset.binary_root,
        support_root=package_toolset.support_root,
        sdk_root=package_toolset.sdk_root,
    )
    prepared: ManufacturerNativeWorkerPreparation = prepare_manufacturer_native_runtime(
        selection=local_selection
    )
    resolved = resolve_manufacturer_native_worker(selection=local_selection)
    manifest_raw: object = json.loads(
        (prepared.artifact.executable_path.parent / "manifest.json").read_text(encoding="utf-8")
    )
    assert isinstance(manifest_raw, dict)
    assert manifest_raw.get("compiler_framework", None) == NativeCompilerFramework.LOCAL_LLVM.value
    assert resolved.cache_key == prepared.artifact.cache_key


@pytest.mark.usefixtures("_supported_worker_host")
def test_worker_cache_identity_separates_compiler_providers() -> None:
    """Give package and local providers distinct content-addressed cache keys."""

    package_selection: NativeCompilerSelection = NativeCompilerSelection(
        NativeCompilerFramework.CLANG_TOOL_CHAIN
    )
    package_toolset: NativeCompilerToolset = resolve_native_compiler_toolset(package_selection)
    local_selection: NativeCompilerSelection = NativeCompilerSelection(
        framework=NativeCompilerFramework.LOCAL_LLVM,
        binary_root=package_toolset.binary_root,
        support_root=package_toolset.support_root,
        sdk_root=package_toolset.sdk_root,
    )
    package_preparation: ManufacturerNativeWorkerPreparation = prepare_manufacturer_native_runtime(
        selection=package_selection
    )
    local_preparation: ManufacturerNativeWorkerPreparation = prepare_manufacturer_native_runtime(
        selection=local_selection
    )
    assert package_preparation.artifact.cache_key != local_preparation.artifact.cache_key


@pytest.mark.usefixtures("_supported_worker_host")
def test_worker_artifact_rebuilds_legacy_manifest_schema() -> None:
    """Replace a legacy host-cache manifest instead of trusting or migrating it."""

    package_selection: NativeCompilerSelection = NativeCompilerSelection(
        NativeCompilerFramework.CLANG_TOOL_CHAIN
    )
    initial: ManufacturerNativeWorkerPreparation = prepare_manufacturer_native_runtime(
        selection=package_selection
    )
    manifest_path: Path = initial.artifact.executable_path.parent / "manifest.json"
    manifest_raw: object = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(manifest_raw, dict)
    manifest_raw["schema"] = 1
    manifest_path.write_text(
        json.dumps(manifest_raw, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    rebuilt: ManufacturerNativeWorkerPreparation = prepare_manufacturer_native_runtime(
        selection=package_selection
    )
    rebuilt_manifest_raw: object = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert rebuilt.compiled is True
    assert isinstance(rebuilt_manifest_raw, dict)
    assert rebuilt_manifest_raw.get("schema", None) == 2
