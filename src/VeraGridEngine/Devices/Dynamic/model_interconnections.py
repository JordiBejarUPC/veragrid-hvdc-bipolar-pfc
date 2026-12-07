"""Create interconnection ports using the existing VarFactory connection graph."""
from __future__ import annotations

from VeraGridEngine.Devices.Diagrams.block_diagram import BlockDiagramNode
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Parents.dynamic_parent import DynamicDevice
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_var_uid
from VeraGridEngine.enumerations import BlockType


def get_interconnection_input_blocks(root: Block) -> list[Block]:
    """Collect publisher blocks identified by their persisted diagram type.

    The normal ``Block`` class deliberately has no GUI-specific subtype. The
    owning diagram therefore remains the authoritative place where an ordinary
    symbolic child is identified as an interconnection input.

    :param root: RMS model hierarchy to inspect.
    :return: Unique interconnection input blocks in hierarchy and diagram order.
    """
    all_blocks: list[Block] = list(root.get_all_blocks())
    blocks_by_uid: dict[int, Block] = dict()
    block: Block
    for block in all_blocks:
        blocks_by_uid[block.uid] = block

    publishers: list[Block] = list()
    publisher_uids: set[int] = set()
    owner: Block
    node: BlockDiagramNode
    for owner in all_blocks:
        for node in owner.diagram.node_data.values():
            if node.tpe == BlockType.INTERCONNECTION_IN.name:
                publisher: Block | None = blocks_by_uid.get(node.device_uid, None)
                if publisher is not None and publisher.uid not in publisher_uids:
                    publishers.append(publisher)
                    publisher_uids.add(publisher.uid)
                else:
                    pass
            else:
                pass
    return publishers


def get_interconnection_variables(device: DynamicDevice) -> list[Var]:
    """Collect outputs published by interconnection inputs of one RMS model.

    :param device: Static device supplying its dynamic variables.
    :return: Unique published variables in block and port order.
    """
    variables: list[Var] = list()
    seen: set[int] = set()
    publisher: Block
    variable: Var
    for publisher in get_interconnection_input_blocks(root=device.rms_model):
        for variable in publisher.out_vars:
            if variable.non_mutable_uid not in seen:
                seen.add(variable.non_mutable_uid)
                variables.append(variable)
            else:
                pass
    return variables


def get_published_output_names(input_variables: list[Var]) -> list[str]:
    """Name every published output after its paired input.

    The ``_out`` suffix keeps the signal recognizable wherever the output is
    shown or reused, while the two variables of one pair never share a name.

    :param input_variables: Inputs of one interconnection input block, in port order.
    :return: Output name for each input, in the same order.
    """
    names: list[str] = list()
    input_variable: Var
    for input_variable in input_variables:
        names.append(f"{input_variable.name}_out")
    return names


def build_interconnection_input_block(var_factory: VarFactory, input_count: int) -> Block:
    """Build an ordinary algebraic block that publishes local input signals.

    Every input owns one algebraic output and one residual equation
    ``0 = input - output``. The outputs remain part of the symbolic block so
    another device can reference them, while the graphics layer hides their
    local ports. Outputs are named by :func:`get_published_output_names`; the
    editor keeps those names in step when an input is wired or renamed.

    :param var_factory: Factory receiving the generated variables.
    :param input_count: Requested number of published signal pairs.
    :return: Non-decomposable interconnection input block with at least one pair.
    """
    resolved_input_count: int = max(1, input_count)
    inputs: list[Var] = list()
    outputs: list[Var] = list()
    equations: list[Expr] = list()
    port_index: int
    for port_index in range(resolved_input_count):
        inputs.append(var_factory.add_var(f"inter_in_{port_index + 1}"))

    # Each output is created after its input so it can take the input's name.
    output_name: str
    for port_index, output_name in enumerate(get_published_output_names(inputs)):
        output_variable: Var = var_factory.add_var(output_name)
        outputs.append(output_variable)
        equations.append(inputs[port_index] - output_variable)

    return Block(
        algebraic_vars=outputs,
        algebraic_eqs=equations,
        in_vars=inputs,
        out_vars=outputs,
        name="Interconnection in",
        is_decomposable=False,
    )


def add_interconnection_block(root: Block, var_factory: VarFactory, device: DynamicDevice | None,
                              variables: list[Var], x: float = 0.0, y: float = 0.0) -> Block:
    """Create a measurement-like output block and its diagram node without Qt.

    Outputs reuse the source UIDs through ordinary factory connections. They
    introduce no equations or states and need no runtime resolution phase.

    :param root: Receiving model container.
    :param var_factory: Factory owning the receiver's working variables.
    :param device: Source device, absent for an unconfigured library item.
    :param variables: Selected variables from the source model.
    :param x: Initial diagram x coordinate.
    :param y: Initial diagram y coordinate.
    :return: Child block registered in the model and its diagram.
    """
    # The source device is shown inside the block by the editor, so the name
    # only identifies the block kind.
    block: Block = Block(name="Interconnection out", is_decomposable=False)
    known_variables: dict[int, Var] = dict(var_factory.get_vars_dict())
    known_variables.update(var_factory.get_diff_var_dict())
    source: Var
    for source in variables:
        # Register an isolated source copy when working in the editor factory.
        # Keeping its stable identity lets the existing connection graph survive
        # editor acceptance and ordinary template materialization.
        incoming: Var | None = duplicate_var_uid(var_factory, known_variables, source)
        if incoming is None:
            raise ValueError("Interconnection source cannot be empty")
        else:
            pass
        output: Var = var_factory.add_var(name=source.name, reference=source.ref)
        var_factory.add_network_connection(var_to_subs=output, incoming_var=incoming)
        block.out_vars.append(output)
    root.add(block)
    root.diagram.add_node(name=block.name, x=x, y=y, tpe=BlockType.INTERCONNECTION.name,
                          device_uid=block.uid, api_object_name="" if device is None else device.idtag)
    return block
