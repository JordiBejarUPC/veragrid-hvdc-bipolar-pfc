# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Regression coverage for the structural classes used by vectorized RMS problems."""
from __future__ import annotations

from typing import Dict, List, Tuple

import VeraGridEngine.Devices as dev
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Utils.rms_models_types import build_equivalence_classes_dict
from VeraGridEngine.Utils.Symbolic.block import Block, compare_n_blocks_structurally
from VeraGridEngine.Utils.Symbolic.symbolic import Var


def _machine(name: str, reference: Var | None) -> Tuple[Block, Dict[str, Var]]:
    """Angle driven by the speed difference to a reference frame, as DGS synchronous machines are.

    :param name: Model name.
    :param reference: External reference speed, or None for the reference machine, whose frame is its own speed.
    :return: The model and its variables by role.
    """
    speed: Var = Var("speed")
    phi: Var = Var("phi")
    frame: Var = speed if reference is None else reference
    model: Block = Block(name=name, state_vars=[phi], state_eqs=[speed - frame],
                         algebraic_vars=[speed], algebraic_eqs=[speed - phi * 2.0])
    return model, dict(speed=speed, phi=phi)


def _governor(name: str, reference: Var) -> Tuple[Block, Dict[str, Var]]:
    """A second structure reading the same external reference speed.

    :param name: Model name.
    :param reference: External reference speed.
    :return: The model and its variables by role.
    """
    power: Var = Var("power")
    model: Block = Block(name=name, algebraic_vars=[power], algebraic_eqs=[power - reference * 3.0])
    return model, dict(power=power)


def test_variable_alignments_remain_in_their_model_group() -> None:
    reference: Var = Var("speed")  # DGS binds the reference machine speed itself
    machine_a, vars_a = _machine("A", reference)
    machine_b, vars_b = _machine("B", reference)
    governor_c, vars_c = _governor("C", reference)
    governor_d, vars_d = _governor("D", reference)

    groups, alignments = compare_n_blocks_structurally([machine_a, machine_b, governor_c, governor_d], by_class=True)

    assert groups == {machine_a.uid: [machine_b.uid], governor_c.uid: [governor_d.uid]}
    assert alignments == {
        machine_a.uid: {reference.uid: [reference.uid], vars_a["speed"].uid: [vars_b["speed"].uid],
                        vars_a["phi"].uid: [vars_b["phi"].uid]},
        governor_c.uid: {reference.uid: [reference.uid], vars_c["power"].uid: [vars_d["power"].uid]},
    }


def test_reference_machine_forms_its_own_class() -> None:
    reference: Var = Var("speed")  # DGS binds the reference machine speed itself
    machine_a, vars_a = _machine("A", reference)
    machine_b, vars_b = _machine("B", reference)
    reference_machine, _ = _machine("reference", None)
    blocks: List[Block] = [machine_a, machine_b, reference_machine]

    groups, alignments = compare_n_blocks_structurally(blocks, by_class=True)

    assert groups == {machine_a.uid: [machine_b.uid], reference_machine.uid: []}
    assert alignments == {machine_a.uid: {reference.uid: [reference.uid], vars_a["speed"].uid: [vars_b["speed"].uid],
                                          vars_a["phi"].uid: [vars_b["phi"].uid]}}


def test_switch_models_have_an_equivalence_class() -> None:
    """The RMS problems register switches as branches, so the classification must own their models."""
    grid: MultiCircuit = MultiCircuit()
    bus_1: dev.Bus = grid.add_bus(dev.Bus(name="1"))
    bus_2: dev.Bus = grid.add_bus(dev.Bus(name="2"))
    switch: dev.Switch = grid.add_switch(dev.Switch(bus_from=bus_1, bus_to=bus_2))

    classes, _, _, _ = build_equivalence_classes_dict(grid)

    assert switch.rms_model.uid in classes
