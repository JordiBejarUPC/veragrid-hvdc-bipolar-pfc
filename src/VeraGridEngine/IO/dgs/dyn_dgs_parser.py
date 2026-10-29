# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Iterator, List, Type, Optional, Tuple, Any, Set

from VeraGridEngine.Templates.Rms.line_rms_template import (
    get_dc_line_rms_template,
    get_ideal_ac_connector_rms_template,
    get_line_rms_template,
)
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.Devices.Branches.dc_line import DcLine
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Branches.series_reactance import SeriesReactance
from VeraGridEngine.Devices.Branches.switch import Switch
from VeraGridEngine.Devices.Branches.transformer import Transformer2W
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Injections.shunt import Shunt

from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
from VeraGridEngine.enumerations import (
    ConverterControlType,
    DeviceType,
    ParamPowerFlowReferenceType,
    VarPowerFlowReferenceType,
)
from VeraGridEngine.Utils.Symbolic.bus_rms_template import (
    initialize_bus_rms,
    promote_dc_bus_voltage_to_capacitive_state,
)
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.IO.dgs.dynamic_models.dgs_elmsym_runtime_adapter import (
    DgsElmSymMachineParameters,
    build_dgs_elmsym_machine_parameters,
    build_dgs_elmsym_rms_runtime_template,
    configure_dgs_elmsym_runtime_template_for_device,
)
from VeraGridEngine.Devices.Parents.dynamic_parent import DynamicDevice
from VeraGridEngine.IO.dgs.dgs_objects import (
    BlkDef,
    BlkDiv,
    BlkFrom,
    BlkGoto,
    BlkMul,
    BlkRef,
    BlkSig,
    BlkSlot,
    BlkSum,
    BlkSwt,
    ChaRef,
    ChaVec,
    ComLdf,
    DgsProperty,
    DGSElement,
    ElmArea,
    ElmAsm,
    ElmBranch,
    ElmComp,
    ElmCoup,
    ElmDsl,
    ElmFeeder,
    ElmGenstat,
    # Alex review required: VSC equipment rows converted into the final MultiCircuit.
    ElmVsc,
    ElmVscmono,
    ElmLne,
    ElmLnesec,
    ElmLod,
    ElmLodlv,
    ElmLodlvp,
    ElmNet,
    ElmPhi,
    ElmScap,
    ElmShnt,
    ElmSind,
    ElmSite,
    ElmSubstat,
    ElmSvs,
    ElmSym,
    ElmTerm,
    ElmTow,
    ElmTr2,
    ElmTr3,
    ElmTr4,
    ElmVac,
    ElmXnet,
    ElmZone,
    ElmZpu,
    General,
    IntFolder,
    IntGrf,
    IntGrfcon,
    IntGrfgroup,
    IntGrfnet,
    IntRef,
    IntTemplate,
    Matrix,
    RelFuse,
    StaCt,
    StaCubic,
    StaSwitch,
    StaImea,
    StaPqmea,
    StaVmea,
    StaVt,
    TypAsmo,
    TypCab,
    TypCabsys,
    TypCon,
    TypCt,
    TypFuse,
    TypGeo,
    TypLne,
    TypLod,
    TypSind,
    TypSwitch,
    TypSym,
    TypTow,
    TypTr2,
    TypTr3,
    TypTr4,
    TypVt,
    _split_dgs_line,
)
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import (DgsDynamicTemplateConversionResult,
                                                                       DgsDynamicParserContractError,
                                                                       _DgsRuntimeAdapterKind,
                                                                       is_dgs_dynamic_block_runtime_assignable,
                                                                       _get_dgs_direct_runtime_adapter_kind,
                                                                       get_dgs_dynamic_host_device_tpe,
                                                                       _find_exact_dgs_dynamic_host_devices,
                                                                       _DgsRmsMeasurementSpec,
                                                                       _collect_native_dgs_rms_measurement_specs,
                                                                       _build_dgs_direct_runtime_template,
                                                                       _build_exact_dgs_elmsym_machine_parameters,
                                                                       _activate_dgs_direct_template)

from VeraGridEngine.IO.dgs.dgs_rms_preparation import (_get_monopolar_vsc_dc_capacitance_pu_seconds,
                                                        _select_ideal_ac_connector_constraint_ids,
                                                       _build_dgs_default_rms_template,
                                                       _bind_dgs_elmsym_reference_frequencies,
                                                       _seed_rms_conduction_status_from_device)

from VeraGridEngine.Utils.Symbolic.block import (
    Block,
    RmsPhysicalMeterKind,
    find_connections,
)
from VeraGridEngine.IO.dgs.dgs_to_blocks import (
    DgsDirectRootBuildResult,
    DgsGraphicalIndexes,
    DgsGraphicTreeResult,
    DgsRootBlockResult,
    DgsSlotSignalDirection,
    DgsStandaloneBlockCatalogEntry,
    DgsStandaloneBlockOccurrence,
    ElmCompInstanceEntry,
    ParsedDgsBlockDefinition,
    UnsupportedDgsExpression,
    build_dgs_graphical_indexes,
    build_dgs_standalone_block_catalog_from_circuit,
    build_direct_root_elmcomp_block,
    build_standalone_blkdef_block,
    build_standalone_blkdef_block_from_parsed_block,
    build_dgs_root_block_from_circuit,
    extract_elmcomp_direct_instances,
    extract_root_slot_graphical_tree_from_circuit,
    get_blkslot_signal_interface,
    get_unique_elmcomp_slot_entries,
    list_dgs_blkref_catalog_occurrences_from_circuit,
    parse_dgs_block_definitions_from_circuit,
)
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate

from VeraGridEngine.enumerations import (
    DeviceType,
    DynamicSimulationMode,
)

def _ref_id(x: str | None) -> str | None:
    """
    Ref id.

    :param x: x parameter.
    :return: Function result.
    """
    if x is None:
        return None
    s = str(x)
    if "\\" in s:
        return s.split("\\")[-1]
    else:
        return s


