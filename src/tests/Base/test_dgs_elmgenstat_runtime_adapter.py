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
    _install_protected_open_standard_equations,
    _install_regc_current_pll_equations,
    _resolve_constant_parameter,
    is_dgs_elmgenstat_direct_slot_contract,
)
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import _get_dgs_frame_equipment_slot_contracts
from VeraGridEngine.Utils.Symbolic.block import Block, DynamicModelContract, validate_dynamic_model_contract
from VeraGridEngine.Utils.Symbolic.symbolic import CmpOp, Comparison, Const, Var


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


def _build_protected_regc_pll() -> Block:
    """Build a WECC REGC PLL as PowerFactory exports it with protected equations.

    :return: Block with the public PLL surface and no equations.
    """
    pll: Block = Block(
        name="PLL",
        in_vars=list(Var(name=name) for name in ("ir", "ii", "ur", "ui", "u")),
        out_vars=list([Var(name="id"), Var(name="iq")]),
    )
    pll.event_dict = dict((Var(name=name), Const(value)) for name, value in (
        ("Kppll", 20.0), ("Kipll", 700.0), ("Vpllfrz", 0.0), ("wmax", 0.1), ("wmin", -0.1)))
    pll.init_eqs = dict([(Var(name="x0"), Const(0.0)), (Var(name="x1"), Const(0.0))])
    return pll


def test_restored_regc_pll_marks_the_elmgenstat_boundary_not_its_child() -> None:
    """Publish the restored REGC mode on the boundary contract only.

    The REGC mode is valid only next to the ElmGenstat adapter flag, so a
    marked child would be rejected by every persistence of the hierarchy.

    :return: None.
    """
    pll: Block = _build_protected_regc_pll()
    boundary_contract: DynamicModelContract = DynamicModelContract()

    assert _install_regc_current_pll_equations(block=pll, boundary_contract=boundary_contract)

    assert boundary_contract.dgs_open_standard_regc_current_pll
    assert boundary_contract.startup_final_init_replay_var_names == ["id", "iq"]
    assert not pll.dynamic_model_contract.dgs_open_standard_regc_current_pll
    assert pll.dynamic_model_contract.startup_final_init_replay_var_names == []
    assert pll.to_dict()["name"] == "PLL"


def test_macro_bound_regc_delay_resolves_to_the_instance_constant() -> None:
    """Follow ``BlkRef.sParams`` bindings to the ElmDsl constant.

    In GB the REGC_C voltage source receives ``Te`` as the parent macro
    parameter ``REGC_C__Te``, so a local-only check never finds a constant.

    :return: None.
    """
    local_delay: Var = Var(name="Te")
    macro_delay: Var = Var(name="REGC_C__Te")
    loop_a: Var = Var(name="a")
    loop_b: Var = Var(name="b")
    parameter_value_by_uid = dict([
        (local_delay.uid, macro_delay),
        (macro_delay.uid, Const(0.02)),
        (loop_a.uid, loop_b),
        (loop_b.uid, loop_a),
    ])

    resolved = _resolve_constant_parameter(expression=local_delay, parameter_value_by_uid=parameter_value_by_uid)

    assert isinstance(resolved, Const) and resolved.value == 0.02
    assert _resolve_constant_parameter(expression=loop_a, parameter_value_by_uid=parameter_value_by_uid) is None
    assert _resolve_constant_parameter(expression=Var(name="free"), parameter_value_by_uid=dict()) is None


def _build_protected_regc_voltage_source(delay: Var) -> Block:
    """Build a REGC_C voltage source as PowerFactory exports it with protected equations.

    :param delay: Enclosing macro parameter bound to the local ``Te``.
    :return: Block with the public voltage-source surface and no equations.
    """
    source: Block = Block(
        name="vol_stator_voltage_REGC_C",
        in_vars=list(Var(name=name) for name in ("ur", "ui", "idref", "iqref", "is_blocked")),
        out_vars=list([Var(name="ur_ref"), Var(name="ui_ref")]),
    )
    source.event_dict = dict([(Var(name="Te"), delay), (Var(name="re"), Const(0.0)), (Var(name="xe"), Const(0.1))])
    source.init_eqs = dict([(Var(name="x_lpf_d"), Const(0.0)), (Var(name="x_lpf_q"), Const(0.0))])
    return source


def test_regc_c_boundary_accepts_both_restored_modes() -> None:
    """Restore a REGC_C PLL and its macro-bound voltage source on one boundary.

    The voltage source receives ``Te`` from the enclosing macro, so it is
    restored only through the hierarchy parameter bindings. Both modes and the
    replay names of both installers are published on the boundary contract,
    which validates and persists next to the ElmGenstat adapter flag.

    :return: None.
    """
    macro_delay: Var = Var(name="REGC_C__Te")
    pll: Block = _build_protected_regc_pll()
    source: Block = _build_protected_regc_voltage_source(delay=macro_delay)
    regc: Block = Block(name="REGC_C", children=list([pll, source]))
    regc.event_dict = dict([(macro_delay, Const(0.02))])
    wrapper: Block = Block(name="ElmGenstat", children=list([regc]))
    contract: DynamicModelContract = wrapper.dynamic_model_contract

    assert _install_protected_open_standard_equations(block=regc, boundary_contract=contract) == 2

    assert len(source.state_eqs) == 2
    assert contract.dgs_open_standard_regc_current_pll and contract.dgs_open_standard_regc_voltage_source
    assert contract.startup_final_init_replay_var_names == ["id", "iq", "x_lpf_d", "x_lpf_q", "ur_ref", "ui_ref"]
    for child in (regc, pll, source):
        assert not child.dynamic_model_contract.dgs_open_standard_regc_current_pll
        assert not child.dynamic_model_contract.dgs_open_standard_regc_voltage_source
        assert child.dynamic_model_contract.startup_final_init_replay_var_names == []
    contract.dgs_elmgenstat_runtime_adapter = True
    contract.dgs_equipment_owned_signal_names = list(["id", "iq"])
    contract.explicit_init_excluded_var_names = list(["x0"])

    validate_dynamic_model_contract(block=wrapper)
    restored: Block = Block.parse(data=wrapper.to_dict())

    assert restored.dynamic_model_contract.dgs_open_standard_regc_current_pll
    assert restored.dynamic_model_contract.dgs_open_standard_regc_voltage_source
    assert restored.dynamic_model_contract.startup_final_init_replay_var_names == list(
        contract.startup_final_init_replay_var_names)
