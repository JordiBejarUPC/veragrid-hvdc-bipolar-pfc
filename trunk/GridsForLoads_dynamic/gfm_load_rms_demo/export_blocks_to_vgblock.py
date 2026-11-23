# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Export every GridForLoads-specific RMS block level as ``.vgblock``."""

from __future__ import annotations

from pathlib import Path
import re

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType
from VeraGridEngine.IO.veragrid import export_user_symbolic_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_block_across_factories
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.gfm_load_rms_demo import (
    DemoCase,
    build_case,
)


class RmsBlockExportRoot:
    """Describe one complete RMS device hierarchy to export."""

    __slots__ = (
        "block",
        "device_name",
        "device_type",
        "model_name",
    )

    def __init__(
            self,
            block: Block,
            device_name: str,
            device_type: DeviceType,
            model_name: str,
    ) -> None:
        """Initialize one RMS device export root.

        :param block: Complete RMS model assigned to the physical device.
        :param device_name: Physical-device name used in generated file names.
        :param device_type: Device family stored on the complete template.
        :param model_name: Explicit reusable-model name shown in the Dynamic Library.
        :return: None.
        """
        self.block: Block = block
        self.device_name: str = device_name
        self.device_type: DeviceType = device_type
        self.model_name: str = model_name


class RmsStandaloneComponent:
    """Describe one custom non-device block used beside an official model."""

    __slots__ = (
        "block",
        "model_name",
        "owner_name",
    )

    def __init__(self, block: Block, model_name: str, owner_name: str) -> None:
        """Initialize one standalone RMS component export.

        :param block: Custom non-device block to package independently.
        :param model_name: Explicit reusable-model name shown in the Dynamic Library.
        :param owner_name: Physical-device context used in the generated file name.
        :return: None.
        """
        self.block: Block = block
        self.model_name: str = model_name
        self.owner_name: str = owner_name


def make_file_token(value: str) -> str:
    """Convert a readable RMS block name into one stable file-name token.

    :param value: Device or block name.
    :return: Lower-case ASCII token.
    :raises ValueError: If the supplied display name is empty.
    """
    token: str = re.sub(pattern=r"[^A-Za-z0-9]+", repl="_", string=value).strip("_").lower()
    if len(token) > 0:
        return token
    else:
        raise ValueError("RMS export names must not be empty")


def collect_export_roots(case: DemoCase) -> list[RmsBlockExportRoot]:
    """Collect only the GridForLoads-specific complete RMS device models.

    Standard buses, the feeder, the voltage-dependent resistor and the ideal
    voltage source are supplied by the VeraGrid Dynamic Library and are
    intentionally omitted. Only complete GridForLoads-specific devices remain.

    :param case: Fully assembled but unsimulated RMS demonstration.
    :return: Ordered RMS device export roots.
    """
    roots: list[RmsBlockExportRoot] = list()
    roots.append(RmsBlockExportRoot(
        block=case.res_model.template.block,
        device_name=case.res_device.name,
        device_type=case.res_device.device_type,
        model_name=case.res_model.template.name,
    ))
    roots.append(RmsBlockExportRoot(
        block=case.load_model.template.block,
        device_name=case.load_device.name,
        device_type=case.load_device.device_type,
        model_name=case.load_model.template.name,
    ))
    roots.append(RmsBlockExportRoot(
        block=case.breaker_model.template.block,
        device_name=case.breaker_device.name,
        device_type=case.breaker_device.device_type,
        model_name=case.breaker_model.template.name,
    ))
    return roots


def collect_standalone_components(case: DemoCase) -> list[RmsStandaloneComponent]:
    """Collect custom controls that accompany official Dynamic Library blocks.

    The external generator uses VeraGrid's official RMS ideal-voltage-source
    model. Only its GridForLoads measurement PLL is portable user content.

    :param case: Fully assembled but unsimulated RMS demonstration.
    :return: Ordered standalone non-device component exports.
    :raises ValueError: If the external-source hierarchy no longer matches its declared contract.
    """
    external_grid_block: Block = case.external_grid_model.template.block
    if len(external_grid_block.children) == 2:
        pass
    else:
        raise ValueError(
            "External-grid RMS composite must contain the official source equations and one PLL"
        )

    external_grid_pll: Block = external_grid_block.children[1]
    expected_pll_name: str = "External-grid RMS PLL"
    if external_grid_pll.name == expected_pll_name:
        pass
    else:
        raise ValueError(
            f"Expected external-grid PLL '{expected_pll_name}', found '{external_grid_pll.name}'"
        )

    return list([
        RmsStandaloneComponent(
            block=external_grid_pll,
            model_name=expected_pll_name,
            owner_name="External ideal voltage source",
        ),
    ])