class DynDgsParser:
    """
    DynDgsParser
    """

    __slots__ = ("dgs_grid",
                 "grid",
                 "dynamic_simulation_mode",
                 "logger",
                 "conversion_result",
                 "external_grid_source_ids",
                 "elm_gen_stat_source_ids",
                 "elm_sym_source_ids",
                 "elm_sym_reference_source_ids",
                 "typeless_elmlod_source_ids")

    def __init__(self,
                 dgs_grid:  DgsCircuit,
                 grid: MultiCircuit,
                 dynamic_simulation_mode: DynamicSimulationMode,
                 logger: Any) -> None:

        """
        Class to orchestrate dgs dynamic parsing
        """
        super().__init__()

        self.dgs_grid: DgsCircuit = dgs_grid
        self.grid: MultiCircuit = grid
        self.dynamic_simulation_mode: DynamicSimulationMode = dynamic_simulation_mode
        self.logger: Any = logger

        self.conversion_result: DgsDynamicTemplateConversionResult | None = None
        self.external_grid_source_ids: Set[str] = set()
        self.elm_gen_stat_source_ids: Set[str] = set()
        self.elm_sym_source_ids: Set[str] = set()
        self.elm_sym_reference_source_ids: Set[str] = set()
        self.typeless_elmlod_source_ids: Set[str] = set()



    def _prepare_dgs_rms_device(
            self,
            device: DynamicDevice,
            ideal_ac_connector_constraint_ids)-> None:
        """
        Preserve or prepare the RMS model of one DGS physical device.
        :param device: Physical device to inspect.
        :return: None.
        """
        if device.rms_model.empty():
            template: RmsModelTemplate | None = _build_dgs_default_rms_template(
                circuit=self.grid,
                device=device,
                external_grid_source_ids=self.external_grid_source_ids,
                elmgenstat_source_ids=self.elm_gen_stat_source_ids,
                elmsym_source_ids=self.elm_sym_source_ids,
                typeless_elmlod_source_ids=self.typeless_elmlod_source_ids,
                ideal_ac_connector_constraint_ids=ideal_ac_connector_constraint_ids,
            )
            if template is None:

                self.logger.add_warning(
                    msg="DGS device has no standard RMS shell",
                    device=device.name,
                    device_class=device.device_type.value,
                )
            else:
                try:
                    # The regular template setter duplicates and connects the model
                    # through the same path used by VeraGrid's Dynamic Editor.
                    device.rms_template = template
                    # The device keeps a typed reference to its reusable template.
                    # Register that public object in the circuit so VeraGrid
                    # persistence writes the referenced declaration before devices
                    # are reconstructed on reopen.
                    if template in self.grid.rms_models:
                        pass
                    else:
                        self.grid.add_rms_model(template)
                except (TypeError, ValueError, KeyError) as exc:
                    self.logger.add_warning(
                        msg="DGS standard RMS shell could not be assigned",
                        device=device.name,
                        device_class=device.device_type.value,
                        value=str(exc),
                    )
                else:
                    pass
            # Imported DGS controllers have priority over generic electrical shells.


        # Apply the physical in/out-of-service state after either assignment path.
        # Imported and standard branch models therefore share the same startup
        # contract without relying on template-specific default constants.
        _seed_rms_conduction_status_from_device(device=device)

    def prepare_dgs_circuit_for_rms(
            self):
        """
        Complete missing standard RMS shells after one massive DGS import.

        The function is deterministic, idempotent and independent of PowerFactory.
        It does not replace imported dynamic models: only empty runtime slots receive
        standard electrical shells so the circuit can enter the normal RMS workflow.

        :param circuit: Imported circuit to prepare.
        :param external_grid_source_ids: Exact FIDs exported from ``ElmXnet``.
        :param logger: Diagnostic sink for unsupported classes and partial failures.
        :param elmgenstat_source_ids: Optional exact FIDs exported from ``ElmGenstat``.
        :param elmsym_source_ids: Optional exact FIDs exported from ``ElmSym``.
        :param elmsym_reference_source_ids: Optional active ``ElmSym.ip_ctrl=1``
            FIDs defining the frequency frame of each connected AC area.
        :param typeless_elmlod_source_ids: Optional exact FIDs exported from
            ``ElmLod`` without a ``TypLod`` reference.
        :return: Structured preparation report.
        """

        effective_elmgenstat_source_ids: Set[str]
        if self.elm_gen_stat_source_ids is None:
            effective_elmgenstat_source_ids = set()
        else:
            effective_elmgenstat_source_ids = self.elm_gen_stat_source_ids

        effective_elmsym_source_ids: Set[str]
        if self.elm_sym_source_ids is None:
            effective_elmsym_source_ids = set()
        else:
            effective_elmsym_source_ids = self.elm_sym_source_ids
        effective_elmsym_reference_source_ids: Set[str]

        if self.elm_sym_reference_source_ids is None:
            effective_elmsym_reference_source_ids = set()
        else:
            effective_elmsym_reference_source_ids = self.elm_sym_reference_source_ids

        effective_typeless_elmlod_source_ids: Set[str]
        if self.typeless_elmlod_source_ids is None:
            effective_typeless_elmlod_source_ids = set()
        else:
            effective_typeless_elmlod_source_ids = self.typeless_elmlod_source_ids

        bus: Bus
        branch_devices: List[DynamicDevice] = list(
            self.grid.get_branches_iter(
                add_vsc=False,
                add_hvdc=False,
                add_switch=True,
            )
        )
        ideal_ac_connector_constraint_ids: Set[str] = (
            _select_ideal_ac_connector_constraint_ids(
                circuit=self.grid,
                branch_devices=branch_devices,
            )
        )
        injection_devices: List[DynamicDevice] = list(self.grid.get_injection_devices_iter())
        device: DynamicDevice
        dc_bus_capacitance: Dict[Bus, float] = dict()

        # Split each active physical cable capacitance equally between its terminal
        # nodes, which is the standard lumped pi representation used by RMS.
        for bus in self.grid.buses:
            dc_bus_capacitance[bus] = 0.0
        dc_line: DcLine
        for dc_line in self.grid.dc_lines:
            if dc_line.active:
                dynamic_values: tuple[float, float] = dc_line.get_dynamic_values_pu_seconds(
                    Sbase=float(self.grid.Sbase),
                    logger=self.logger,
                )
                terminal_capacitance: float = 0.5 * max(
                    0.0,
                    float(dynamic_values[1]),
                )
                dc_bus_capacitance[dc_line.bus_from] += terminal_capacitance
                dc_bus_capacitance[dc_line.bus_to] += terminal_capacitance
            else:
                pass

        # A native monopolar converter places its exported cell energy directly at
        # its single DC terminal.  Add it to the same nodal coefficient as cable
        # shunts so the solver advances one physical voltage state rather than two
        # constrained copies of the same DC-link voltage.
        converter: VSC
        for converter in self.grid.get_vsc():
            converter_capacitance: float = (
                _get_monopolar_vsc_dc_capacitance_pu_seconds(
                    converter=converter,
                    system_base_mva=float(self.grid.Sbase),
                )
            )
            if converter_capacitance > 0.0:
                dc_bus_capacitance[converter.bus_from] += converter_capacitance
            else:
                pass

        # Every device template connects against an existing bus shell, so buses are
        # initialized first and only when an imported model has not already done it.
        for bus in self.grid.buses:
            if bus.is_dc and not bus.is_grounded:
                bus_capacitance: float = dc_bus_capacitance.get(bus, 0.0)
            else:
                bus_capacitance = 0.0
            vdc_shell_var: Var | None = bus.rms_model.external_mapping.get(
                VarPowerFlowReferenceType.Vdc,
                None,
            )
            is_replaceable_dc_shell: bool = (
                    bus_capacitance > 0.0
                    and vdc_shell_var is not None
                    and len(bus.rms_model.state_vars) == 0
                    and len(bus.rms_model.algebraic_vars) == 1
                    and len(bus.rms_model.algebraic_eqs) == 0
                    and len(bus.rms_model.children) == 0
            )
            if bus.rms_model.empty():
                initialize_bus_rms(
                    bus=bus,
                    vf=self.grid.var_factory,
                    dc_shunt_capacitance_pu_seconds=bus_capacitance,
                )

            elif is_replaceable_dc_shell and vdc_shell_var is not None:
                # Dynamic association has already connected controller inputs to
                # this exact Vdc UID. Promote the existing variable in place so no
                # imported symbolic connection is invalidated by a replacement.
                promote_dc_bus_voltage_to_capacitive_state(
                    bus_rms_model=bus.rms_model,
                    vf=self.grid.var_factory,
                    dc_shunt_capacitance_pu_seconds=bus_capacitance,
                )

            else:
                pass

        # Branches are connected before injections so all passive network equations
        # are available when the RMS problem compiles its nodal balances.
        for device in branch_devices:
            self._prepare_dgs_rms_device(
                device=device,
                ideal_ac_connector_constraint_ids=ideal_ac_connector_constraint_ids,

            )

        for device in self.grid.get_vsc():
            self._prepare_dgs_rms_device(
                device=device,
                ideal_ac_connector_constraint_ids=ideal_ac_connector_constraint_ids,

            )

        for device in injection_devices:
            self._prepare_dgs_rms_device(
                device=device,
                ideal_ac_connector_constraint_ids=ideal_ac_connector_constraint_ids
            )

        # PowerFactory evaluates every synchronous-machine angle in its connected
        # area's exported reference frame. This second pass must happen after all
        # generator wrappers exist because the equation references another device's
        # speed state through its globally stable symbolic UID.
        _bind_dgs_elmsym_reference_frequencies(
            circuit=self.grid,
            branch_devices=branch_devices,
            elmsym_reference_source_ids=effective_elmsym_reference_source_ids,
            logger=self.logger,
        )

    def classify_static_dev_and_build_missing_models(self):

        external_grid_source: ElmXnet
        for external_grid_source in self.dgs_grid.elmxnets:
            if external_grid_source.ID == "":
                pass
            else:
                self.external_grid_source_ids.add(external_grid_source.ID)

        elm_gen_stat_source: ElmGenstat
        for elm_gen_stat_source in self.dgs_grid.elmgenstats:
            if elm_gen_stat_source.ID == "":
                pass
            else:
                self.elm_gen_stat_source_ids.add(elm_gen_stat_source.ID)

        elm_sym_reference_source_ids: Set[str] = set()
        elm_sym_source: ElmSym
        for elm_sym_source in self.dgs_grid.elmsyms:
            if elm_sym_source.ID == "":
                pass
            else:
                self.elm_sym_source_ids.add(elm_sym_source.ID)
                if int(elm_sym_source.ip_ctrl) == 1:
                    elm_sym_reference_source_ids.add(elm_sym_source.ID)
                else:
                    pass

        elmlod_source: ElmLod
        for elmlod_source in self.dgs_grid.elmlods:
            if (
                    elmlod_source.ID != ""
                    and _ref_id(elmlod_source.typ_id) in {None, ""}
            ):
                self.typeless_elmlod_source_ids.add(elmlod_source.ID)
            else:
                pass

    def _register_dgs_direct_template(
            self,
            template_obj: RmsModelTemplate | EmtModelTemplate,
            root_dgs_id: str,
            existing_names: Set[str]
    ) -> bool:
        """Register one direct DGS template with a deterministic FID collision name.

        :param template_obj: Final template owning the parsed block.
        :param root_dgs_id: Exact source root FID used only for collision resolution.
        :param existing_names: Mutable names already registered in the destination domain.
        :return: ``True`` when the template was registered.
        """
        requested_name: str = str(template_obj.name).strip()
        if requested_name == "":
            requested_name = f"DGS dynamic root {root_dgs_id}"
        else:
            pass

        if requested_name in existing_names:
            final_name: str = f"{requested_name} [DGS {root_dgs_id}]"
        else:
            final_name = requested_name

        if final_name in existing_names:
            self.logger.add_warning(
                msg="DGS dynamic root skipped because its FID-qualified name already exists",
                value=final_name,
            )
            registered: bool = False
        else:
            template_obj.name = final_name
            template_obj.block.name = final_name
            if isinstance(template_obj, RmsModelTemplate):
                self.grid.add_rms_model(template_obj)
            else:
                self.grid.add_emt_model(template_obj)
            existing_names.add(final_name)
            registered = True
        return registered

    def _resolve_dgs_direct_root_host_identity(
            self,
            root_element: ElmComp,
    ) -> Tuple[str, DeviceType, str, str | None] | None:
        """Resolve at most one physical host directly from root ``pElm`` FIDs.

        :param dgs_circuit: Parsed declarative DGS object graph.
        :param root_element: Root composite whose host is being resolved.
        :param logger: Diagnostic sink for ambiguous source relations.
        :return: FID, VeraGrid type, source class and source name, or ``None``.
        """
        identities: Dict[
            Tuple[str, DeviceType],
            Tuple[str, str | None],
        ] = dict()
        direct_entries: List[ElmCompInstanceEntry] = (
            get_unique_elmcomp_slot_entries(
                entries=extract_elmcomp_direct_instances(
                    circuit=self.dgs_grid,
                    root_element=root_element,
                )
            )
        )
        direct_entry: ElmCompInstanceEntry

        # Only one resolved unique slot may establish each physical FID identity.
        for direct_entry in direct_entries:
            source_element_id: str | None = direct_entry.element_id
            source_element_class: str | None = direct_entry.element_kind
            host_device_tpe: DeviceType | None = get_dgs_dynamic_host_device_tpe(
                source_element_class=source_element_class,
            )
            if (
                    source_element_id is None
                    or source_element_class is None
                    or not direct_entry.element_reference_is_resolved
                    or host_device_tpe is None
            ):
                pass
            else:
                host_key: Tuple[str, DeviceType] = (
                    source_element_id,
                    host_device_tpe,
                )
                if host_key in identities:
                    pass
                else:
                    identities[host_key] = (
                        source_element_class,
                        direct_entry.element_name,
                    )

        if len(identities) == 1:
            exact_host_key: Tuple[str, DeviceType] = next(iter(identities))
            exact_host_source: Tuple[str, str | None] = identities[exact_host_key]
            resolved_device_tpe: DeviceType = exact_host_key[1]
            if exact_host_source[0] == "ElmSvs":
                imported_svs_types: List[DeviceType] = list()
                candidate_svs_type: DeviceType
                candidate_svs_obj: object
                for candidate_svs_type in (
                        DeviceType.ControllableShuntDevice,
                        DeviceType.StaticGeneratorDevice,
                        DeviceType.VscDevice,
                ):
                    for candidate_svs_obj in self.grid.get_elements_by_type(
                            device_type=candidate_svs_type,
                    ):
                        if (
                                isinstance(candidate_svs_obj, DynamicDevice)
                                and candidate_svs_obj.idtag == exact_host_key[0]
                        ):
                            imported_svs_types.append(candidate_svs_type)
                        else:
                            pass
                if len(imported_svs_types) == 1:
                    resolved_device_tpe = imported_svs_types[0]
                else:
                    pass
            result: Tuple[str, DeviceType, str, str | None] | None = (
                exact_host_key[0],
                resolved_device_tpe,
                exact_host_source[0],
                exact_host_source[1],
            )
        else:
            if len(identities) > 1:
                self.logger.add_warning(
                    msg=(
                        "DGS dynamic root retained without activation because "
                        "it has several physical hosts"
                    ),
                    value=root_element.loc_name,
                )
            else:
                pass
            result = None
        return result

    def _get_unique_dgs_dynamic_roots_by_id(self,
                                            emit_diagnostics: bool,
    ) -> Dict[str, ElmComp]:
        """Select only roots with one non-empty normalized DGS FID.

        The first occurrence of a duplicated FID is deliberately excluded together
        with every later occurrence.  Keeping the first would let the assignment
        stage reuse one final template for several source roots.

        :param dgs_circuit: Parsed DGS circuit containing composite roots.
        :param logger: Import diagnostic sink.
        :param emit_diagnostics: Whether this validation pass records source errors.
        :return: Unique roots keyed by their normalized non-empty FID.
        """
        root_count_by_id: Dict[str, int] = dict()
        first_root_by_id: Dict[str, ElmComp] = dict()
        root_element: ElmComp
        for root_element in self.dgs_grid.elmcomps:
            root_id: str = str(root_element.ID).strip()
            if root_id == "":
                if emit_diagnostics:
                    self.logger.add_warning(
                        msg="DGS dynamic root skipped because its FID is empty",
                        device=root_element.loc_name,
                        device_class="ElmComp",
                    )
                else:
                    pass
            else:
                current_count: int | None = root_count_by_id.get(root_id, None)
                if current_count is None:
                    root_count_by_id[root_id] = 1
                    first_root_by_id[root_id] = root_element
                else:
                    root_count_by_id[root_id] = current_count + 1

        unique_root_by_id: Dict[str, ElmComp] = dict()
        root_id: str
        for root_id, root_element in first_root_by_id.items():
            root_count: int | None = root_count_by_id.get(root_id, None)
            if root_count == 1:
                unique_root_by_id[root_id] = root_element
            else:
                if emit_diagnostics:
                    self.logger.add_warning(
                        msg="DGS dynamic roots skipped because their FID is duplicated",
                        device=root_element.loc_name,
                        device_class="ElmComp",
                        value=root_id,
                    )
                else:
                    pass
        return unique_root_by_id

    def apply_dgs_dynamic_templates_to_devices(
            self) -> None:
        """Apply registered DGS templates to exact static devices by root FID.

        This second stage does not reconstruct source entries or duplicate blocks.
        It resolves the physical host again from the transient DGS graph, retrieves
        the already registered final template from the minimal FID lookup, configures
        each structurally proven adapter and assigns the template fail closed.

        :param dgs_circuit: Declarative DGS graph used for exact host resolution.
        :param circuit: Destination circuit owning devices and registered templates.
        :param templates_by_root_dgs_id: Final templates indexed by exact root FID.
        :param logger: Import diagnostics.
        :return: None.
        """
        activated_count: int = 0
        failed_count: int = 0
        unique_root_by_id: Dict[str, ElmComp] = self._get_unique_dgs_dynamic_roots_by_id(
            emit_diagnostics=False,
        )
        root_id: str
        root_element: ElmComp
        if self.conversion_result is not None:
            for root_id, root_element in unique_root_by_id.items():
                template_obj: RmsModelTemplate | EmtModelTemplate | None = (
                    self.conversion_result.templates_by_root_dgs_id.get(root_id, None)
                )
                if template_obj is None:
                    pass
                else:
                    host_identity: Tuple[
                                       str,
                                       DeviceType,
                                       str,
                                       str | None,
                                   ] | None = self._resolve_dgs_direct_root_host_identity(root_element=root_element)

                    if host_identity is None:
                        pass
                    else:
                        if (
                                template_obj.tpe == DeviceType.VscDevice
                                and host_identity[1] == DeviceType.VscDevice
                                and host_identity[2] == "ElmVscmono"
                        ):
                            adapter_kind: _DgsRuntimeAdapterKind | None = (
                                _DgsRuntimeAdapterKind.VSC_MONOPOLAR
                            )
                        else:
                            if (
                                    template_obj.tpe == DeviceType.VscDevice
                                    and host_identity[1] == DeviceType.VscDevice
                                    and host_identity[2] == "ElmVsc"
                            ):
                                adapter_kind = _DgsRuntimeAdapterKind.VSC_BIPOLAR
                            else:
                                adapter_kind = None
                        if _activate_dgs_direct_template(
                                circuit=self.grid,
                                template_obj=template_obj,
                                host_identity=host_identity,
                                adapter_kind=adapter_kind,
                                logger=self.logger,
                        ):
                            activated_count += 1
                        else:
                            failed_count += 1

        self.logger.add_info(
            msg="DGS dynamic device assignment completed",
            value=f"activated={activated_count}, failed={failed_count}",
        )

    def convert_and_add_dgs_dynamic_templates_to_circuit(self):
        """Convert DGS roots directly into registered final templates.

           The automatic file-open path owns one transient DGS parse graph.  Each
           successful root follows ``Block -> Template -> MultiCircuit``.  The return
           value is the only cross-stage state: one minimal lookup from the exact root
           FID to the final template already owned by ``MultiCircuit``.

           :param dgs_circuit: Declarative DGS graph already used by static import.
           :param circuit: Destination circuit containing the static devices.
           :param target_domain: Explicit RMS or EMT destination; ``None`` is rejected.
           :param logger: Import diagnostics.
           :return: Final-template associations plus transient canonical slot lookups.
           """
        self.conversion_result: DgsDynamicTemplateConversionResult = (
            DgsDynamicTemplateConversionResult()
        )

        if self.dynamic_simulation_mode not in {
            DynamicSimulationMode.RMS,
        }:
            self.logger.add_error(
                msg="DGS dynamic model import requires RMS mode",
                value=self.dynamic_simulation_mode,
            )
            return
        else:
            pass

        # Reject empty and duplicated root identities before building the shared
        # graphical index. Ambiguous roots must not prevent independent valid roots
        # from reaching their own direct FID conversion.
        unique_root_by_id: Dict[str, ElmComp] = self._get_unique_dgs_dynamic_roots_by_id(emit_diagnostics=True)
        excluded_root_ids: Set[str] = set()
        candidate_root: ElmComp
        for candidate_root in self.dgs_grid.elmcomps:
            if (
                    candidate_root.ID != ""
                    and candidate_root.ID not in unique_root_by_id
            ):
                excluded_root_ids.add(candidate_root.ID)
            else:
                pass

        try:
            parsed_blocks: Dict[str, ParsedDgsBlockDefinition] = (
                parse_dgs_block_definitions_from_circuit(
                    circuit=self.dgs_grid,
                    simulation_domain=self.dynamic_simulation_mode,
                )
            )
            graphical_indexes: DgsGraphicalIndexes = build_dgs_graphical_indexes(
                circuit=self.dgs_grid,
                excluded_element_ids=excluded_root_ids,
            )
        except (DgsDynamicParserContractError, KeyError, TypeError, ValueError) as error:
            self.logger.add_error(
                msg="DGS dynamic model import is unavailable",
                value=str(error),
            )
            return
        # Todo: at this point I think circuit.rms_models should be empty
        if self.dynamic_simulation_mode == DynamicSimulationMode.RMS:
            existing_names: Set[str] = set(
                template.name for template in self.grid.rms_models
            )
        else:
            existing_names = set(
                template.name for template in self.grid.emt_models
            )

        materialized_count: int = 0
        failed_count: int = 0
        root_id: str
        root_element: ElmComp
        for root_id, root_element in unique_root_by_id.items():
            host_identity: Tuple[str, DeviceType, str, str | None] | None = (
                self._resolve_dgs_direct_root_host_identity(root_element=root_element)
            )
            source_block: Block | None
            direct_result: DgsDirectRootBuildResult | None = None
            try:
                root_result: DgsRootBlockResult = build_dgs_root_block_from_circuit(
                    circuit=self.dgs_grid,
                    parsed_blocks=parsed_blocks,
                    root_name=root_element.loc_name,
                    root_typ_id=root_element.typ_id,
                    root_dgs_id=root_id,
                )
                direct_result = build_direct_root_elmcomp_block(
                    circuit=self.dgs_grid,
                    result=root_result,
                    graphical_indexes=graphical_indexes,
                )
                source_block = direct_result.root_block
            except (
                    DgsDynamicParserContractError,
                    KeyError,
                    TypeError,
                    UnsupportedDgsExpression,
                    ValueError,
            ) as error:
                self.logger.add_warning(
                    msg="DGS dynamic root could not be materialized",
                    device=root_element.loc_name,
                    device_class="ElmComp",
                    value=str(error),
                )
                failed_count += 1
                source_block = None

            if source_block is None or direct_result is None:
                pass
            else:
                source_svs: ElmSvs | None = None
                host_device_for_measurements: DynamicDevice | None = None
                if host_identity is None:
                    resolved_device_tpe: DeviceType = (
                        DeviceType.DynamicModelHostDevice
                    )
                    adapter_kind: _DgsRuntimeAdapterKind | None = None
                else:
                    host_device_tpe: DeviceType = host_identity[1]
                    adapter_kind = _get_dgs_direct_runtime_adapter_kind(
                        direct_result=direct_result,
                        host_identity=host_identity,
                    )
                    native_runtime_ready: bool = (
                        is_dgs_dynamic_block_runtime_assignable(
                            block=source_block,
                            device_tpe=host_device_tpe,
                            adapter_kind=adapter_kind,
                        )
                    )
                    adapter_supported: bool = (
                            self.dynamic_simulation_mode == DynamicSimulationMode.RMS
                            and adapter_kind is not None
                    )
                    typed_vsc_contract_ready: bool = bool(
                        host_device_tpe != DeviceType.VscDevice
                        or adapter_kind is not None
                    )
                    if (
                            typed_vsc_contract_ready
                            and (native_runtime_ready or adapter_supported)
                    ):
                        resolved_device_tpe = host_device_tpe
                    else:
                        resolved_device_tpe = DeviceType.DynamicModelHostDevice
                        self.logger.add_warning(
                            msg=(
                                "DGS dynamic root retained as a generic template "
                                "because its physical runtime contract is unsupported"
                            ),
                            device=root_element.loc_name,
                            device_class="ElmComp",
                            value=root_id,
                        )

                    if host_identity[2] == "ElmSvs":
                        candidate_source_svs: ElmSvs
                        source_svs_is_ambiguous: bool = False
                        for candidate_source_svs in self.dgs_grid.elmsvss:
                            if candidate_source_svs.ID == host_identity[0]:
                                if source_svs is None:
                                    source_svs = candidate_source_svs
                                else:
                                    source_svs = None
                                    source_svs_is_ambiguous = True
                            else:
                                pass
                        else:
                            pass
                        if source_svs_is_ambiguous:
                            source_svs = None
                        else:
                            pass
                    else:
                        pass

                    exact_host_devices_for_measurements: List[DynamicDevice] = (
                        _find_exact_dgs_dynamic_host_devices(
                            circuit=self.grid,
                            source_element_dgs_id=host_identity[0],
                            device_tpe=host_identity[1],
                            source_element_class=host_identity[2],
                        )
                    )
                    if len(exact_host_devices_for_measurements) == 1:
                        host_device_for_measurements = (
                            exact_host_devices_for_measurements[0]
                        )
                    else:
                        pass

                native_measurement_specs: List[_DgsRmsMeasurementSpec] = (
                    _collect_native_dgs_rms_measurement_specs(
                        dgs_circuit=self.dgs_grid,
                        root_element=root_element,
                        direct_result=direct_result,
                        host_device=host_device_for_measurements,
                    )
                )
                template_obj: RmsModelTemplate | EmtModelTemplate = (
                    _build_dgs_direct_runtime_template(
                        source_block=source_block,
                        circuit=self.grid,
                        template_name=root_element.loc_name,
                        target_domain=self.dynamic_simulation_mode,
                        device_tpe=resolved_device_tpe,
                        adapter_kind=adapter_kind,
                        direct_result=direct_result,
                        source_svs=source_svs,
                        host_device=host_device_for_measurements,
                        native_measurement_specs=native_measurement_specs,
                    )
                )
                if (
                        adapter_kind
                        == _DgsRuntimeAdapterKind.SYNCHRONOUS_MACHINE_PENDING
                        and isinstance(template_obj, RmsModelTemplate)
                        and host_identity is not None
                ):
                    exact_host_devices: List[DynamicDevice] = (
                        _find_exact_dgs_dynamic_host_devices(
                            circuit=self.grid,
                            source_element_dgs_id=host_identity[0],
                            device_tpe=host_identity[1],
                            source_element_class=host_identity[2],
                        )
                    )
                    exact_host_device: DynamicDevice | None = None
                    if len(exact_host_devices) == 1:
                        exact_host_device = exact_host_devices[0]
                    else:
                        pass
                    if isinstance(exact_host_device, Generator):
                        machine_parameters: DgsElmSymMachineParameters | None = (
                            _build_exact_dgs_elmsym_machine_parameters(
                                dgs_circuit=self.dgs_grid,
                                source_machine_id=host_identity[0],
                                host_device=exact_host_device,
                            )
                        )
                        elmsym_configuration_ready: bool = (
                            configure_dgs_elmsym_runtime_template_for_device(
                                template=template_obj,
                                machine_parameters=machine_parameters,
                                system_base_mva=float(self.grid.Sbase),
                                direct_result=direct_result,
                            )
                        )
                    else:
                        elmsym_configuration_ready = False
                    if elmsym_configuration_ready:
                        pass
                    else:
                        template_obj.tpe = DeviceType.DynamicModelHostDevice
                        self.logger.add_warning(
                            msg=(
                                "DGS ElmSym template retained as generic because "
                                "exact runtime configuration failed"
                            ),
                            device=root_element.loc_name,
                            device_class="ElmComp",
                            value=root_id,
                        )
                else:
                    pass
                registered: bool = self._register_dgs_direct_template(
                    template_obj=template_obj,
                    root_dgs_id=root_id,
                    existing_names=existing_names,
                )
                if registered:
                    self.conversion_result.templates_by_root_dgs_id[root_id] = template_obj
                    self.conversion_result.child_blocks_by_root_and_slot_id[root_id] = (
                        dict(direct_result.child_block_by_slot_id)
                    )
                    materialized_count += 1
                else:
                    failed_count += 1

        # Isolated BlkRef occurrences are valid reusable DGS definitions even when
        # the file has no ElmComp root or physical host. Materialize one final
        # catalogue template per exact BlkDef without creating Bundle/Entry state.
        standalone_occurrences: List[DgsStandaloneBlockOccurrence] = (
            list_dgs_blkref_catalog_occurrences_from_circuit(circuit=self.dgs_grid)
        )
        standalone_id_count: Dict[str, int] = dict()
        standalone_occurrence: DgsStandaloneBlockOccurrence
        for standalone_occurrence in standalone_occurrences:
            standalone_id: str = str(standalone_occurrence.blkref_id).strip()
            current_count: int | None = standalone_id_count.get(standalone_id, None)
            if current_count is None:
                standalone_id_count[standalone_id] = 1
            else:
                standalone_id_count[standalone_id] = current_count + 1

        elmcomp_ids: Set[str] = set()
        source_root: ElmComp
        for source_root in self.dgs_grid.elmcomps:
            elmcomp_ids.add(str(source_root.ID).strip())
        materialized_standalone_type_ids: Set[str] = set()
        for standalone_occurrence in standalone_occurrences:
            standalone_id = str(standalone_occurrence.blkref_id).strip()
            standalone_id_occurrences: int | None = standalone_id_count.get(
                standalone_id,
                None,
            )
            standalone_is_eligible: bool = bool(
                not standalone_occurrence.connected
                and standalone_id != ""
                and standalone_id_occurrences == 1
                and standalone_id not in elmcomp_ids
                and standalone_occurrence.typ_id
                not in materialized_standalone_type_ids
            )
            if not standalone_is_eligible:
                pass
            else:
                parsed_standalone: ParsedDgsBlockDefinition | None = (
                    parsed_blocks.get(standalone_occurrence.typ_id, None)
                )
                if parsed_standalone is None:
                    self.logger.add_warning(
                        msg="Isolated DGS BlkRef skipped because its BlkDef is missing",
                        device=standalone_occurrence.sample_display_name,
                        device_class="BlkRef",
                        value=standalone_id,
                    )
                    failed_count += 1
                else:
                    try:
                        standalone_block: Block = (
                            build_standalone_blkdef_block_from_parsed_block(
                                parsed_block=parsed_standalone,
                                block_name=parsed_standalone.blkdef.loc_name,
                            )
                        )
                        standalone_template: RmsModelTemplate | EmtModelTemplate = (
                            _build_dgs_direct_runtime_template(
                                source_block=standalone_block,
                                circuit=self.grid,
                                template_name=parsed_standalone.blkdef.loc_name,
                                target_domain=self.dynamic_simulation_mode,
                                device_tpe=DeviceType.DynamicModelHostDevice,
                                adapter_kind=None,
                                direct_result=None,
                                source_svs=None,
                                host_device=None,
                                native_measurement_specs=list(),
                            )
                        )
                        standalone_registered: bool = self._register_dgs_direct_template(
                            template_obj=standalone_template,
                            root_dgs_id=standalone_id,
                            existing_names=existing_names,
                        )
                    except (
                            KeyError,
                            TypeError,
                            UnsupportedDgsExpression,
                            ValueError,
                    ) as error:
                        self.logger.add_warning(
                            msg="Isolated DGS BlkRef could not be materialized",
                            device=standalone_occurrence.sample_display_name,
                            device_class="BlkRef",
                            value=str(error),
                        )
                        failed_count += 1
                    else:
                        materialized_standalone_type_ids.add(
                            standalone_occurrence.typ_id
                        )
                        if standalone_registered:
                            materialized_count += 1
                        else:
                            failed_count += 1

        self.logger.add_info(
            msg="DGS dynamic template conversion completed",
            value=(
                f"templates={materialized_count}, "
                f"failed={failed_count}"
            ),
        )


