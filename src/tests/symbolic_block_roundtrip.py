"""Shared test fixtures for round trips through the symbolic archive parser."""

import copy
from typing import Any

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import BlockParser, BlockSaver
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.procedural_logic import ProceduralLogicCodec


def save_block_fixture(block: Block) -> tuple[dict[str, Any], BlockSaver]:
    """Save editable inline records alongside their canonical symbolic tables.

    :param block: Source model used by a persistence or migration test.
    :return: Independent root record and the saver containing its dependencies.
    """
    factory: VarFactory = VarFactory()
    owner: Block
    variables: list[Var]
    variable: Var
    # Tests often construct the template with a temporary factory. Rebuild its
    # complete registry, including declared startup variables absent from every
    # equation, before handing the model to the archive writer.
    for owner in block.get_all_blocks():
        for variables in (owner.state_vars, owner.algebraic_vars, owner.in_vars,
                          owner.out_vars, owner.reformulated_vars):
            for variable in variables:
                factory.get_vars_dict()[variable.non_mutable_uid] = variable
        for variable in owner.diff_vars:
            factory.get_diff_var_dict()[variable.non_mutable_uid] = variable
    saver: BlockSaver = BlockSaver(factory)
    saver.save_block(block, main=True)
    records: dict[int, dict[str, Any]] = copy.deepcopy(saver.get_blocks())
    record: dict[str, Any]
    # Inline children let legacy fixtures edit child contracts without losing
    # the UID-based archive representation of variables and expressions.
    for record in records.values():
        record["children"] = list(records[uid] for uid in record["children"])
    return records[block.uid], saver


def parse_saved_block(data: dict[str, Any], saver: BlockSaver,
                      procedural_logic_codec: ProceduralLogicCodec | None = None) -> Block:
    """Restore a single root using the same tables as the production archive.

    :param data: Root record, optionally edited to represent a historical format.
    :param saver: Variable, constant and connection tables for the root.
    :param procedural_logic_codec: Explicit decoder when the model declares logic.
    :return: The single root returned by BlockParser.parse_blocks().
    """
    parser: BlockParser = BlockParser(VarFactory(), procedural_logic_codec=procedural_logic_codec)
    parser.parse_references(saver.get_shared_references_to_save())
    parser.parse_consts(saver.get_const_to_save())
    parser.parse_vars(saver.get_vars_to_save())
    parser.parse_diff_vars(saver.get_diff_vars_to_save())
    parser.parse_connections(saver.get_connections_to_save())
    roots: list[Block] = parser.parse_blocks(
        blocks_data=list((data,)), main_block_uids=list((data["uid"],)),
    )
    assert len(roots) == 1
    return roots[0]


def roundtrip_block(block: Block,
                    procedural_logic_codec: ProceduralLogicCodec | None = None) -> Block:
    """Save and reconstruct a test model without the removed Block.parse API.

    :param block: Source block tree with live symbolic variables.
    :param procedural_logic_codec: Explicit decoder for declared procedural logic.
    :return: Restored root with its variables and symbolic dependencies.
    """
    data: dict[str, Any]
    saver: BlockSaver
    data, saver = save_block_fixture(block)
    return parse_saved_block(data, saver, procedural_logic_codec)
