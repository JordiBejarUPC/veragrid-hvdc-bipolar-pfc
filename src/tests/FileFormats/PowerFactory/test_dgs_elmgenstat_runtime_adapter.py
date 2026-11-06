from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import BlkSig
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import DynamicModelImport
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.Utils.Symbolic.symbolic import CmpOp, Comparison, Var, Const
from VeraGridEngine.IO.dgs.dgs_to_blocks import (
    DgsDirectRootBuildResult,
    ElmCompInstanceEntry,
    _build_dgs_equipment_slot_port_block,
    _connect_direct_root_graphical_signals,
)
from VeraGridEngine.IO.dgs.dynamic_models.dgs_elmgenstat_runtime_adapter import (
    _collect_unowned_named_references,
    _find_direct_elmgenstat_current_reference_pair,
    is_dgs_elmgenstat_direct_slot_contract,
    build_dgs_elmgenstat_rms_runtime_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block


def _build_elmgenstat_direct_result(
        slot_inputs: list[str],
) -> DgsDirectRootBuildResult:
    """Build one transient direct ElmGenstat relation for contract tests.

    :param slot_inputs: Exact signals consumed by the equipment slot.
    :return: Direct conversion result with one resolved static generator.
    """
    entry: ElmCompInstanceEntry = ElmCompInstanceEntry(
        slot_id="generator_slot",
        slot_name="Static generator",
        element_id="generator_fid",
        element_name="Generator",
        element_kind="ElmGenstat",
        element_outserv=0,
        type_id=None,
        type_name=None,
        slot_inputs=slot_inputs,
        slot_reference_is_resolved=True,
        element_reference_is_resolved=True,
    )
    return DgsDirectRootBuildResult(
        root_block=Block(),
        child_block_by_slot_id=dict(),
        graphical_tree_by_slot_id=dict(),
        direct_entries=list([entry]),
    )


def test_elmgenstat_slot_contract_accepts_current_reference_pair() -> None:
    """Recognize a complete PowerFactory static-generator slot.

    :return: None.
    """
    direct_result: DgsDirectRootBuildResult = _build_elmgenstat_direct_result(
        slot_inputs=list(["id_ref;iq_ref"]),
    )
    assert is_dgs_elmgenstat_direct_slot_contract(direct_result=direct_result)


def test_elmgenstat_slot_contract_rejects_incomplete_reference_pair() -> None:
    """Reject a static-generator slot without its reactive-current input.

    :return: None.
    """
    direct_result: DgsDirectRootBuildResult = _build_elmgenstat_direct_result(
        slot_inputs=list(["id_ref"]),
    )
    assert not is_dgs_elmgenstat_direct_slot_contract(direct_result=direct_result)


def _build_pure_injection_adapter() -> tuple[RmsModelTemplate | None, Var, Var]:
    """Build the wrapper of a controller that only commands the two currents.

    :return: Adapted template, and the active and reactive command variables.
    """
    active: Var = Var("id_ref")
    reactive: Var = Var("iq_ref")
    controller: Block = Block(out_vars=list((active, reactive)),
                              algebraic_vars=list((active, reactive)),
                              algebraic_eqs=list((active - Const(1.0), reactive)),
                              init_eqs=dict(((active, Const(1.0)), (reactive, Const(0.0)))))
    template: RmsModelTemplate = RmsModelTemplate(name="Controller")
    template.block = controller
    direct: DgsDirectRootBuildResult = _build_elmgenstat_direct_result(list(("id_ref;iq_ref",)))
    controller_entry: ElmCompInstanceEntry = ElmCompInstanceEntry(
        slot_id="controller", slot_name="Controller", element_id="control_fid", element_name="Controller",
        element_kind="ElmDsl", element_outserv=0, type_id="control_type", type_name="Control type",
        slot_outputs=list(("id_ref;iq_ref",)), slot_reference_is_resolved=True,
        element_reference_is_resolved=True,
    )
    direct = DgsDirectRootBuildResult(
        root_block=controller, child_block_by_slot_id=dict((("controller", controller),)),
        graphical_tree_by_slot_id=dict(), direct_entries=list((direct.direct_entries[0], controller_entry)),
        equipment_block_by_slot_id=dict((("generator_slot", Block(in_vars=list((active, reactive)))),)),
    )
    adapted: RmsModelTemplate | None = build_dgs_elmgenstat_rms_runtime_template(
        template, clone_control_block=False, direct_result=direct,
    )
    return adapted, active, reactive


def test_elmgenstat_does_not_register_unused_import_metadata() -> None:
    """Build a pure injection adapter and register its concrete instance later.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    host: Generator = Generator(name="Injection")
    grid.add_generator(bus=bus, api_obj=host)
    importer: DynamicModelImport = DynamicModelImport(DgsCircuit(), grid, DynamicSimulationMode.RMS, Logger())
    adapted, _, _ = _build_pure_injection_adapter()
    assert adapted is not None
    assert importer.block_metadata == dict()
    host.rms_template = adapted
    assert importer.block_metadata == dict()
    importer.register_imported_rms_model_metadata(host, "ElmGenstat")
    assert importer.block_metadata == dict()
    assert host.rms_model is not adapted.block


def test_elmgenstat_wrapper_seeds_active_command_from_p_and_reactive_from_q() -> None:
    """Keep each current command on its own power at initialization.

    :return: None.
    """
    adapted, active, reactive = _build_pure_injection_adapter()
    assert adapted is not None
    active_seed: str = str(adapted.block.init_eqs[active])
    reactive_seed: str = str(adapted.block.init_eqs[reactive])
    assert "Pg" in active_seed and "Qg" not in active_seed
    assert "Qg" in reactive_seed and "Pg" not in reactive_seed


GB_REGC_CABLES: list[tuple[str, int, str, int]] = list(
    ("regc_slot", ordinal, "generator_slot", ordinal) for ordinal in range(4)
)


def _wire_regc_to_generator(
        generator_inputs: str,
        generator_outputs: str,
        cables: list[tuple[str, int, str, int]],
) -> tuple[DgsDirectRootBuildResult, list[Var]]:
    """Wire a GB-like REGC controller to one ElmGenstat slot through BlkSig cables.

    The REGC block orders its outputs ``iqref, ur_ref, ui_ref, idref`` while its
    slot declares ``ur_ref, ui_ref, idref, iqref``; it also consumes ``xspeed``.

    :param generator_inputs: Comma-separated generator slot inputs.
    :param generator_outputs: Comma-separated generator slot outputs.
    :param cables: (source slot, output ordinal, consumer slot, input ordinal).
    :return: Direct result with the generator ports, and the REGC outputs.
    """
    controller_outputs: list[Var] = list(
        Var(name=name) for name in ("iqref", "ur_ref", "ui_ref", "idref")
    )
    controller_entry: ElmCompInstanceEntry = ElmCompInstanceEntry(
        slot_id="regc_slot",
        slot_name="Gen-Con Model",
        element_id="regc_fid",
        element_name="REGC",
        element_kind="ElmDsl",
        element_outserv=0,
        type_id=None,
        type_name=None,
        slot_outputs=list(["ur_ref,ui_ref,idref,iqref"]),
        slot_inputs=list(["xspeed"]),
        slot_reference_is_resolved=True,
        element_reference_is_resolved=True,
    )
    generator_slot_outputs: list[str] | None = None
    if generator_outputs != "":
        generator_slot_outputs = list([generator_outputs])
    else:
        pass
    generator_entry: ElmCompInstanceEntry = ElmCompInstanceEntry(
        slot_id="generator_slot",
        slot_name="Generator",
        element_id="generator_fid",
        element_name="Generator",
        element_kind="ElmGenstat",
        element_outserv=0,
        type_id=None,
        type_name=None,
        slot_inputs=list([generator_inputs]),
        slot_outputs=generator_slot_outputs,
        slot_reference_is_resolved=True,
        element_reference_is_resolved=True,
    )
    controller_block: Block = Block(
        name="REGC",
        in_vars=list([Var(name="xspeed")]),
        out_vars=list(controller_outputs),
    )
    port_block: Block | None = _build_dgs_equipment_slot_port_block(
        entry=generator_entry
    )
    assert port_block is not None
    circuit: DgsCircuit = DgsCircuit()
    source_slot: str
    output_ordinal: int
    consumer_slot: str
    input_ordinal: int
    for source_slot, output_ordinal, consumer_slot, input_ordinal in cables:
        cable: BlkSig = BlkSig()
        cable.inodfrom = output_ordinal
        cable.iconfrom = 2
        cable.inodto = input_ordinal
        cable.iconto = 1
        cable.pnodfrom = source_slot
        cable.pnodto = consumer_slot
        circuit.blksigs.append(cable)
    _connect_direct_root_graphical_signals(
        circuit=circuit,
        direct_entries=list([controller_entry, generator_entry]),
        child_block_by_slot_id=dict([("regc_slot", controller_block), ("generator_slot", port_block)]),
    )
    direct_result: DgsDirectRootBuildResult = DgsDirectRootBuildResult(
        root_block=Block(),
        child_block_by_slot_id=dict([("regc_slot", controller_block)]),
        graphical_tree_by_slot_id=dict(),
        direct_entries=list([controller_entry, generator_entry]),
        equipment_block_by_slot_id=dict([("generator_slot", port_block)]),
    )
    return direct_result, controller_outputs


def test_elmgenstat_ports_take_current_commands_by_blksig_ordinal() -> None:
    """Wire the REGC commands to the ElmGenstat ports by cable ordinal.

    Neither labels (``idref`` versus ``id_ref``) nor block positions match, so
    only the declared slot signals give the right pair.

    :return: None.
    """
    direct_result, controller_outputs = _wire_regc_to_generator(
        generator_inputs="u1r_in,u1i_in,id_ref,iq_ref",
        generator_outputs="",
        cables=GB_REGC_CABLES,
    )
    active_command, reactive_command = _find_direct_elmgenstat_current_reference_pair(
        direct_result=direct_result,
    )
    assert active_command is controller_outputs[3]
    assert reactive_command is controller_outputs[0]


def test_elmgenstat_ports_reject_an_unsupported_cabled_model_input() -> None:
    """Reject a generator whose PLL angle input is cabled (not built here).

    :return: None.
    """
    direct_result, _ = _wire_regc_to_generator(
        generator_inputs="cosref,u1i_in,id_ref,iq_ref",
        generator_outputs="",
        cables=GB_REGC_CABLES,
    )
    assert _find_direct_elmgenstat_current_reference_pair(direct_result=direct_result) == (None, None)


def test_elmgenstat_ports_reject_an_open_current_command() -> None:
    """Reject a generator whose reactive current command has no cable.

    :return: None.
    """
    direct_result, _ = _wire_regc_to_generator(
        generator_inputs="u1r_in,u1i_in,id_ref,iq_ref",
        generator_outputs="",
        cables=GB_REGC_CABLES[:3],
    )
    assert _find_direct_elmgenstat_current_reference_pair(direct_result=direct_result) == (None, None)




def test_named_references_include_limfix_inequalities() -> None:
    """Find an equipment signal used only by a ``limfix`` inequality.

    :return: None.
    """
    measurement: Var = Var(name="Pe")
    block: Block = Block(name="controller")
    block.inequalities.append(Comparison(measurement, CmpOp.GT, 0.0))
    assert _collect_unowned_named_references(block=block, signal_name="Pe") == [measurement]


def test_slot_that_feeds_signals_back_keeps_its_controller_names() -> None:
    """Give ports only to a slot that just receives commands.

    :return: None.
    """
    entry: ElmCompInstanceEntry = _build_elmgenstat_direct_result(list(("id_ref;iq_ref",))).direct_entries[0]
    port_block: Block | None = _build_dgs_equipment_slot_port_block(entry=entry)
    assert port_block is not None
    assert [var.name for var in port_block.in_vars] == list(("id_ref", "iq_ref"))
    assert len(port_block.out_vars) == 0

    entry.slot_outputs = list(("bsvs",))
    assert _build_dgs_equipment_slot_port_block(entry=entry) is None