def parse_header(line: str) -> Tuple[str, Dict[str, int]]:
    """
    Parse $$ header line and return property -> index map.
    """
    element_type = line[2:].split(";", 1)[0]
    parts = line.strip().split(';')[1:]  # skip $$ElementType
    header_map: Dict[str, int] = {}

    for i, name_stub in enumerate(parts):
        name_stub = parts[i]
        stubs = name_stub.split("(")
        prop_name = stubs[0] if len(stubs) > 0 else name_stub
        header_map[prop_name] = i

        # PowerFactory exports commonly use 'FID' as the unique identifier column.
        # The schema in dgs_objects.py uses the python attribute name 'ID'. Map both.
        if prop_name == 'FID':
            header_map['ID'] = i

    return element_type, header_map


def _elm_sind_initial_resistance_envelope_is_declared(
        elements: List[ElmSind],
) -> bool:
    """Validate and select the ``ElmSind.s:Rin`` output envelope.

    A DGS table owns one header for every row. Consequently, a legacy table
    cannot be mixed with enriched rows without changing the meaning of its
    missing resistance evidence. Validation occurs before the output file is
    opened so a rejected table cannot leave a truncated artifact.

    :param elements: Series-impedance rows scheduled for serialization.
    :return: Whether the output table must declare ``s:Rin``.
    :raises ValueError: If enriched and legacy rows are mixed or an enriched
        resistance is invalid.
    """
    declared_count: int = 0
    element: ElmSind
    for element in elements:
        if element.initial_resistance_column_declared:
            declared_count += 1
        else:
            pass

    if declared_count == 0:
        return False
    else:
        if declared_count == len(elements):
            for element in elements:
                if (
                        element.Rin is not None
                        and math.isfinite(element.Rin)
                        and element.Rin > 0.0
                ):
                    pass
                else:
                    raise ValueError(
                        "Cannot write an enriched ElmSind table with an invalid s:Rin value"
                    )
            return True
        else:
            raise ValueError(
                "Cannot write one ElmSind table with mixed legacy and enriched s:Rin evidence"
            )


