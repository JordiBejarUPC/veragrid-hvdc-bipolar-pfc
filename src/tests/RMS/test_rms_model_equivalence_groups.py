"""Exercise real model grouping with shared inputs and complete UID mappings."""
from VeraGridEngine.Devices.Branches.switch import Switch
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Utils.rms_models_types import build_equivalence_classes_dict
from VeraGridEngine.Utils.Symbolic.block import Block, compare_n_blocks_structurally
from VeraGridEngine.Utils.Symbolic.symbolic import Var


def test_variable_alignments_remain_in_their_model_group() -> None:
    """Keep a shared external input's peers scoped to each real model class.

    :return: None.
    """
    shared: Var = Var('shared')
    index: int
    outputs: list[Var] = list(Var('output') for index in range(5))
    blocks: list[Block] = list()
    output: Var
    for index, output in enumerate(outputs):
        gain: float = 1.0 if index < 2 else 2.0
        blocks.append(Block(in_vars=list((shared,)), algebraic_vars=list((output,)),
                            algebraic_eqs=list((output - gain * shared,))))
    groups: dict[int, list[int]]
    alignments: dict[int, dict[int, list[int]]]
    groups, alignments = compare_n_blocks_structurally(blocks, by_class=True)
    assert groups == dict(((blocks[0].uid, list((blocks[1].uid,))),
                           (blocks[2].uid, list((blocks[3].uid, blocks[4].uid)))))
    assert alignments[blocks[0].uid][shared.uid] == list((shared.uid,))
    assert alignments[blocks[2].uid][shared.uid] == list((shared.uid, shared.uid))
    assert alignments[blocks[0].uid][outputs[0].uid] == list((outputs[1].uid,))
    assert alignments[blocks[2].uid][outputs[2].uid] == list((outputs[3].uid, outputs[4].uid))


def test_partial_dependency_alignment_does_not_merge_models() -> None:
    """Reject identical equation shapes with different dependency sharing.

    :return: None.
    """
    a: Var = Var('a')
    b: Var = Var('b')
    c: Var = Var('c')
    d: Var = Var('d')
    anchor: Var = Var('anchor')
    x: Var = Var('x')
    y: Var = Var('y')
    z: Var = Var('z')
    peer_anchor: Var = Var('peer_anchor')
    first: Block = Block(algebraic_vars=list((a, b, c, d, anchor)),
                         algebraic_eqs=list((a - b, c - d, anchor * 3.0)))
    second: Block = Block(algebraic_vars=list((x, y, z, peer_anchor)),
                          algebraic_eqs=list((x - x, y - z, peer_anchor * 3.0)))
    groups: dict[int, list[int]]
    alignments: dict[int, dict[int, list[int]]]
    groups, alignments = compare_n_blocks_structurally(list((first, second)), by_class=True)
    assert groups == dict(((first.uid, list()), (second.uid, list())))
    assert alignments == dict()


def test_switch_model_receives_a_vectorized_category() -> None:
    """Include a physical switch in the same category ownership used by RMS.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    source: Bus = Bus(name='Source')
    target: Bus = Bus(name='Target')
    grid.add_bus(source)
    grid.add_bus(target)
    connector: Switch = Switch(bus_from=source, bus_to=target)
    power: Var = Var('power')
    connector.rms_model = Block(algebraic_vars=list((power,)), algebraic_eqs=list((power,)))
    grid.add_switch(connector)
    groups, variables, composition, owners = build_equivalence_classes_dict(grid)
    assert connector.rms_model.uid in groups
    assert connector.rms_model.uid in owners[connector.rms_model.uid]
