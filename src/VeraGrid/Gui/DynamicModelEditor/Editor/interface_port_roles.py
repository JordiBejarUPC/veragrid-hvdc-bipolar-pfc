# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Classify the interface nodes of a dynamic block diagram.

A block diagram can contain two very different kinds of interface node:

* **Network boundaries** of a device root: the grouped measurement block and
  the output block that couple the device model with the grid. They are
  persisted as ``INPUT_CONN``/``OUTPUT_CONN`` or ``MEASUREMENTS_*`` nodes and
  are edited with the measurements dialog.
* **Block ports** of a nested block: one node per public input or output
  variable of the block being edited (for example ``input0`` of a Generic
  block). They are persisted as ``BLOCK_INPUT``/``BLOCK_OUTPUT`` nodes and only
  represent a connection to the parent diagram.

Older diagrams stored nested block ports with the network-boundary types.
This module provides the single place that decides the role of a node and the
in-place migration of those legacy nodes. It deliberately has no Qt
dependency so it can be used by the editor and by tests alike.
"""
from __future__ import annotations

from enum import Enum
from typing import List, TYPE_CHECKING

from VeraGridEngine.enumerations import BlockType

if TYPE_CHECKING:
    from VeraGridEngine.Devices.Diagrams.block_diagram import BlockDiagram, BlockDiagramNode
    from VeraGridEngine.Utils.Symbolic.block import Block
    from VeraGridEngine.Utils.Symbolic.symbolic import Var


class InterfaceNodeRole(Enum):
    """Role of one diagram node with respect to the edited block interface."""

    NONE = "none"
    NETWORK_BOUNDARY = "network_boundary"
    BLOCK_INPUT_PORT = "block_input_port"
    BLOCK_OUTPUT_PORT = "block_output_port"


LEGACY_CONNECTION_NODE_TYPES: frozenset[str] = frozenset((
    BlockType.INPUT_CONN.name,
    BlockType.OUTPUT_CONN.name,
))

BLOCK_PORT_NODE_TYPES: frozenset[str] = frozenset((
    BlockType.BLOCK_INPUT.name,
    BlockType.BLOCK_OUTPUT.name,
))

INPUT_INTERFACE_NODE_TYPES: frozenset[str] = frozenset((
    BlockType.INPUT_CONN.name,
    BlockType.BLOCK_INPUT.name,
))

OUTPUT_INTERFACE_NODE_TYPES: frozenset[str] = frozenset((
    BlockType.OUTPUT_CONN.name,
    BlockType.BLOCK_OUTPUT.name,
))

INTERFACE_SHELL_NODE_TYPES: frozenset[str] = INPUT_INTERFACE_NODE_TYPES | OUTPUT_INTERFACE_NODE_TYPES


def get_block_port_node_type(is_input: bool) -> str:
    """Return the persisted node type of one nested block port.

    :param is_input: Whether the port is a public input of the edited block.
    :return: ``BLOCK_INPUT`` or ``BLOCK_OUTPUT`` node type name.
    """
    if is_input:
        return BlockType.BLOCK_INPUT.name
    else:
        return BlockType.BLOCK_OUTPUT.name


def get_interface_node_type(block_type: BlockType, is_root_editor: bool) -> str:
    """Return the node type to persist for one individual interface shell.

    Device roots keep the historical network-boundary types, while nested
    editors persist explicit block-port types.

    :param block_type: ``INPUT_CONN`` or ``OUTPUT_CONN`` shell direction.
    :param is_root_editor: Whether the shell belongs to a device root diagram.
    :return: Node type name to store in the diagram.
    """
    if is_root_editor:
        return block_type.name
    elif block_type == BlockType.INPUT_CONN:
        return BlockType.BLOCK_INPUT.name
    elif block_type == BlockType.OUTPUT_CONN:
        return BlockType.BLOCK_OUTPUT.name
    else:
        return block_type.name


def is_input_interface_node_type(node_type: str) -> bool:
    """Return whether a node type represents an inward interface shell.

    :param node_type: Persisted diagram node type.
    :return: ``True`` for ``INPUT_CONN`` and ``BLOCK_INPUT``.
    """
    return node_type in INPUT_INTERFACE_NODE_TYPES


def is_output_interface_node_type(node_type: str) -> bool:
    """Return whether a node type represents an outward interface shell.

    :param node_type: Persisted diagram node type.
    :return: ``True`` for ``OUTPUT_CONN`` and ``BLOCK_OUTPUT``.
    """
    return node_type in OUTPUT_INTERFACE_NODE_TYPES


def _contains_variable(variables: List["Var"], candidate: "Var") -> bool:
    """Return whether a variable list contains one variable identity.

    :param variables: Variables owned by the edited block interface.
    :param candidate: Variable exposed by one shell.
    :return: ``True`` when the identity or its stable UID matches.
    """
    variable: "Var"
    for variable in variables:
        if variable is candidate or variable.non_mutable_uid == candidate.non_mutable_uid:
            return True
        else:
            pass
    return False


def is_block_port_shell(block_model: "Block | None", is_input: bool) -> bool:
    """Return whether a block has the shape of one nested port shell.

    A port shell carries exactly one variable in the port direction and no
    symbolic content of its own.

    :param block_model: Candidate shell block.
    :param is_input: Whether the shell represents a public input.
    :return: ``True`` for a single-variable shell without equations.
    """
    if block_model is None:
        return False
    elif is_input and not (len(block_model.out_vars) == 1 and len(block_model.in_vars) == 0):
        return False
    elif not is_input and not (len(block_model.in_vars) == 1 and len(block_model.out_vars) == 0):
        return False
    elif len(block_model.children) > 0:
        return False
    elif len(block_model.state_vars) > 0 or len(block_model.algebraic_vars) > 0:
        return False
    elif len(block_model.state_eqs) > 0 or len(block_model.algebraic_eqs) > 0:
        return False
    else:
        return True


def classify_interface_node(node_type: str,
                            block_model: "Block | None",
                            is_root_editor: bool) -> InterfaceNodeRole:
    """Decide the interface role of one diagram node.

    :param node_type: Persisted diagram node type.
    :param block_model: Symbolic block represented by the node, when found.
    :param is_root_editor: Whether the diagram is the top level of a device model.
    :return: Interface role of the node.
    """
    if node_type == BlockType.BLOCK_INPUT.name:
        if is_block_port_shell(block_model, is_input=True):
            return InterfaceNodeRole.BLOCK_INPUT_PORT
        else:
            return InterfaceNodeRole.NONE
    elif node_type == BlockType.BLOCK_OUTPUT.name:
        if is_block_port_shell(block_model, is_input=False):
            return InterfaceNodeRole.BLOCK_OUTPUT_PORT
        else:
            return InterfaceNodeRole.NONE
    elif node_type in LEGACY_CONNECTION_NODE_TYPES:
        is_input: bool = node_type == BlockType.INPUT_CONN.name
        if not is_root_editor and is_block_port_shell(block_model, is_input=is_input):
            # Legacy nested diagrams persisted block ports with the device
            # boundary types; their shape and editor level identify them.
            if is_input:
                return InterfaceNodeRole.BLOCK_INPUT_PORT
            else:
                return InterfaceNodeRole.BLOCK_OUTPUT_PORT
        else:
            return InterfaceNodeRole.NETWORK_BOUNDARY
    elif node_type.startswith("MEASUREMENTS_"):
        return InterfaceNodeRole.NETWORK_BOUNDARY
    else:
        return InterfaceNodeRole.NONE


def is_block_port_role(role: InterfaceNodeRole) -> bool:
    """Return whether a role identifies a nested block port.

    :param role: Interface role.
    :return: ``True`` for block input and output ports.
    """
    return role in (InterfaceNodeRole.BLOCK_INPUT_PORT, InterfaceNodeRole.BLOCK_OUTPUT_PORT)


def _find_direct_child(owner: "Block", node_key: int, node: "BlockDiagramNode") -> "Block | None":
    """Resolve a diagram node to one direct child of its owner.

    :param owner: Block owning the diagram.
    :param node_key: Key of the node in ``owner.diagram.node_data``.
    :param node: Diagram node.
    :return: Direct child represented by the node, or ``None``.
    """
    child: "Block"
    for child in owner.children:
        if child.uid == node.device_uid or child.uid == node_key:
            return child
        else:
            pass
    return None


def migrate_legacy_block_port_nodes(owner: "Block") -> int:
    """Convert legacy nested port nodes of one block diagram in place.

    Only ``INPUT_CONN``/``OUTPUT_CONN`` nodes whose shell is a direct child of
    ``owner`` and exposes one of ``owner``'s own public variables are
    converted. Device-root boundaries never satisfy that contract, so callers
    must still restrict the migration to nested editors.

    :param owner: Nested block whose diagram is migrated.
    :return: Number of converted nodes.
    """
    diagram: "BlockDiagram" = owner.diagram
    converted: int = 0
    node_key: int
    node: "BlockDiagramNode"
    for node_key, node in diagram.node_data.items():
        if node.tpe in LEGACY_CONNECTION_NODE_TYPES:
            is_input: bool = node.tpe == BlockType.INPUT_CONN.name
            shell: "Block | None" = _find_direct_child(owner, node_key, node)
            if is_block_port_shell(shell, is_input=is_input):
                if is_input:
                    exposed: "Var" = shell.out_vars[0]
                    belongs_to_owner: bool = _contains_variable(owner.in_vars, exposed)
                else:
                    exposed = shell.in_vars[0]
                    belongs_to_owner = _contains_variable(owner.out_vars, exposed)

                if belongs_to_owner:
                    node.tpe = get_block_port_node_type(is_input=is_input)
                    converted += 1
                else:
                    pass
            else:
                pass
        else:
            pass
    return converted
