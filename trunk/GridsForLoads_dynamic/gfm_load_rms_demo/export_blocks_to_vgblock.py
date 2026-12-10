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
from VeraGridEngine.IO.veragrid.user_symbolic_block_io import export_user_symbolic_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_block_across_factories
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.gfm_load_rms_demo import (
    DemoCase,
    build_case,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.external_grid import (
    BreakerRmsModel,
    get_grid_breaker_rms,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import build_rms_pll
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.gfm_load import (
    get_complete_gfm_load_rms,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.res_converter import (
    get_complete_res_rms,
)


class RmsBlockExportRoot:
    """Describe one complete RMS device hierarchy to export."""

    __slots__ = (
        "block",
        "complete_comment",
        "component_comments_by_uid",
        "device_name",
        "device_type",
        "model_name",
        "omitted_component_uids",
    )

    def __init__(
            self,
            block: Block,
            complete_comment: str,
            component_comments_by_uid: dict[int, str],
            device_name: str,
            device_type: DeviceType,
            model_name: str,
            omitted_component_uids: set[int],
    ) -> None:
        """Initialize one RMS device export root.

        :param block: Complete RMS model assigned to the physical device.
        :param complete_comment: Functional description stored on the complete device archive.
        :param component_comments_by_uid: Functional descriptions indexed by component UID.
        :param device_name: Physical-device name used in generated file names.
        :param device_type: Device family stored on the complete template.
        :param model_name: Explicit reusable-model name shown in the Dynamic Library.
        :param omitted_component_uids: Library or shared subtrees omitted from device-specific exports.
        :return: None.
        """
        self.block: Block = block
        self.complete_comment: str = complete_comment
        self.component_comments_by_uid: dict[int, str] = component_comments_by_uid
        self.device_name: str = device_name
        self.device_type: DeviceType = device_type
        self.model_name: str = model_name
        self.omitted_component_uids: set[int] = omitted_component_uids


class RmsSharedComponentExport:
    """Describe one reusable RMS component shared by several device hierarchies."""

    __slots__ = (
        "archive_name",
        "block",
        "comment",
        "model_name",
    )

    def __init__(
            self,
            archive_name: str,
            block: Block,
            comment: str,
            model_name: str,
    ) -> None:
        """Initialize one shared component export.

        :param archive_name: Stable archive file name including the ``.vgblock`` suffix.
        :param block: Generic reusable block to export.
        :param comment: Functional description stored with the reusable template.
        :param model_name: Human-readable model name shown in the Dynamic Library.
        :return: None.
        """
        self.archive_name: str = archive_name
        self.block: Block = block
        self.comment: str = comment
        self.model_name: str = model_name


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


def collect_export_roots(
        case: DemoCase,
        export_var_factory: VarFactory,
) -> tuple[list[RmsBlockExportRoot], list[RmsSharedComponentExport]]:
    """Collect only the GridForLoads-specific complete RMS device models.

    Standard buses, the feeder, the external-grid Thevenin impedance line, the
    constant-impedance disturbance load and the ideal voltage source are
    supplied by the VeraGrid Dynamic Library and are intentionally omitted.
    Only complete GridForLoads-specific devices remain, including the S0
    breaker switch.

    The export hierarchies are rebuilt in an isolated variable factory before
    circuit-level terminal and cross-device substitutions are applied. This
    preserves unambiguous reusable port names such as ``gfl_vm`` and
    ``grid_pll_vm`` instead of serializing two unrelated ports both named
    ``Vm``.

    :param case: Fully assembled but unsimulated RMS demonstration used for physical-device metadata.
    :param export_var_factory: Isolated factory owning the reusable hierarchies.
    :return: Ordered device roots and shared reusable component exports.
    """
    roots: list[RmsBlockExportRoot] = list()
    res_template: RmsModelTemplate = get_complete_res_rms(
        vfactory=export_var_factory,
    ).template
    load_template: RmsModelTemplate = get_complete_gfm_load_rms(
        vfactory=export_var_factory,
    ).template
    # The switch is purely resistive and independent of the Thevenin line, so
    # the export uses the same default parameters as the case script.
    breaker_model: BreakerRmsModel = get_grid_breaker_rms(
        vfactory=export_var_factory,
    )
    breaker_template: RmsModelTemplate = breaker_model.template
    breaker_library_block_uids: set[int] = set()
    library_block: Block
    for library_block in breaker_model.library_blocks:
        breaker_library_block_uids.add(library_block.uid)

    # Component comments start with functional information because the Dynamic
    # Library shows this field in a narrow column. Parent and hierarchy context
    # is appended later by the recursive exporter.
    res_children: list[Block] = list(res_template.block.children)
    res_component_comments: dict[int, str] = dict({
        res_children[0].uid: (
            "Balanced positive-sequence dq electrical plant of the aggregated RES. "
            "It combines the two proportional EMT reactor sections, reconstructs "
            "the filter midpoint voltage and calculates terminal P, Q and dq current. "
            "Outputs th0, ed0 and eq0 publish the initial operating point read by the "
            "oscillator and the current controller; the ini parameters copy the virtual admittance."
        ),
        res_children[1].uid: (
            "Synchronous-reference-frame PLL that measures the reconstructed RES "
            "filter-midpoint voltage and estimates its electrical angle and frequency."
        ),
        res_children[2].uid: (
            "Internal grid-forming RES oscillator that supplies the nominal 50 Hz "
            "angle and angular-frequency reference before the converter changes to GFL mode. "
            "Its only input is the plant th0 output, read once to initialize the angle."
        ),
        res_children[3].uid: (
            "Dynamic dq virtual admittance that converts midpoint-voltage error into "
            "the RES grid-forming current reference while retaining the EMT R-X dynamics."
        ),
        res_children[4].uid: (
            "Bumpless RES transition between GFM and GFL operation. It rate-limits the "
            "mode weights and preserves phase and current continuity while blending references."
        ),
        res_children[5].uid: (
            "Circular q-priority RES current limiter. It preserves the requested q-axis "
            "current first and assigns the remaining current capacity to the d axis."
        ),
        res_children[6].uid: (
            "Two-axis RES current PI controller with rotating-frame cross-coupling "
            "compensation. It converts limited dq current references into converter voltage commands. "
            "Its last two inputs are the plant ed0 and eq0 outputs, used only for initialization."
        ),
    })

    load_children: list[Block] = list(load_template.block.children)
    load_component_comments: dict[int, str] = dict({
        load_children[0].uid: (
            "Balanced dq electrical and DC-link plant of the grid-forming load. It retains "
            "both AC reactor sections, the internal measurement node, converter currents, "
            "terminal P-Q and DC-link energy dynamics. Outputs th0, ed0 and eq0 publish the "
            "initial operating point read by the LAGFM and the current controller; the ini "
            "parameters copy the virtual admittance."
        ),
        load_children[1].uid: (
            "Grid-forming-load DC demand controller. It ramps the requested load power, "
            "applies squared-DC-voltage feedback and converts the result into DC load current."
        ),
        load_children[2].uid: (
            "Synchronous-reference-frame PLL measuring the GFM-load terminal voltage. "
            "Its angle and frequency are used by the grid synchronizer."
        ),
        load_children[3].uid: (
            "Synchronous-reference-frame PLL measuring the remote external-grid source. "
            "It provides the grid-side angle and frequency used for synchronization."
        ),
        load_children[4].uid: (
            "External-grid synchronizer for the GFM load. It compares grid and load PLLs, "
            "applies phase/frequency tolerances and qualification time, latches breaker close "
            "and generates the temporary frequency adjustment."
        ),
        load_children[5].uid: (
            "Load-Altering Grid-Forming Mechanism (LAGFM). It converts DC-link energy and "
            "AC/DC power imbalance into the load's internal angle and frequency. "
            "Its last input is the plant th0 output, read once to initialize the angle."
        ),
        load_children[6].uid: (
            "Minimal two-state dq realization of the validated GFM-load virtual admittance. "
            "It converts internal-voltage error into converter current references."
        ),
        load_children[7].uid: (
            "Circular q-priority current limiter for the GFM load, preserving the original "
            "EMT controller's physical axis priority and total-current limit."
        ),
        load_children[8].uid: (
            "Continuous dq current PI for the GFM load with voltage feed-forward and "
            "rotating-frame decoupling. It produces converter d- and q-axis voltage commands. "
            "Its last two inputs are the plant ed0 and eq0 outputs, used only for initialization."
        ),
    })

    breaker_children: list[Block] = list(breaker_template.block.children)
    breaker_component_comments: dict[int, str] = dict({
        breaker_children[0].uid: (
            "Signal-controlled positive-sequence RMS breaker switch. Open, it is a 1e-8 pu "
            "snubber conductance; closed, it is ideal (equal terminal phasors). Its engagement "
            "input ramps a purely resistive series element, (1 - e) / (e brk_g_close), down to "
            "zero, like a pre-insertion resistor. It is independent of the Thevenin line. "
            "It calculates P and Q at both terminals."
        ),
    })

    # All three measurement locations use the same SRF-PLL equations and
    # parameters. Export one generic definition and omit the three role-named
    # instances from their device-specific component lists. Users instantiate
    # this shared model once per independent measurement location.
    shared_pll: Block = build_rms_pll(
        vfactory=export_var_factory,
        name="RMS PLL",
        symbol_prefix="pll",
    )
    shared_components: list[RmsSharedComponentExport] = list([
        RmsSharedComponentExport(
            archive_name="00_rms_pll__shared_gridforloads_component.vgblock",
            block=shared_pll,
            comment=(
                "Reusable synchronous-reference-frame PLL for the GridForLoads RMS model. "
                "It converts phasor voltage magnitude and angle into an independently "
                "estimated electrical angle and angular frequency. Instantiate it for the "
                "RES filter midpoint, GFM-load terminal and external-grid source measurements."
            ),
            model_name="RMS PLL",
        ),
    ])

    res_omitted_component_uids: set[int] = set((res_children[1].uid,))
    load_omitted_component_uids: set[int] = set((
        load_children[2].uid,
        load_children[3].uid,
    ))
    roots.append(RmsBlockExportRoot(
        block=res_template.block,
        complete_comment=(
            "Complete positive-sequence RMS model of the aggregated RES converter, including "
            "its electrical plant, midpoint PLL, GFM oscillator, virtual admittance, GFM/GFL "
            "transition, q-priority current limiter and current PI controller."
        ),
        component_comments_by_uid=res_component_comments,
        device_name=case.res_device.name,
        device_type=case.res_device.device_type,
        model_name=res_template.name,
        omitted_component_uids=res_omitted_component_uids,
    ))
    roots.append(RmsBlockExportRoot(
        block=load_template.block,
        complete_comment=(
            "Complete RMS envelope of the GridForLoads grid-forming load, retaining the AC/DC "
            "plant, demand controller, terminal and grid PLLs, synchronizer, LAGFM energy-to-"
            "frequency law, virtual admittance, current limiter and current PI controller."
        ),
        component_comments_by_uid=load_component_comments,
        device_name=case.load_device.name,
        device_type=case.load_device.device_type,
        model_name=load_template.name,
        omitted_component_uids=load_omitted_component_uids,
    ))
    roots.append(RmsBlockExportRoot(
        block=breaker_template.block,
        complete_comment=(
            "Signal-controlled fixed-dimension RMS model of the S0 synchronization breaker "
            "(SwitchDevice) between the external-grid Thevenin line and the island PCC. It "
            "combines the breaker switch with the official rate-limited engagement used after "
            "synchronization qualification. The 0.01+j0.10 pu impedance is a separate Line "
            "using the standard RMS line template."
        ),
        component_comments_by_uid=breaker_component_comments,
        device_name=case.breaker_device.name,
        device_type=case.breaker_device.device_type,
        model_name=breaker_template.name,
        omitted_component_uids=breaker_library_block_uids,
    ))
    return roots, shared_components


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
        if child_block.uid in root.omitted_component_uids:
            pass
        else:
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
                component_function_comment: str | None = root.component_comments_by_uid.get(
                    child_block.uid,
                    None,
                )
                if component_function_comment is None:
                    raise ValueError(
                        f"RMS component '{child_model_name}' has no functional export comment"
                    )
                else:
                    pass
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
                        f"{component_function_comment} "
                        f"Used by '{root.device_name}'. "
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
        shared_components: list[RmsSharedComponentExport],
        source_var_factory: VarFactory,
        output_directory: Path,
) -> tuple[int, int]:
    """Export every complete RMS device and its custom component hierarchy.

    :param roots: GridForLoads-specific RMS device roots.
    :param shared_components: Generic components instantiated by more than one device role.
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

    # Shared definitions are exported once before the device-specific trees.
    # Their file names begin with 00 so they remain easy to find in the GUI
    # construction workflow without pretending to belong to one device.
    shared_component: RmsSharedComponentExport
    for shared_component in shared_components:
        export_one_block(
            block=shared_component.block,
            model_name=shared_component.model_name,
            model_comment=shared_component.comment,
            device_type=DeviceType.NoDevice,
            source_var_factory=source_var_factory,
            archive_path=component_directory / shared_component.archive_name,
        )
        component_count += 1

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
            model_comment=root.complete_comment,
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

    return device_count, component_count


def main() -> int:
    """Build the unsimulated RMS demo and export all custom block levels.

    :return: Zero after the RMS archives are generated.
    """
    case: DemoCase = build_case()
    export_var_factory: VarFactory = VarFactory()
    roots: list[RmsBlockExportRoot]
    shared_components: list[RmsSharedComponentExport]
    roots, shared_components = collect_export_roots(
        case=case,
        export_var_factory=export_var_factory,
    )
    output_directory: Path = Path(__file__).resolve().parent / "vgblock_exports_rms"
    remove_existing_archives(output_directory=output_directory)
    device_count: int
    component_count: int
    device_count, component_count = export_rms_hierarchies(
        roots=roots,
        shared_components=shared_components,
        source_var_factory=export_var_factory,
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
