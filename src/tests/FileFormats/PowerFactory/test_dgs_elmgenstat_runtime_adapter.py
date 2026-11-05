from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import DynamicModelImport
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.Utils.Symbolic.symbolic import Var, Const
from VeraGridEngine.IO.dgs.dgs_to_blocks import (
    DgsDirectRootBuildResult,
    ElmCompInstanceEntry,
)
from VeraGridEngine.IO.dgs.dynamic_models.dgs_elmgenstat_runtime_adapter import (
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
    )
    adapted: RmsModelTemplate | None = build_dgs_elmgenstat_rms_runtime_template(
        template, clone_control_block=False, direct_result=direct,
    )
    assert adapted is not None
    assert importer.block_metadata == dict()
    host.rms_template = adapted
    assert importer.block_metadata == dict()
    importer.register_imported_rms_model_metadata(host, "ElmGenstat")
    assert importer.block_metadata == dict()
    assert host.rms_model is not adapted.block