def export_one_block(
        block: Block,
        model_name: str,
        model_comment: str,
        device_type: DeviceType,
        source_var_factory: VarFactory,
        archive_path: Path,
) -> None:
    """Export one RMS block with explicit reusable-template metadata.

    :param block: RMS block stored as the archive root.
    :param model_name: Human-readable model name.
    :param model_comment: Hierarchy description stored with the template.
    :param device_type: Physical root type or ``NoDevice`` for a component.
    :param source_var_factory: Factory owning the source block.
    :param archive_path: Destination ``.vgblock`` path.
    :return: None.
    :raises ValueError: If the reusable model name is empty.
    """
    if len(model_name.strip()) > 0:
        pass
    else:
        raise ValueError("RMS reusable model names must not be empty")

    # Work on an isolated graph so correcting an empty display name cannot
    # mutate the assembled demonstration model or any of its shared signals.
    export_var_factory: VarFactory = VarFactory()
    export_block: Block = duplicate_block_across_factories(
        block=block,
        source_var_factory=source_var_factory,
        target_var_factory=export_var_factory,
        copy_diagram=True,
    )
    export_block.name = model_name

    template: RmsModelTemplate = RmsModelTemplate(name=model_name)
    template.comment = model_comment
    template.tpe = device_type
    template.block = export_block
    template.is_user_defined = True
    export_user_symbolic_template(
        file_name=str(archive_path),
        template=template,
        source_var_factory=export_var_factory,
    )
    return None


def remove_existing_archives(output_directory: Path) -> None:
    """Remove stale generated archives before applying the current naming scheme.

    Only ``.vgblock`` files below the dedicated RMS export directory are
    removed. Documentation and any other files are preserved.

    :param output_directory: Dedicated generated RMS export directory.
    :return: None.
    """
    if output_directory.exists():
        archive_path: Path
        for archive_path in output_directory.rglob("*.vgblock"):
            if archive_path.is_file():
                archive_path.unlink()
            else:
                pass
    else:
        pass
    return None


def export_component_descendants(
        parent_block: Block,
        root: RmsBlockExportRoot,
        hierarchy_tokens: list[str],
        source_var_factory: VarFactory,
        component_directory: Path,
        visited_block_uids: set[int],
) -> int:
    """Recursively export all non-library RMS children as non-device models.

    :param parent_block: Parent whose children are visited next.
    :param root: Complete device hierarchy being traversed.
    :param hierarchy_tokens: Indexed structural path to ``parent_block``.
    :param source_var_factory: Factory owning the RMS hierarchy.
    :param component_directory: Destination for non-device archives.
    :param visited_block_uids: Per-root recursion guard.
    :return: Number of component archives generated.
    """
    exported_count: int = 0
    child_index: int
    child_block: Block
    for child_index, child_block in enumerate(parent_block.children, start=1):
        if child_block.uid in visited_block_uids:
            pass
        else:
            visited_block_uids.add(child_block.uid)
            if len(child_block.name.strip()) > 0:
                child_model_name: str = child_block.name
            else:
                raise ValueError(
                    f"RMS component {child_index} below '{root.model_name}' has no explicit name"
                )
            child_token: str = f"{child_index:02d}_{make_file_token(child_block.name)}"
            child_hierarchy_tokens: list[str] = list(hierarchy_tokens)
            child_hierarchy_tokens.append(child_token)
            hierarchy_file_token: str = "__".join(child_hierarchy_tokens)
            root_context_token: str = (
                make_file_token(root.model_name)
                + "__"
                + make_file_token(root.device_name)
            )
            archive_path: Path = component_directory / (
                hierarchy_file_token + "__" + root_context_token + ".vgblock"
            )
            export_one_block(
                block=child_block,
                model_name=child_model_name,
                model_comment=(
                    f"RMS non-device component from '{root.device_name}'. "
                    f"Hierarchy: {' / '.join(child_hierarchy_tokens)}."
                ),
                device_type=DeviceType.NoDevice,
                source_var_factory=source_var_factory,
                archive_path=archive_path,
            )
            exported_count += 1
            exported_count += export_component_descendants(
                parent_block=child_block,
                root=root,
                hierarchy_tokens=child_hierarchy_tokens,
                source_var_factory=source_var_factory,
                component_directory=component_directory,
                visited_block_uids=visited_block_uids,
            )
    return exported_count