class DgsCircuit:
    """Strongly-typed container for a PowerFactory DGS file."""
    __slots__ = (
        "_id_counter",
        "generals",
        "blkdefs",
        "blkdivs",
        "blkfroms",
        "blkgotos",
        "blkmuls",
        "blkrefs",
        "blksigs",
        "blkslots",
        "blksums",
        "comldfs",
        "blkswts",
        "elmcomps",
        "elmdsls",
        "elmbranches",
        "charefs",
        "chavecs",
        "elmasms",
        "elmcoups",
        "elmfeeders",
        "elmgenstats",
        "elmvscs",
        "elmvscmonos",
        "elmlnes",
        "elmtows",
        "elmsinds",
        "elmlnesecs",
        "elmvacs",
        "elmlods",
        "elmlodlvs",
        "elmlodlvps",
        "elmnets",
        "elmphis",
        "elmshnts",
        "elmsvss",
        "elmzpus",
        "elmscaps",
        "elmsites",
        "elmsubstats",
        "elmsyms",
        "elmterms",
        "elmtr2s",
        "elmtr3s",
        "elmtr4s",
        "elmxnets",
        "elmzones",
        "elmareas",
        "intfolders",
        "intrefs",
        "inttemplates",
        "intgrfs",
        "intgrfcons",
        "intgrfgroups",
        "intgrfnets",
        "matrixes",
        "relfuses",
        "stacubics",
        "stacts",
        "staimeas",
        "stapqmeas",
        "staswitchs",
        "stavmeas",
        "stavts",
        "typswitches",
        "typasmos",
        "typcts",
        "typfuses",
        "typcabs",
        "typcabsys",
        "typcons",
        "typgeos",
        "typlnes",
        "typtows",
        "typsinds",
        "typlods",
        "typsyms",
        "typtr2s",
        "typtr3s",
        "typtr4s",
        "typvts",
        "_CLASS_TO_LIST",
        "logger",
    )

    _ELEMENT_CLASSES: List[Type[DGSElement]] = [
        General,
        BlkDef,
        BlkDiv,
        BlkFrom,
        BlkGoto,
        BlkMul,
        BlkRef,
        BlkSig,
        BlkSlot,
        BlkSum,
        BlkSwt,
        ChaRef,
        ChaVec,
        ComLdf,
        ElmComp,
        ElmDsl,
        ElmBranch,
        ElmAsm,
        ElmCoup,
        ElmFeeder,
        ElmGenstat,
        # Alex review required: recognize both VSC formats as declarative DGS elements.
        ElmVsc,
        ElmVscmono,
        ElmLne,
        ElmTow,
        ElmZpu,
        ElmScap,
        ElmSind,
        ElmLnesec,
        ElmVac,
        ElmLod,
        ElmLodlv,
        ElmLodlvp,
        ElmNet,
        ElmPhi,
        ElmShnt,
        ElmSvs,
        ElmSite,
        ElmSubstat,
        ElmSym,
        ElmTerm,
        ElmTr2,
        ElmTr3,
        ElmTr4,
        ElmXnet,
        ElmZone,
        ElmArea,
        General,
        IntFolder,
        IntRef,
        IntTemplate,
        IntGrf,
        IntGrfcon,
        IntGrfgroup,
        IntGrfnet,
        Matrix,
        RelFuse,
        StaCubic,
        StaCt,
        StaImea,
        StaPqmea,
        StaSwitch,
        StaVmea,
        StaVt,
        TypSwitch,
        TypAsmo,
        TypCt,
        TypFuse,
        TypCab,
        TypCabsys,
        TypCon,
        TypGeo,
        TypLne,
        TypTow,
        TypSind,
        TypLod,
        TypSym,
        TypTr2,
        TypTr3,
        TypTr4,
        TypVt,
    ]

    ELEMENT_CLASS_BY_KIND: Dict[str, Type[DGSElement]] = {
        cls.element_type: cls for cls in _ELEMENT_CLASSES
    }

    def __init__(self) -> None:
        """

        """
        self._id_counter = 0

        self.generals: List[General] = list()
        self.blkdefs: List[BlkDef] = list()
        self.blkdivs: List[BlkDiv] = list()
        self.blkfroms: List[BlkFrom] = list()
        self.blkgotos: List[BlkGoto] = list()
        self.blkmuls: List[BlkMul] = list()
        self.blkrefs: List[BlkRef] = list()
        self.blksigs: List[BlkSig] = list()
        self.blkslots: List[BlkSlot] = list()
        self.blksums: List[BlkSum] = list()
        self.comldfs: List[ComLdf] = list()
        self.blkswts: List[BlkSwt] = list()
        self.elmcomps: List[ElmComp] = list()
        self.elmdsls: List[ElmDsl] = list()
        self.elmbranches: List[ElmBranch] = list()
        self.charefs: List[ChaRef] = list()
        self.chavecs: List[ChaVec] = list()
        self.elmasms: List[ElmAsm] = list()
        self.elmcoups: List[ElmCoup] = list()
        self.elmfeeders: List[ElmFeeder] = list()
        self.elmgenstats: List[ElmGenstat] = list()
        # Alex review required: discard transient collections after creating the final VSC devices.
        self.elmvscs: List[ElmVsc] = list()
        self.elmvscmonos: List[ElmVscmono] = list()
        self.elmlnes: List[ElmLne] = list()
        self.elmtows: List[ElmTow] = list()
        self.elmsinds: List[ElmSind] = list()
        self.elmlnesecs: List[ElmLnesec] = list()
        self.elmvacs: List[ElmVac] = list()
        self.elmlods: List[ElmLod] = list()
        self.elmlodlvs: List[ElmLodlv] = list()
        self.elmlodlvps: List[ElmLodlvp] = list()
        self.elmnets: List[ElmNet] = list()
        self.elmphis: List[ElmPhi] = list()
        self.elmshnts: List[ElmShnt] = list()
        self.elmsvss: List[ElmSvs] = list()
        self.elmzpus: List[ElmZpu] = list()
        self.elmscaps: List[ElmScap] = list()
        self.elmsites: List[ElmSite] = list()
        self.elmsubstats: List[ElmSubstat] = list()
        self.elmsyms: List[ElmSym] = list()
        self.elmterms: List[ElmTerm] = list()
        self.elmtr2s: List[ElmTr2] = list()
        self.elmtr3s: List[ElmTr3] = list()
        self.elmtr4s: List[ElmTr4] = list()
        self.elmxnets: List[ElmXnet] = list()
        self.elmzones: List[ElmZone] = list()
        self.elmareas: List[ElmArea] = list()
        self.intfolders: List[IntFolder] = list()
        self.intrefs: List[IntRef] = list()
        self.inttemplates: List[IntTemplate] = list()
        self.intgrfs: List[IntGrf] = list()
        self.intgrfcons: List[IntGrfcon] = list()
        self.intgrfgroups: List[IntGrfgroup] = list()
        self.intgrfnets: List[IntGrfnet] = list()
        self.matrixes: List[Matrix] = list()
        self.relfuses: List[RelFuse] = list()
        self.stacubics: List[StaCubic] = list()
        self.stacts: List[StaCt] = list()
        self.staimeas: List[StaImea] = list()
        self.stapqmeas: List[StaPqmea] = list()
        self.staswitchs: List[StaSwitch] = list()
        self.stavmeas: List[StaVmea] = list()
        self.stavts: List[StaVt] = list()
        self.typswitches: List[TypSwitch] = list()
        self.typasmos: List[TypAsmo] = list()
        self.typcts: List[TypCt] = list()
        self.typfuses: List[TypFuse] = list()
        self.typcabs: List[TypCab] = list()
        self.typcabsys: List[TypCabsys] = list()
        self.typcons: List[TypCon] = list()
        self.typgeos: List[TypGeo] = list()
        self.typlnes: List[TypLne] = list()
        self.typtows: List[TypTow] = list()
        self.typsinds: List[TypSind] = list()
        self.typlods: List[TypLod] = list()
        self.typsyms: List[TypSym] = list()
        self.typtr2s: List[TypTr2] = list()
        self.typtr3s: List[TypTr3] = list()
        self.typtr4s: List[TypTr4] = list()
        self.typvts: List[TypVt] = list()

        self._CLASS_TO_LIST: Dict[Type[DGSElement], List[DGSElement]] = {
            General: self.generals,
            BlkDef: self.blkdefs,
            BlkDiv: self.blkdivs,
            BlkFrom: self.blkfroms,
            BlkGoto: self.blkgotos,
            BlkMul: self.blkmuls,
            BlkRef: self.blkrefs,
            BlkSig: self.blksigs,
            BlkSlot: self.blkslots,
            BlkSum: self.blksums,
            BlkSwt: self.blkswts,
            ChaRef: self.charefs,
            ChaVec: self.chavecs,
            ComLdf: self.comldfs,
            ElmComp: self.elmcomps,
            ElmDsl: self.elmdsls,
            ElmBranch: self.elmbranches,
            ElmAsm: self.elmasms,
            ElmCoup: self.elmcoups,
            ElmFeeder: self.elmfeeders,
            ElmGenstat: self.elmgenstats,
            # Alex review required: route each VSC table into its typed import collection.
            ElmVsc: self.elmvscs,
            ElmVscmono: self.elmvscmonos,
            ElmLne: self.elmlnes,
            ElmTow: self.elmtows,
            ElmZpu: self.elmzpus,
            ElmScap: self.elmscaps,
            ElmSind: self.elmsinds,
            ElmLnesec: self.elmlnesecs,
            ElmVac: self.elmvacs,
            ElmLod: self.elmlods,
            ElmLodlv: self.elmlodlvs,
            ElmLodlvp: self.elmlodlvps,
            ElmNet: self.elmnets,
            ElmPhi: self.elmphis,
            ElmShnt: self.elmshnts,
            ElmSvs: self.elmsvss,
            ElmSite: self.elmsites,
            ElmSubstat: self.elmsubstats,
            ElmSym: self.elmsyms,
            ElmTerm: self.elmterms,
            ElmTr2: self.elmtr2s,
            ElmTr3: self.elmtr3s,
            ElmTr4: self.elmtr4s,
            ElmXnet: self.elmxnets,
            ElmZone: self.elmzones,
            ElmArea: self.elmareas,
            IntFolder: self.intfolders,
            IntRef: self.intrefs,
            IntTemplate: self.inttemplates,
            IntGrf: self.intgrfs,
            IntGrfcon: self.intgrfcons,
            IntGrfgroup: self.intgrfgroups,
            IntGrfnet: self.intgrfnets,
            Matrix: self.matrixes,
            RelFuse: self.relfuses,
            StaCubic: self.stacubics,
            StaCt: self.stacts,
            StaImea: self.staimeas,
            StaPqmea: self.stapqmeas,
            StaSwitch: self.staswitchs,
            StaVmea: self.stavmeas,
            StaVt: self.stavts,
            TypSwitch: self.typswitches,
            TypAsmo: self.typasmos,
            TypCt: self.typcts,
            TypFuse: self.typfuses,
            TypCab: self.typcabs,
            TypCabsys: self.typcabsys,
            TypCon: self.typcons,
            TypGeo: self.typgeos,
            TypLne: self.typlnes,
            TypTow: self.typtows,
            TypSind: self.typsinds,
            TypLod: self.typlods,
            TypSym: self.typsyms,
            TypTr2: self.typtr2s,
            TypTr3: self.typtr3s,
            TypTr4: self.typtr4s,
            TypVt: self.typvts,
        }

        self.logger = Logger()

    def new_id(self) -> str:
        """

        :return:
        """
        self._id_counter += 1
        return str(self._id_counter)

    def get_all_elements_iter(self) -> Iterator[DGSElement]:
        """Iterate over every parsed DGS element in schema order.

        This public boundary lets import layers build exact FID indexes without
        reaching into the circuit's private class registry.

        :return: Iterator over all parsed DGS elements.
        """
        element_list: List[DGSElement]
        element: DGSElement
        for element_list in self._CLASS_TO_LIST.values():
            for element in element_list:
                yield element

    def add_element_cubicles(self, element_id: str, dgs_buses: List[ElmTerm]):
        """
        Add cubicles + their StaSwitch objects.
        IMPORTANT: Import expects StaSwitch.fold_id == StaCubic.ID.
        """
        for i, b in enumerate(dgs_buses):
            c = StaCubic()
            c.ID = self.new_id()
            c.loc_name = f"StaCubic_{c.ID}"
            c.obj_id = element_id
            c.obj_bus = i
            c.fold_id = b.ID
            c.it2p1 = 0
            c.it2p2 = 1
            c.it2p3 = 2
            self.stacubics.append(c)

            # Create the switch that belongs to this cubicle
            sw = StaSwitch()
            sw.ID = self.new_id()
            sw.loc_name = f"StaSwitch_{sw.ID}"
            sw.fold_id = c.ID  # points to StaCubic.ID
            sw.on_off = 1  # default closed
            sw.typ_id = ""
            sw.iUse = 0
            sw.for_name = ""
            sw.aUsage = "cbk"  # matches typical PF exports
            self.staswitchs.append(sw)

    def parse_dgs(self, path: str) -> None:
        """
        Parse a DGS file and populate the typed lists.
        """
        path2 = Path(path)
        current_cls: Optional[Type[DGSElement]] = None
        header_map: Dict[str, int] | None = None

        with path2.open("r", encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = raw_line.strip()

                if line == "" or line.startswith("*"):
                    # Empty line or comment
                    pass

                elif line.startswith("$$"):
                    # Header line
                    element_type, header_map = parse_header(line)
                    normalized_element_type: str
                    if element_type in ("ElmPhi__pll", "ElmPhi__Pll"):
                        # PowerFactory exposes the implementation suffix on
                        # some native PLL exports. Both names share the exact
                        # declarative ElmPhi row contract.
                        normalized_element_type = "ElmPhi"
                    else:
                        normalized_element_type = element_type
                    current_cls = self.ELEMENT_CLASS_BY_KIND.get(
                        normalized_element_type,
                        None,
                    )

                else:
                    # Data line
                    if current_cls is not None:
                        obj = current_cls.parse_line(line=line, header_map=header_map)

                        if obj is not None:
                            if isinstance(obj, ElmSind):
                                if header_map is not None:
                                    # Preserve whether the source declared the
                                    # enriched physical-resistance envelope so
                                    # invalid data cannot masquerade as legacy.
                                    obj.initial_resistance_column_declared = (
                                        "s:Rin" in header_map
                                    )
                                else:
                                    obj.initial_resistance_column_declared = False
                            else:
                                pass
                            objects_lst = self._CLASS_TO_LIST[current_cls]
                            objects_lst.append(obj)

    def write_dgs(self, path: str) -> None:
        """Write the circuit to a declarative DGS file.

        :param path: Destination DGS path.
        :return: None.
        """
        path2 = Path(path)
        elm_sind_resistance_declared: bool = (
            _elm_sind_initial_resistance_envelope_is_declared(
                elements=self.elmsinds,
            )
        )

        with path2.open("w", encoding="utf-8") as f:

            comment = "*" * 80 + "\n"
            comment += "* Created with VeraGrid\n"
            comment += "*" * 80 + "\n"
            f.write(comment + "\n")

            for cls in self._ELEMENT_CLASSES:
                objects: List[DGSElement] = self._CLASS_TO_LIST[cls]

                if len(objects) > 0:
                    output_properties: List[DgsProperty] = list()
                    prop: DgsProperty
                    for prop in cls.properties_list:
                        omit_legacy_resistance: bool = (
                                cls is ElmSind
                                and not elm_sind_resistance_declared
                                and prop.name == "s:Rin"
                        )
                        if omit_legacy_resistance:
                            pass
                        else:
                            output_properties.append(prop)

                    header = "$$" + cls.element_type + ";" + ";".join(
                        f"{prop.name}({prop.dgs_type})"
                        for prop in output_properties
                    )
                    f.write(header + "\n")

                    comment = "*" * 80 + "\n"
                    for prp in output_properties:
                        comment += f"* {prp.name}: {prp.dgs_type}: {prp.description}\n"

                    comment += "*" * 80
                    f.write(comment + "\n")

                    for obj in objects:
                        serialized_line: str = obj.to_dgs_line()
                        if cls is ElmSind and not elm_sind_resistance_declared:
                            serialized_parts: List[str] = _split_dgs_line(
                                serialized_line
                            )
                            output_parts: List[str] = list()
                            property_index: int
                            for property_index, prop in enumerate(
                                    cls.properties_list
                            ):
                                if prop.name == "s:Rin":
                                    pass
                                else:
                                    output_parts.append(
                                        serialized_parts[property_index]
                                    )
                            f.write(";".join(output_parts) + "\n")
                        else:
                            f.write(serialized_line + "\n")

                    f.write("\n")
