# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PowerFactory BESS current-reference behavior with the controller disabled."""

import pytest

from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import ElmVscmono
from VeraGridEngine.IO.dgs.dgs_to_blocks import ElmCompInstanceEntry
from VeraGridEngine.IO.dgs.dynamic_models.dgs_native_model_workflow import (
    NativeDgsEquipmentKind, NativeDgsEquipmentPlan, _native_vsc_holds_initial_modulation,
)


@pytest.mark.parametrize('selector,inputs,expected', [
    (0, ['id_ref', 'iq_ref', 'cosref', 'sinref'], True),
    (1, ['id_ref', 'iq_ref'], False),
    (None, ['id_ref', 'iq_ref'], False),
    (0, ['id_ref'], False),
    (0, ['id_ref', 'iq_ref', 'Pmd'], False),
])
def test_modulation_hold_requires_explicit_source_and_current_pair(selector, inputs, expected):
    circuit = DgsCircuit()
    source = ElmVscmono()
    source.ID = 'converter'
    source.i_ctrl = selector
    circuit.elmvscmonos.append(source)
    entry = ElmCompInstanceEntry('slot', 'VSC', 'converter', 'VSC', 'ElmVscmono', 0,
                                None, None, connected_inputs=inputs)
    plan = NativeDgsEquipmentPlan(NativeDgsEquipmentKind.MonopolarVsc, entry)
    assert _native_vsc_holds_initial_modulation(plan, circuit) is expected
    circuit.elmvscmonos.append(source)
    assert not _native_vsc_holds_initial_modulation(plan, circuit)