def export_rms_hierarchies(
        roots: list[RmsBlockExportRoot],
        standalone_components: list[RmsStandaloneComponent],
        source_var_factory: VarFactory,
        output_directory: Path,
) -> tuple[int, int]:
    """Export every complete RMS device and its custom component hierarchy.

    :param roots: GridForLoads-specific RMS device roots.
    :param standalone_components: Custom controls used with official library models.
    :param source_var_factory: Factory owning all source blocks.
    :param output_directory: RMS export directory.
    :return: Complete-device count and component count.
    """
    device_directory: Path = output_directory / "device_models"
    component_directory: Path = output_directory / "component_models"
    device_directory.mkdir(parents=True, exist_ok=True)
    component_directory.mkdir(parents=True, exist_ok=True)

    device_count: int = 0
    component_count: int = 0
    root_index: int
    root: RmsBlockExportRoot
    for root_index, root in enumerate(roots, start=1):
        root_file_token: str = (
            f"{root_index:02d}_{make_file_token(root.model_name)}"
            f"__{make_file_token(root.device_name)}"
        )
        export_one_block(
            block=root.block,
            model_name=root.model_name,
            model_comment=(
                f"Complete RMS model for '{root.device_name}' "
                f"({root.device_type.value})."
            ),
            device_type=root.device_type,
            source_var_factory=source_var_factory,
            archive_path=device_directory / (root_file_token + ".vgblock"),
        )
        device_count += 1
        visited_block_uids: set[int] = set((root.block.uid,))
        component_count += export_component_descendants(
            parent_block=root.block,
            root=root,
            hierarchy_tokens=list(),
            source_var_factory=source_var_factory,
            component_directory=component_directory,
            visited_block_uids=visited_block_uids,
        )

    standalone_index: int
    standalone_component: RmsStandaloneComponent
    for standalone_index, standalone_component in enumerate(standalone_components, start=1):
        standalone_file_token: str = (
            f"{standalone_index:02d}_{make_file_token(standalone_component.model_name)}"
            f"__{make_file_token(standalone_component.owner_name)}"
        )
        export_one_block(
            block=standalone_component.block,
            model_name=standalone_component.model_name,
            model_comment=(
                f"RMS non-device component for '{standalone_component.owner_name}'. "
                "Use it beside the official VeraGrid ideal voltage-source model."
            ),
            device_type=DeviceType.NoDevice,
            source_var_factory=source_var_factory,
            archive_path=component_directory / (standalone_file_token + ".vgblock"),
        )
        component_count += 1
    return device_count, component_count


def main() -> int:
    """Build the unsimulated RMS demo and export all custom block levels.

    :return: Zero after the RMS archives are generated.
    """
    case: DemoCase = build_case()
    roots: list[RmsBlockExportRoot] = collect_export_roots(case=case)
    standalone_components: list[RmsStandaloneComponent] = collect_standalone_components(case=case)
    output_directory: Path = Path(__file__).resolve().parent / "vgblock_exports_rms"
    remove_existing_archives(output_directory=output_directory)
    device_count: int
    component_count: int
    device_count, component_count = export_rms_hierarchies(
        roots=roots,
        standalone_components=standalone_components,
        source_var_factory=case.grid.var_factory,
        output_directory=output_directory,
    )
    print(
        f"RMS: exported {device_count} complete device models and "
        f"{component_count} component models to {output_directory}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
