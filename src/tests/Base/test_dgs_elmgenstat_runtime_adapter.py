from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import BlkSig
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
)
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import _get_dgs_frame_equipment_slot_contracts
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import CmpOp, Comparison, Var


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
        entry=generator_entry,
        contract=_get_dgs_frame_equipment_slot_contracts()["ElmGenstat"],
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


def _get_gb_regc_cables() -> list[tuple[str, int, str, int]]:
    """Return the four GB REGC-to-generator cables, ordinal to ordinal.

    :return: Cable tuples.
    """
    return list(("regc_slot", ordinal, "generator_slot", ordinal) for ordinal in range(4))


def test_elmgenstat_ports_take_current_commands_by_blksig_ordinal() -> None:
    """Wire the REGC commands to the ElmGenstat ports by cable ordinal.

    Neither labels (``idref`` versus ``id_ref``) nor block positions match, so
    only the declared slot signals give the right pair.

    :return: None.
    """
    direct_result, controller_outputs = _wire_regc_to_generator(
        generator_inputs="u1r_in,u1i_in,id_ref,iq_ref",
        generator_outputs="",
        cables=_get_gb_regc_cables(),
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
        cables=_get_gb_regc_cables(),
    )
    assert _find_direct_elmgenstat_current_reference_pair(direct_result=direct_result) == (None, None)


def test_elmgenstat_ports_reject_an_open_current_command() -> None:
    """Reject a generator whose reactive current command has no cable.

    :return: None.
    """
    direct_result, _ = _wire_regc_to_generator(
        generator_inputs="u1r_in,u1i_in,id_ref,iq_ref",
        generator_outputs="",
        cables=_get_gb_regc_cables()[:3],
    )
    assert _find_direct_elmgenstat_current_reference_pair(direct_result=direct_result) == (None, None)


def test_elmgenstat_ports_reject_outputs_feeding_a_controller() -> None:
    """Reject a generator whose unproduced speed output feeds the controller.

    :return: None.
    """
    direct_result, _ = _wire_regc_to_generator(
        generator_inputs="u1r_in,u1i_in,id_ref,iq_ref",
        generator_outputs="xspeed",
        cables=_get_gb_regc_cables() + list([("generator_slot", 0, "regc_slot", 0)]),
    )
    assert _find_direct_elmgenstat_current_reference_pair(direct_result=direct_result) == (None, None)


def test_elmgenstat_slot_outside_its_contract_gets_no_ports() -> None:
    """Leave a generator slot unwired when it declares a non-TechRef signal.

    :return: None.
    """
    entry: ElmCompInstanceEntry = ElmCompInstanceEntry(
        slot_id="generator_slot",
        slot_name="Generator",
        element_id="generator_fid",
        element_name="Generator",
        element_kind="ElmGenstat",
        element_outserv=0,
        type_id=None,
        type_name=None,
        slot_inputs=list(["id_ref,iq_ref,idref"]),
        slot_reference_is_resolved=True,
        element_reference_is_resolved=True,
    )
    assert _build_dgs_equipment_slot_port_block(
        entry=entry,
        contract=_get_dgs_frame_equipment_slot_contracts()["ElmGenstat"],
    ) is None


def test_named_references_include_limfix_inequalities() -> None:
    """Find an equipment signal used only by a ``limfix`` inequality.

    :return: None.
    """
    measurement: Var = Var(name="Pe")
    block: Block = Block(name="controller")
    block.inequalities.append(Comparison(measurement, CmpOp.GT, 0.0))
    assert _collect_unowned_named_references(block=block, signal_name="Pe") == [measurement]
