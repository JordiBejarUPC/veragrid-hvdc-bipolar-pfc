# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Build T4 as functional equation blocks and export a native VeraGrid model.

The hierarchy follows the control functions: measurements/PLL, plant control,
outer DC-voltage/FRT/current limits, inner dq current control, DC command,
chopper and voltage normalization. Arithmetic wiring is absorbed into the
owning equations; state initialization and retained procedural logic remain
explicit. No DGS, native archive or external model data is read at runtime.

Defaults/hypotheses retained from the prior T4 experiment:
- BlkRef 629/630 use the equivalent inverse-gain definition.
- DC source: isetp=1, Gi=Ci=0; RMS freezes each terminal at -33.74999875 MW.
- Valves are ideal blocked IGBTs; Cdc uses gcap=0 and stays an open switch.
  No capacitor energy state or conducting chopper physics is invented.
- Circuit base remains 60 Hz, as in the parser result; AC source data are 50 Hz.
The existing timer/runtime and physical-model limitations are not hidden by
this presentation change. Export success does not imply RMS convergence.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import VeraGridEngine.Devices as dev
import VeraGridEngine.enumerations as enums
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Parents.dynamic_parent import DynamicDevice
from VeraGridEngine.Devices.Parents.dynamic_bus_parent import DynamicBusDevice
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.procedural_logic import (
    FixedSampleLogic, FlipFlopLogic, ResetOnRisingEdgeLogic, PickupDropoffLogic, SampledValueLogic,
    MovingAverageLogic, GradientLimiterLogic,
)
from VeraGridEngine.IO.file_save import FileSavingOptions, save_veragrid_circuit
from VeraGridEngine.basic_structures import Logger


class T4Signals:
    """Share named physical/control signals across functional blocks."""

    __slots__ = ("factory", "_variables")

    def __init__(self, factory: VarFactory) -> None:
        """Allocate the semantic signal lookup.

        :param factory: Circuit-wide symbolic variable factory.
        :return: None.
        """
        self.factory: VarFactory = factory
        self._variables: dict[str, sym.Var] = dict()

    def get(self, name: str, reference: enums.VarPowerFlowReferenceType | None = None,
            derivative_of: sym.Var | None = None) -> sym.Var:
        """Return the same symbolic object wherever a signal is consumed.

        :param name: Unique, Python-safe physical or control signal name.
        :param reference: Optional physical-network reference.
        :param derivative_of: State variable owning this derivative, when applicable.
        :return: Shared symbolic signal.
        """
        variable: sym.Var | None = self._variables.get(name, None)
        if variable is None:
            if derivative_of is None:
                variable = self.factory.add_var(name=name, reference=reference)
            else:
                variable = self.factory.add_diff_var(name=name, reference=reference, base_var=derivative_of)
            self._variables[name] = variable
        else:
            pass
        return variable


def _arrange_children(block: Block) -> Block:
    """Lay out functional children and draw their shared-signal connections.

    :param block: Functional parent containing its already connected children.
    :return: The same parent with an editable diagram.
    """
    producers: dict[int, tuple[int, int]] = dict()
    child: Block
    index: int
    port: int
    variable: sym.Var
    for index, child in enumerate(block.children):
        block.diagram.add_node(name=child.name, x=float((index % 3) * 420),
            y=float((index // 3) * 260), tpe=enums.BlockType.GENERIC.name,
            device_uid=child.uid, algeb_ins=len(child.in_vars),
            algeb_outs=list(variable.name for variable in child.out_vars))
        for port, variable in enumerate(child.out_vars):
            producers.setdefault(variable.uid, (child.uid, port))
    edge: int = 0
    for child in block.children:
        for port, variable in enumerate(child.in_vars):
            producer: tuple[int, int] | None = producers.get(variable.uid, None)
            if producer is not None and producer[0] != child.uid:
                edge += 1
                block.diagram.add_branch(connectionitem_uid=edge,
                    device_uid_from=producer[0], device_uid_to=child.uid,
                    port_number_from=producer[1], port_number_to=port)
            else:
                pass
    return block


def _install_rms_model(grid: MultiCircuit, device: DynamicDevice | DynamicBusDevice, block: Block) -> None:
    """Attach an equation block without cloning shared network/control signals.

    :param grid: Circuit owning the reusable model library.
    :param device: Physical owner of this already connected model.
    :param block: Functional RMS model.
    :return: None.
    """
    if isinstance(device, DynamicDevice):
        template: dev.RmsModelTemplate = dev.RmsModelTemplate(name=block.name)
        template.tpe = device.device_type
        template.block = block
        device.disable_auto_updates()
        device.rms_template = template
        device.rms_model = block
        device.enable_auto_updates()
        grid.add_rms_model(template)
    else:
        device.rms_model = block


def _build_bus1_rms(signals: T4Signals) -> Block:
    """Construct bus1 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('bus1_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('bus1_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('bus1_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('bus1_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='BUS1 RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_bus2_rms(signals: T4Signals) -> Block:
    """Construct bus2 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('bus2_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('bus2_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('bus2_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('bus2_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='BUS2 RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_bus3_rms(signals: T4Signals) -> Block:
    """Construct bus3 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('bus3_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('bus3_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('bus3_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('bus3_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='BUS3 RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_bus4_rms(signals: T4Signals) -> Block:
    """Construct bus4 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('bus4_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('bus4_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('bus4_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('bus4_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='BUS4 RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_bus5_rms(signals: T4Signals) -> Block:
    """Construct bus5 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('bus5_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('bus5_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('bus5_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('bus5_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='BUS5 RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_bus7_rms(signals: T4Signals) -> Block:
    """Construct bus7 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('bus7_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('bus7_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('bus7_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('bus7_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='BUS7 RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_chopperterminal_1_rms(signals: T4Signals) -> Block:
    """Construct chopperterminal(1) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vdc: sym.Var = signals.get('chopperterminal_1_vdc', enums.VarPowerFlowReferenceType.Vdc)
    p: sym.Var = signals.get('chopperterminal_1_p', enums.VarPowerFlowReferenceType.P)
    block: Block = Block(
        name='ChopperTerminal(1) RMS',
        algebraic_vars=list((vdc,)),
        out_vars=list((vdc,)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, vdc), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, None), (enums.VarPowerFlowReferenceType.Va, None), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, None))),
    )
    return block


def _build_chopperterminal_rms(signals: T4Signals) -> Block:
    """Construct chopperterminal rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vdc: sym.Var = signals.get('chopperterminal_vdc', enums.VarPowerFlowReferenceType.Vdc)
    p: sym.Var = signals.get('chopperterminal_p', enums.VarPowerFlowReferenceType.P)
    block: Block = Block(
        name='ChopperTerminal RMS',
        algebraic_vars=list((vdc,)),
        out_vars=list((vdc,)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, vdc), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, None), (enums.VarPowerFlowReferenceType.Va, None), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, None))),
    )
    return block


def _build_chopper_bus_rms(signals: T4Signals) -> Block:
    """Construct chopper_bus rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vdc: sym.Var = signals.get('chopper_bus_vdc', enums.VarPowerFlowReferenceType.Vdc)
    p: sym.Var = signals.get('chopper_bus_p', enums.VarPowerFlowReferenceType.P)
    block: Block = Block(
        name='Chopper_Bus RMS',
        algebraic_vars=list((vdc,)),
        out_vars=list((vdc,)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, vdc), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, None), (enums.VarPowerFlowReferenceType.Va, None), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, None))),
    )
    return block


def _build_collectorgrid_rms(signals: T4Signals) -> Block:
    """Construct collectorgrid rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('collectorgrid_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('collectorgrid_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('collectorgrid_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('collectorgrid_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='CollectorGrid RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_dc_rms(signals: T4Signals) -> Block:
    """Construct dc+ rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    v_dc_positive: sym.Var = signals.get('v_dc_positive', enums.VarPowerFlowReferenceType.Vdc)
    p: sym.Var = signals.get('dc_p', enums.VarPowerFlowReferenceType.P)
    block: Block = Block(
        name='DC+ RMS',
        algebraic_vars=list((v_dc_positive,)),
        out_vars=list((v_dc_positive,)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, v_dc_positive), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, None), (enums.VarPowerFlowReferenceType.Va, None), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, None))),
    )
    return block


def _build_dc_rms_4914(signals: T4Signals) -> Block:
    """Construct dc- rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    v_dc_negative: sym.Var = signals.get('v_dc_negative', enums.VarPowerFlowReferenceType.Vdc)
    p_2: sym.Var = signals.get('dc_p_2', enums.VarPowerFlowReferenceType.P)
    block: Block = Block(
        name='DC- RMS',
        algebraic_vars=list((v_dc_negative,)),
        out_vars=list((v_dc_negative,)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, v_dc_negative), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, None), (enums.VarPowerFlowReferenceType.Va, None), (enums.VarPowerFlowReferenceType.P, p_2), (enums.VarPowerFlowReferenceType.Q, None))),
    )
    return block


def _build_lv_rms(signals: T4Signals) -> Block:
    """Construct lv rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('lv_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('lv_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('lv_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('lv_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='LV RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_mv_rms(signals: T4Signals) -> Block:
    """Construct mv rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('mv_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('mv_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('mv_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('mv_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='MV RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_poi_rms(signals: T4Signals) -> Block:
    """Construct poi rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('poi_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('poi_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('poi_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('poi_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='POI RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_seriesreactor_rms(signals: T4Signals) -> Block:
    """Construct seriesreactor rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    v_ac_magnitude: sym.Var = signals.get('v_ac_magnitude', enums.VarPowerFlowReferenceType.Vm)
    v_ac_angle: sym.Var = signals.get('v_ac_angle', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('seriesreactor_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('seriesreactor_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='SeriesReactor RMS',
        algebraic_vars=list((v_ac_magnitude, v_ac_angle)),
        out_vars=list((v_ac_magnitude, v_ac_angle)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, v_ac_magnitude), (enums.VarPowerFlowReferenceType.Va, v_ac_angle), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_fault_rms(signals: T4Signals) -> Block:
    """Construct fault rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('fault_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('fault_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('fault_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('fault_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='Fault RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_ac_voltage_source_internal_rms(signals: T4Signals) -> Block:
    """Construct ac voltage source internal rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vm: sym.Var = signals.get('ac_voltage_source_internal_vm', enums.VarPowerFlowReferenceType.Vm)
    va: sym.Var = signals.get('ac_voltage_source_internal_va', enums.VarPowerFlowReferenceType.Va)
    p: sym.Var = signals.get('ac_voltage_source_internal_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('ac_voltage_source_internal_q', enums.VarPowerFlowReferenceType.Q)
    block: Block = Block(
        name='AC Voltage Source internal RMS',
        algebraic_vars=list((vm, va)),
        out_vars=list((vm, va)),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vdc, None), (enums.VarPowerFlowReferenceType.d_Vdc, None), (enums.VarPowerFlowReferenceType.Vm, vm), (enums.VarPowerFlowReferenceType.Va, va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
    )
    return block


def _build_general_load_rms(signals: T4Signals) -> Block:
    """Construct general load rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('general_load_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('general_load_q', enums.VarPowerFlowReferenceType.Q)
    bus5_vm: sym.Var = signals.get('bus5_vm', enums.VarPowerFlowReferenceType.Vm)
    bus5_va: sym.Var = signals.get('bus5_va', enums.VarPowerFlowReferenceType.Va)
    p0: sym.Var = signals.get('general_load_p0')
    q0: sym.Var = signals.get('general_load_q0')
    v0: sym.Var = signals.get('general_load_v0')
    block: Block = Block(
        name='General Load RMS',
        algebraic_vars=list((p, q)),
        in_vars=list((bus5_vm, bus5_va)),
        out_vars=list((p, q)),
        algebraic_eqs=list((
            p - p0 * (bus5_vm / v0) ** 2,
            q - q0 * (bus5_vm / v0) ** 2,
        )),
        event_dict=dict((
            (p0, p),
            (q0, q),
            (v0, bus5_vm),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q), (enums.VarPowerFlowReferenceType.Vm, bus5_vm), (enums.VarPowerFlowReferenceType.Va, bus5_va))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.Pl0, p0), (enums.ParamPowerFlowReferenceType.Ql0, q0))),
    )
    return block


def _build_load1_rms(signals: T4Signals) -> Block:
    """Construct load1 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('load1_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('load1_q', enums.VarPowerFlowReferenceType.Q)
    bus7_vm: sym.Var = signals.get('bus7_vm', enums.VarPowerFlowReferenceType.Vm)
    bus7_va: sym.Var = signals.get('bus7_va', enums.VarPowerFlowReferenceType.Va)
    p0: sym.Var = signals.get('load1_p0')
    q0: sym.Var = signals.get('load1_q0')
    v0: sym.Var = signals.get('load1_v0')
    block: Block = Block(
        name='Load1 RMS',
        algebraic_vars=list((p, q)),
        in_vars=list((bus7_vm, bus7_va)),
        out_vars=list((p, q)),
        algebraic_eqs=list((
            p - p0 * (bus7_vm / v0) ** 2,
            q - q0 * (bus7_vm / v0) ** 2,
        )),
        event_dict=dict((
            (p0, p),
            (q0, q),
            (v0, bus7_vm),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q), (enums.VarPowerFlowReferenceType.Vm, bus7_vm), (enums.VarPowerFlowReferenceType.Va, bus7_va))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.Pl0, p0), (enums.ParamPowerFlowReferenceType.Ql0, q0))),
    )
    return block


def _build_ac_voltage_source_rms(signals: T4Signals) -> Block:
    """Construct ac voltage source rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('ac_voltage_source_p', enums.VarPowerFlowReferenceType.P)
    q: sym.Var = signals.get('ac_voltage_source_q', enums.VarPowerFlowReferenceType.Q)
    internal_vm: sym.Var = signals.get('ac_voltage_source_internal_vm', enums.VarPowerFlowReferenceType.Vm)
    internal_va: sym.Var = signals.get('ac_voltage_source_internal_va', enums.VarPowerFlowReferenceType.Va)
    vg0: sym.Var = signals.get('ac_voltage_source_vg0')
    ag0: sym.Var = signals.get('ac_voltage_source_ag0')
    pmax_g: sym.Var = signals.get('ac_voltage_source_pmax_g')
    pmin_g: sym.Var = signals.get('ac_voltage_source_pmin_g')
    qmax_g: sym.Var = signals.get('ac_voltage_source_qmax_g')
    qmin_g: sym.Var = signals.get('ac_voltage_source_qmin_g')
    block: Block = Block(
        name='AC Voltage Source RMS',
        algebraic_vars=list((p, q)),
        in_vars=list((internal_vm, internal_va)),
        out_vars=list((p, q)),
        algebraic_eqs=list((
            (internal_va - ag0) * (sym.heaviside(pmax_g - p + 1e-06) * sym.heaviside(p - pmin_g + 1e-06)) + (p - (pmin_g * sym.heaviside(pmin_g - (p * sym.heaviside(pmax_g - p) + pmax_g * (1 - sym.heaviside(pmax_g - p)))) + (p * sym.heaviside(pmax_g - p) + pmax_g * (1 - sym.heaviside(pmax_g - p))) * (1 - sym.heaviside(pmin_g - (p * sym.heaviside(pmax_g - p) + pmax_g * (1 - sym.heaviside(pmax_g - p))))))) * (1 - sym.heaviside(pmax_g - p + 1e-06) * sym.heaviside(p - pmin_g + 1e-06)),
            (internal_vm - vg0) * (sym.heaviside(qmax_g - q + 1e-06) * sym.heaviside(q - qmin_g + 1e-06)) + (q - (qmin_g * sym.heaviside(qmin_g - (q * sym.heaviside(qmax_g - q) + qmax_g * (1 - sym.heaviside(qmax_g - q)))) + (q * sym.heaviside(qmax_g - q) + qmax_g * (1 - sym.heaviside(qmax_g - q))) * (1 - sym.heaviside(qmin_g - (q * sym.heaviside(qmax_g - q) + qmax_g * (1 - sym.heaviside(qmax_g - q))))))) * (1 - sym.heaviside(qmax_g - q + 1e-06) * sym.heaviside(q - qmin_g + 1e-06)),
        )),
        event_dict=dict((
            (vg0, internal_vm),
            (ag0, internal_va),
            (pmax_g, sym.Const(9.999)),
            (pmin_g, sym.Const(-9.999)),
            (qmax_g, sym.Const(9.999)),
            (qmin_g, sym.Const(-9.999)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q), (enums.VarPowerFlowReferenceType.Vm, internal_vm), (enums.VarPowerFlowReferenceType.Va, internal_va))),
    )
    return block


def _build_filter1_rms(signals: T4Signals) -> Block:
    """Construct filter1 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('filter1_p')
    q: sym.Var = signals.get('filter1_q')
    lv_vm: sym.Var = signals.get('lv_vm', enums.VarPowerFlowReferenceType.Vm)
    lv_va: sym.Var = signals.get('lv_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('filter1_g')
    b: sym.Var = signals.get('filter1_b')
    block: Block = Block(
        name='Filter1 RMS',
        algebraic_vars=list((p, q)),
        in_vars=list((lv_vm, lv_va)),
        algebraic_eqs=list((
            p + g * lv_vm ** 2,
            q - b * lv_vm ** 2,
        )),
        init_eqs=dict((
            (p, -g * lv_vm ** 2),
            (q, b * lv_vm ** 2),
        )),
        event_dict=dict((
            (g, sym.Const(0.0)),
            (b, sym.Const(0.4)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, lv_vm), (enums.VarPowerFlowReferenceType.Va, lv_va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b))),
    )
    return block


def _build_filter2_rms(signals: T4Signals) -> Block:
    """Construct filter2 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('filter2_p')
    q: sym.Var = signals.get('filter2_q')
    lv_vm: sym.Var = signals.get('lv_vm', enums.VarPowerFlowReferenceType.Vm)
    lv_va: sym.Var = signals.get('lv_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('filter2_g')
    b: sym.Var = signals.get('filter2_b')
    block: Block = Block(
        name='Filter2 RMS',
        algebraic_vars=list((p, q)),
        in_vars=list((lv_vm, lv_va)),
        algebraic_eqs=list((
            p + g * lv_vm ** 2,
            q - b * lv_vm ** 2,
        )),
        init_eqs=dict((
            (p, -g * lv_vm ** 2),
            (q, b * lv_vm ** 2),
        )),
        event_dict=dict((
            (g, sym.Const(0.0)),
            (b, sym.Const(0.4)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vm, lv_vm), (enums.VarPowerFlowReferenceType.Va, lv_va), (enums.VarPowerFlowReferenceType.P, p), (enums.VarPowerFlowReferenceType.Q, q))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b))),
    )
    return block


def _build_dc_current_source_two_terminals_terminal_1_rms(signals: T4Signals) -> Block:
    """Construct dc current source/two terminals / terminal 1 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('dc_current_source_two_terminals_terminal_1_p', enums.VarPowerFlowReferenceType.P)
    pl0: sym.Var = signals.get('dc_current_source_two_terminals_terminal_1_pl0')
    block: Block = Block(
        name='DC Current Source/two terminals / terminal 1 RMS',
        algebraic_vars=list((p,)),
        out_vars=list((p,)),
        algebraic_eqs=list((
            p - pl0,
        )),
        init_eqs=dict((
            (p, pl0),
        )),
        event_dict=dict((
            (pl0, sym.Const(-0.3374999875)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, p),)),
    )
    return block


def _build_dc_current_source_two_terminals_terminal_2_rms(signals: T4Signals) -> Block:
    """Construct dc current source/two terminals / terminal 2 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p: sym.Var = signals.get('dc_current_source_two_terminals_terminal_2_p', enums.VarPowerFlowReferenceType.P)
    pl0: sym.Var = signals.get('dc_current_source_two_terminals_terminal_2_pl0')
    block: Block = Block(
        name='DC Current Source/two terminals / terminal 2 RMS',
        algebraic_vars=list((p,)),
        out_vars=list((p,)),
        algebraic_eqs=list((
            p - pl0,
        )),
        init_eqs=dict((
            (p, pl0),
        )),
        event_dict=dict((
            (pl0, sym.Const(-0.3374999875)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.P, p),)),
    )
    return block


def _build_line_6_rms(signals: T4Signals) -> Block:
    """Construct line(6) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_6_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_6_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_6_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_6_qt', enums.VarPowerFlowReferenceType.Qt)
    collectorgrid_vm: sym.Var = signals.get('collectorgrid_vm', enums.VarPowerFlowReferenceType.Vm)
    collectorgrid_va: sym.Var = signals.get('collectorgrid_va', enums.VarPowerFlowReferenceType.Va)
    mv_vm: sym.Var = signals.get('mv_vm', enums.VarPowerFlowReferenceType.Vm)
    mv_va: sym.Var = signals.get('mv_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('line_6_g')
    b: sym.Var = signals.get('line_6_b')
    bsh: sym.Var = signals.get('line_6_bsh')
    gsh: sym.Var = signals.get('line_6_gsh')
    vtap_f: sym.Var = signals.get('line_6_vtap_f')
    vtap_t: sym.Var = signals.get('line_6_vtap_t')
    u: sym.Var = signals.get('line_6_u')
    block: Block = Block(
        name='Line(6) RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((collectorgrid_vm, collectorgrid_va, mv_vm, mv_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((collectorgrid_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (collectorgrid_vm / vtap_f) * (mv_vm / vtap_t) * sym.cos(collectorgrid_va - mv_va) + b * (collectorgrid_vm / vtap_f) * (mv_vm / vtap_t) * sym.cos(collectorgrid_va - mv_va + 1.5707963267948966)),
            pt - u * ((mv_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (mv_vm / vtap_t) * (collectorgrid_vm / vtap_f) * sym.cos(mv_va - collectorgrid_va) + b * (mv_vm / vtap_t) * (collectorgrid_vm / vtap_f) * sym.cos(mv_va - collectorgrid_va + 1.5707963267948966)),
            qf - u * ((collectorgrid_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (collectorgrid_vm / vtap_f) * (mv_vm / vtap_t) * sym.sin(collectorgrid_va - mv_va) + b * (collectorgrid_vm / vtap_f) * (mv_vm / vtap_t) * sym.sin(collectorgrid_va - mv_va + 1.5707963267948966)),
            qt - u * ((mv_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (mv_vm / vtap_t) * (collectorgrid_vm / vtap_f) * sym.sin(mv_va - collectorgrid_va) + b * (mv_vm / vtap_t) * (collectorgrid_vm / vtap_f) * sym.sin(mv_va - collectorgrid_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, collectorgrid_va), (enums.VarPowerFlowReferenceType.Vat, mv_va), (enums.VarPowerFlowReferenceType.Vmf, collectorgrid_vm), (enums.VarPowerFlowReferenceType.Vmt, mv_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_line_1_rms(signals: T4Signals) -> Block:
    """Construct line(1) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_1_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_1_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_1_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_1_qt', enums.VarPowerFlowReferenceType.Qt)
    bus4_vm: sym.Var = signals.get('bus4_vm', enums.VarPowerFlowReferenceType.Vm)
    bus4_va: sym.Var = signals.get('bus4_va', enums.VarPowerFlowReferenceType.Va)
    bus3_vm: sym.Var = signals.get('bus3_vm', enums.VarPowerFlowReferenceType.Vm)
    bus3_va: sym.Var = signals.get('bus3_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('line_1_g')
    b: sym.Var = signals.get('line_1_b')
    bsh: sym.Var = signals.get('line_1_bsh')
    gsh: sym.Var = signals.get('line_1_gsh')
    vtap_f: sym.Var = signals.get('line_1_vtap_f')
    vtap_t: sym.Var = signals.get('line_1_vtap_t')
    u: sym.Var = signals.get('line_1_u')
    block: Block = Block(
        name='Line(1) RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus4_vm, bus4_va, bus3_vm, bus3_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((bus4_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (bus4_vm / vtap_f) * (bus3_vm / vtap_t) * sym.cos(bus4_va - bus3_va) + b * (bus4_vm / vtap_f) * (bus3_vm / vtap_t) * sym.cos(bus4_va - bus3_va + 1.5707963267948966)),
            pt - u * ((bus3_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (bus3_vm / vtap_t) * (bus4_vm / vtap_f) * sym.cos(bus3_va - bus4_va) + b * (bus3_vm / vtap_t) * (bus4_vm / vtap_f) * sym.cos(bus3_va - bus4_va + 1.5707963267948966)),
            qf - u * ((bus4_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (bus4_vm / vtap_f) * (bus3_vm / vtap_t) * sym.sin(bus4_va - bus3_va) + b * (bus4_vm / vtap_f) * (bus3_vm / vtap_t) * sym.sin(bus4_va - bus3_va + 1.5707963267948966)),
            qt - u * ((bus3_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (bus3_vm / vtap_t) * (bus4_vm / vtap_f) * sym.sin(bus3_va - bus4_va) + b * (bus3_vm / vtap_t) * (bus4_vm / vtap_f) * sym.sin(bus3_va - bus4_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus4_va), (enums.VarPowerFlowReferenceType.Vat, bus3_va), (enums.VarPowerFlowReferenceType.Vmf, bus4_vm), (enums.VarPowerFlowReferenceType.Vmt, bus3_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_line_2_rms(signals: T4Signals) -> Block:
    """Construct line(2) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_2_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_2_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_2_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_2_qt', enums.VarPowerFlowReferenceType.Qt)
    bus2_vm: sym.Var = signals.get('bus2_vm', enums.VarPowerFlowReferenceType.Vm)
    bus2_va: sym.Var = signals.get('bus2_va', enums.VarPowerFlowReferenceType.Va)
    bus3_vm: sym.Var = signals.get('bus3_vm', enums.VarPowerFlowReferenceType.Vm)
    bus3_va: sym.Var = signals.get('bus3_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('line_2_g')
    b: sym.Var = signals.get('line_2_b')
    bsh: sym.Var = signals.get('line_2_bsh')
    gsh: sym.Var = signals.get('line_2_gsh')
    vtap_f: sym.Var = signals.get('line_2_vtap_f')
    vtap_t: sym.Var = signals.get('line_2_vtap_t')
    u: sym.Var = signals.get('line_2_u')
    block: Block = Block(
        name='Line(2) RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus2_vm, bus2_va, bus3_vm, bus3_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((bus2_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (bus2_vm / vtap_f) * (bus3_vm / vtap_t) * sym.cos(bus2_va - bus3_va) + b * (bus2_vm / vtap_f) * (bus3_vm / vtap_t) * sym.cos(bus2_va - bus3_va + 1.5707963267948966)),
            pt - u * ((bus3_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (bus3_vm / vtap_t) * (bus2_vm / vtap_f) * sym.cos(bus3_va - bus2_va) + b * (bus3_vm / vtap_t) * (bus2_vm / vtap_f) * sym.cos(bus3_va - bus2_va + 1.5707963267948966)),
            qf - u * ((bus2_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (bus2_vm / vtap_f) * (bus3_vm / vtap_t) * sym.sin(bus2_va - bus3_va) + b * (bus2_vm / vtap_f) * (bus3_vm / vtap_t) * sym.sin(bus2_va - bus3_va + 1.5707963267948966)),
            qt - u * ((bus3_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (bus3_vm / vtap_t) * (bus2_vm / vtap_f) * sym.sin(bus3_va - bus2_va) + b * (bus3_vm / vtap_t) * (bus2_vm / vtap_f) * sym.sin(bus3_va - bus2_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus2_va), (enums.VarPowerFlowReferenceType.Vat, bus3_va), (enums.VarPowerFlowReferenceType.Vmf, bus2_vm), (enums.VarPowerFlowReferenceType.Vmt, bus3_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_line_3_rms(signals: T4Signals) -> Block:
    """Construct line(3) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_3_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_3_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_3_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_3_qt', enums.VarPowerFlowReferenceType.Qt)
    bus3_vm: sym.Var = signals.get('bus3_vm', enums.VarPowerFlowReferenceType.Vm)
    bus3_va: sym.Var = signals.get('bus3_va', enums.VarPowerFlowReferenceType.Va)
    bus1_vm: sym.Var = signals.get('bus1_vm', enums.VarPowerFlowReferenceType.Vm)
    bus1_va: sym.Var = signals.get('bus1_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('line_3_g')
    b: sym.Var = signals.get('line_3_b')
    bsh: sym.Var = signals.get('line_3_bsh')
    gsh: sym.Var = signals.get('line_3_gsh')
    vtap_f: sym.Var = signals.get('line_3_vtap_f')
    vtap_t: sym.Var = signals.get('line_3_vtap_t')
    u: sym.Var = signals.get('line_3_u')
    block: Block = Block(
        name='Line(3) RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus3_vm, bus3_va, bus1_vm, bus1_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((bus3_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (bus3_vm / vtap_f) * (bus1_vm / vtap_t) * sym.cos(bus3_va - bus1_va) + b * (bus3_vm / vtap_f) * (bus1_vm / vtap_t) * sym.cos(bus3_va - bus1_va + 1.5707963267948966)),
            pt - u * ((bus1_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (bus1_vm / vtap_t) * (bus3_vm / vtap_f) * sym.cos(bus1_va - bus3_va) + b * (bus1_vm / vtap_t) * (bus3_vm / vtap_f) * sym.cos(bus1_va - bus3_va + 1.5707963267948966)),
            qf - u * ((bus3_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (bus3_vm / vtap_f) * (bus1_vm / vtap_t) * sym.sin(bus3_va - bus1_va) + b * (bus3_vm / vtap_f) * (bus1_vm / vtap_t) * sym.sin(bus3_va - bus1_va + 1.5707963267948966)),
            qt - u * ((bus1_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (bus1_vm / vtap_t) * (bus3_vm / vtap_f) * sym.sin(bus1_va - bus3_va) + b * (bus1_vm / vtap_t) * (bus3_vm / vtap_f) * sym.sin(bus1_va - bus3_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus3_va), (enums.VarPowerFlowReferenceType.Vat, bus1_va), (enums.VarPowerFlowReferenceType.Vmf, bus3_vm), (enums.VarPowerFlowReferenceType.Vmt, bus1_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_line_4_rms(signals: T4Signals) -> Block:
    """Construct line(4) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_4_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_4_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_4_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_4_qt', enums.VarPowerFlowReferenceType.Qt)
    bus2_vm: sym.Var = signals.get('bus2_vm', enums.VarPowerFlowReferenceType.Vm)
    bus2_va: sym.Var = signals.get('bus2_va', enums.VarPowerFlowReferenceType.Va)
    bus1_vm: sym.Var = signals.get('bus1_vm', enums.VarPowerFlowReferenceType.Vm)
    bus1_va: sym.Var = signals.get('bus1_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('line_4_g')
    b: sym.Var = signals.get('line_4_b')
    bsh: sym.Var = signals.get('line_4_bsh')
    gsh: sym.Var = signals.get('line_4_gsh')
    vtap_f: sym.Var = signals.get('line_4_vtap_f')
    vtap_t: sym.Var = signals.get('line_4_vtap_t')
    u: sym.Var = signals.get('line_4_u')
    block: Block = Block(
        name='Line(4) RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus2_vm, bus2_va, bus1_vm, bus1_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((bus2_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (bus2_vm / vtap_f) * (bus1_vm / vtap_t) * sym.cos(bus2_va - bus1_va) + b * (bus2_vm / vtap_f) * (bus1_vm / vtap_t) * sym.cos(bus2_va - bus1_va + 1.5707963267948966)),
            pt - u * ((bus1_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (bus1_vm / vtap_t) * (bus2_vm / vtap_f) * sym.cos(bus1_va - bus2_va) + b * (bus1_vm / vtap_t) * (bus2_vm / vtap_f) * sym.cos(bus1_va - bus2_va + 1.5707963267948966)),
            qf - u * ((bus2_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (bus2_vm / vtap_f) * (bus1_vm / vtap_t) * sym.sin(bus2_va - bus1_va) + b * (bus2_vm / vtap_f) * (bus1_vm / vtap_t) * sym.sin(bus2_va - bus1_va + 1.5707963267948966)),
            qt - u * ((bus1_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (bus1_vm / vtap_t) * (bus2_vm / vtap_f) * sym.sin(bus1_va - bus2_va) + b * (bus1_vm / vtap_t) * (bus2_vm / vtap_f) * sym.sin(bus1_va - bus2_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus2_va), (enums.VarPowerFlowReferenceType.Vat, bus1_va), (enums.VarPowerFlowReferenceType.Vmf, bus2_vm), (enums.VarPowerFlowReferenceType.Vmt, bus1_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_line_5_rms(signals: T4Signals) -> Block:
    """Construct line(5) rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_5_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_5_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_5_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_5_qt', enums.VarPowerFlowReferenceType.Qt)
    bus3_vm: sym.Var = signals.get('bus3_vm', enums.VarPowerFlowReferenceType.Vm)
    bus3_va: sym.Var = signals.get('bus3_va', enums.VarPowerFlowReferenceType.Va)
    fault_vm: sym.Var = signals.get('fault_vm', enums.VarPowerFlowReferenceType.Vm)
    fault_va: sym.Var = signals.get('fault_va', enums.VarPowerFlowReferenceType.Va)
    u: sym.Var = signals.get('line_5_u')
    c_topology: sym.Var = signals.get('line_5_c_topology', enums.VarPowerFlowReferenceType.topology_constraint_status)
    block: Block = Block(
        name='Line(5) RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus3_vm, bus3_va, fault_vm, fault_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            u * c_topology * (pf + pt) + (1.0 - u * c_topology) * pf,
            u * c_topology * (qf + qt) + (1.0 - u * c_topology) * qf,
            u * c_topology * (bus3_vm - fault_vm) + (1.0 - u * c_topology) * pt,
            u * c_topology * (bus3_va - fault_va) + (1.0 - u * c_topology) * qt,
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
            (c_topology, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus3_va), (enums.VarPowerFlowReferenceType.Vat, fault_va), (enums.VarPowerFlowReferenceType.Vmf, bus3_vm), (enums.VarPowerFlowReferenceType.Vmt, fault_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt), (enums.VarPowerFlowReferenceType.topology_constraint_status, c_topology))),
    )
    return block


def _build_line_rms(signals: T4Signals) -> Block:
    """Construct line rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('line_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('line_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('line_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('line_qt', enums.VarPowerFlowReferenceType.Qt)
    bus2_vm: sym.Var = signals.get('bus2_vm', enums.VarPowerFlowReferenceType.Vm)
    bus2_va: sym.Var = signals.get('bus2_va', enums.VarPowerFlowReferenceType.Va)
    bus4_vm: sym.Var = signals.get('bus4_vm', enums.VarPowerFlowReferenceType.Vm)
    bus4_va: sym.Var = signals.get('bus4_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('line_g')
    b: sym.Var = signals.get('line_b')
    bsh: sym.Var = signals.get('line_bsh')
    gsh: sym.Var = signals.get('line_gsh')
    vtap_f: sym.Var = signals.get('line_vtap_f')
    vtap_t: sym.Var = signals.get('line_vtap_t')
    u: sym.Var = signals.get('line_u')
    block: Block = Block(
        name='Line RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus2_vm, bus2_va, bus4_vm, bus4_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((bus2_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (bus2_vm / vtap_f) * (bus4_vm / vtap_t) * sym.cos(bus2_va - bus4_va) + b * (bus2_vm / vtap_f) * (bus4_vm / vtap_t) * sym.cos(bus2_va - bus4_va + 1.5707963267948966)),
            pt - u * ((bus4_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (bus4_vm / vtap_t) * (bus2_vm / vtap_f) * sym.cos(bus4_va - bus2_va) + b * (bus4_vm / vtap_t) * (bus2_vm / vtap_f) * sym.cos(bus4_va - bus2_va + 1.5707963267948966)),
            qf - u * ((bus2_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (bus2_vm / vtap_f) * (bus4_vm / vtap_t) * sym.sin(bus2_va - bus4_va) + b * (bus2_vm / vtap_f) * (bus4_vm / vtap_t) * sym.sin(bus2_va - bus4_va + 1.5707963267948966)),
            qt - u * ((bus4_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (bus4_vm / vtap_t) * (bus2_vm / vtap_f) * sym.sin(bus4_va - bus2_va) + b * (bus4_vm / vtap_t) * (bus2_vm / vtap_f) * sym.sin(bus4_va - bus2_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus2_va), (enums.VarPowerFlowReferenceType.Vat, bus4_va), (enums.VarPowerFlowReferenceType.Vmf, bus2_vm), (enums.VarPowerFlowReferenceType.Vmt, bus4_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_v_2_winding_transformer_rms(signals: T4Signals) -> Block:
    """Construct 2-winding transformer rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('v_2_winding_transformer_pf', enums.VarPowerFlowReferenceType.Pf)
    qf: sym.Var = signals.get('v_2_winding_transformer_qf', enums.VarPowerFlowReferenceType.Qf)
    pt: sym.Var = signals.get('v_2_winding_transformer_pt', enums.VarPowerFlowReferenceType.Pt)
    qt: sym.Var = signals.get('v_2_winding_transformer_qt', enums.VarPowerFlowReferenceType.Qt)
    bus3_vm: sym.Var = signals.get('bus3_vm', enums.VarPowerFlowReferenceType.Vm)
    bus3_va: sym.Var = signals.get('bus3_va', enums.VarPowerFlowReferenceType.Va)
    bus5_vm: sym.Var = signals.get('bus5_vm', enums.VarPowerFlowReferenceType.Vm)
    bus5_va: sym.Var = signals.get('bus5_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('v_2_winding_transformer_g')
    b: sym.Var = signals.get('v_2_winding_transformer_b')
    gfe: sym.Var = signals.get('v_2_winding_transformer_gfe')
    bmu: sym.Var = signals.get('v_2_winding_transformer_bmu')
    m: sym.Var = signals.get('v_2_winding_transformer_m')
    phi: sym.Var = signals.get('v_2_winding_transformer_phi')
    vtap_f: sym.Var = signals.get('v_2_winding_transformer_vtap_f')
    vtap_t: sym.Var = signals.get('v_2_winding_transformer_vtap_t')
    u: sym.Var = signals.get('v_2_winding_transformer_u')
    block: Block = Block(
        name='2-Winding Transformer RMS',
        algebraic_vars=list((pf, qf, pt, qt)),
        in_vars=list((bus3_vm, bus3_va, bus5_vm, bus5_va)),
        out_vars=list((pf, qf, pt, qt)),
        algebraic_eqs=list((
            pf - u * (bus3_vm ** 2 * (gfe / 2 + g) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * bus3_vm * bus5_vm * sym.cos(bus3_va - bus5_va - phi) - b / (m * vtap_f * vtap_t) * bus3_vm * bus5_vm * sym.sin(bus3_va - bus5_va - phi)),
            qf - u * (-bus3_vm ** 2 * (bmu / 2 + b) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * bus3_vm * bus5_vm * sym.sin(bus3_va - bus5_va - phi) + b / (m * vtap_f * vtap_t) * bus3_vm * bus5_vm * sym.cos(bus3_va - bus5_va - phi)),
            pt - u * (bus5_vm ** 2 * (gfe / 2 + g) / vtap_t ** 2 - g / (m * vtap_f * vtap_t) * bus5_vm * bus3_vm * sym.cos(bus3_va - bus5_va - phi) + b / (m * vtap_f * vtap_t) * bus5_vm * bus3_vm * sym.sin(bus3_va - bus5_va - phi)),
            qt - u * (-bus5_vm ** 2 * (bmu / 2 + b) / vtap_t ** 2 + g / (m * vtap_f * vtap_t) * bus5_vm * bus3_vm * sym.sin(bus3_va - bus5_va - phi) + b / (m * vtap_f * vtap_t) * bus5_vm * bus3_vm * sym.cos(bus3_va - bus5_va - phi)),
        )),
        parameters=dict((
            (g, sym.Const(0.0)),
            (b, sym.Const(0.0)),
            (gfe, sym.Const(0.0)),
            (bmu, sym.Const(0.0)),
            (m, sym.Const(1.0)),
            (phi, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt), (enums.VarPowerFlowReferenceType.Vaf, bus3_va), (enums.VarPowerFlowReferenceType.Vmf, bus3_vm), (enums.VarPowerFlowReferenceType.Vmt, bus5_vm), (enums.VarPowerFlowReferenceType.Vat, bus5_va))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.gFe, gfe), (enums.ParamPowerFlowReferenceType.bsh, bmu), (enums.ParamPowerFlowReferenceType.tap_module, m), (enums.ParamPowerFlowReferenceType.tap_phase, phi), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_wptx_rms(signals: T4Signals) -> Block:
    """Construct wptx rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('wptx_pf', enums.VarPowerFlowReferenceType.Pf)
    qf: sym.Var = signals.get('wptx_qf', enums.VarPowerFlowReferenceType.Qf)
    pt: sym.Var = signals.get('wptx_pt', enums.VarPowerFlowReferenceType.Pt)
    qt: sym.Var = signals.get('wptx_qt', enums.VarPowerFlowReferenceType.Qt)
    poi_vm: sym.Var = signals.get('poi_vm', enums.VarPowerFlowReferenceType.Vm)
    poi_va: sym.Var = signals.get('poi_va', enums.VarPowerFlowReferenceType.Va)
    collectorgrid_vm: sym.Var = signals.get('collectorgrid_vm', enums.VarPowerFlowReferenceType.Vm)
    collectorgrid_va: sym.Var = signals.get('collectorgrid_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('wptx_g')
    b: sym.Var = signals.get('wptx_b')
    gfe: sym.Var = signals.get('wptx_gfe')
    bmu: sym.Var = signals.get('wptx_bmu')
    m: sym.Var = signals.get('wptx_m')
    phi: sym.Var = signals.get('wptx_phi')
    vtap_f: sym.Var = signals.get('wptx_vtap_f')
    vtap_t: sym.Var = signals.get('wptx_vtap_t')
    u: sym.Var = signals.get('wptx_u')
    block: Block = Block(
        name='WPTx RMS',
        algebraic_vars=list((pf, qf, pt, qt)),
        in_vars=list((poi_vm, poi_va, collectorgrid_vm, collectorgrid_va)),
        out_vars=list((pf, qf, pt, qt)),
        algebraic_eqs=list((
            pf - u * (poi_vm ** 2 * (gfe / 2 + g) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * poi_vm * collectorgrid_vm * sym.cos(poi_va - collectorgrid_va - phi) - b / (m * vtap_f * vtap_t) * poi_vm * collectorgrid_vm * sym.sin(poi_va - collectorgrid_va - phi)),
            qf - u * (-poi_vm ** 2 * (bmu / 2 + b) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * poi_vm * collectorgrid_vm * sym.sin(poi_va - collectorgrid_va - phi) + b / (m * vtap_f * vtap_t) * poi_vm * collectorgrid_vm * sym.cos(poi_va - collectorgrid_va - phi)),
            pt - u * (collectorgrid_vm ** 2 * (gfe / 2 + g) / vtap_t ** 2 - g / (m * vtap_f * vtap_t) * collectorgrid_vm * poi_vm * sym.cos(poi_va - collectorgrid_va - phi) + b / (m * vtap_f * vtap_t) * collectorgrid_vm * poi_vm * sym.sin(poi_va - collectorgrid_va - phi)),
            qt - u * (-collectorgrid_vm ** 2 * (bmu / 2 + b) / vtap_t ** 2 + g / (m * vtap_f * vtap_t) * collectorgrid_vm * poi_vm * sym.sin(poi_va - collectorgrid_va - phi) + b / (m * vtap_f * vtap_t) * collectorgrid_vm * poi_vm * sym.cos(poi_va - collectorgrid_va - phi)),
        )),
        parameters=dict((
            (g, sym.Const(0.0)),
            (b, sym.Const(0.0)),
            (gfe, sym.Const(0.0)),
            (bmu, sym.Const(0.0)),
            (m, sym.Const(1.0)),
            (phi, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt), (enums.VarPowerFlowReferenceType.Vaf, poi_va), (enums.VarPowerFlowReferenceType.Vmf, poi_vm), (enums.VarPowerFlowReferenceType.Vmt, collectorgrid_vm), (enums.VarPowerFlowReferenceType.Vat, collectorgrid_va))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.gFe, gfe), (enums.ParamPowerFlowReferenceType.bsh, bmu), (enums.ParamPowerFlowReferenceType.tap_module, m), (enums.ParamPowerFlowReferenceType.tap_phase, phi), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_wttx_rms(signals: T4Signals) -> Block:
    """Construct wttx rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('wttx_pf', enums.VarPowerFlowReferenceType.Pf)
    qf: sym.Var = signals.get('wttx_qf', enums.VarPowerFlowReferenceType.Qf)
    pt: sym.Var = signals.get('wttx_pt', enums.VarPowerFlowReferenceType.Pt)
    qt: sym.Var = signals.get('wttx_qt', enums.VarPowerFlowReferenceType.Qt)
    mv_vm: sym.Var = signals.get('mv_vm', enums.VarPowerFlowReferenceType.Vm)
    mv_va: sym.Var = signals.get('mv_va', enums.VarPowerFlowReferenceType.Va)
    lv_vm: sym.Var = signals.get('lv_vm', enums.VarPowerFlowReferenceType.Vm)
    lv_va: sym.Var = signals.get('lv_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('wttx_g')
    b: sym.Var = signals.get('wttx_b')
    gfe: sym.Var = signals.get('wttx_gfe')
    bmu: sym.Var = signals.get('wttx_bmu')
    m: sym.Var = signals.get('wttx_m')
    phi: sym.Var = signals.get('wttx_phi')
    vtap_f: sym.Var = signals.get('wttx_vtap_f')
    vtap_t: sym.Var = signals.get('wttx_vtap_t')
    u: sym.Var = signals.get('wttx_u')
    block: Block = Block(
        name='WTTx RMS',
        algebraic_vars=list((pf, qf, pt, qt)),
        in_vars=list((mv_vm, mv_va, lv_vm, lv_va)),
        out_vars=list((pf, qf, pt, qt)),
        algebraic_eqs=list((
            pf - u * (mv_vm ** 2 * (gfe / 2 + g) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * mv_vm * lv_vm * sym.cos(mv_va - lv_va - phi) - b / (m * vtap_f * vtap_t) * mv_vm * lv_vm * sym.sin(mv_va - lv_va - phi)),
            qf - u * (-mv_vm ** 2 * (bmu / 2 + b) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * mv_vm * lv_vm * sym.sin(mv_va - lv_va - phi) + b / (m * vtap_f * vtap_t) * mv_vm * lv_vm * sym.cos(mv_va - lv_va - phi)),
            pt - u * (lv_vm ** 2 * (gfe / 2 + g) / vtap_t ** 2 - g / (m * vtap_f * vtap_t) * lv_vm * mv_vm * sym.cos(mv_va - lv_va - phi) + b / (m * vtap_f * vtap_t) * lv_vm * mv_vm * sym.sin(mv_va - lv_va - phi)),
            qt - u * (-lv_vm ** 2 * (bmu / 2 + b) / vtap_t ** 2 + g / (m * vtap_f * vtap_t) * lv_vm * mv_vm * sym.sin(mv_va - lv_va - phi) + b / (m * vtap_f * vtap_t) * lv_vm * mv_vm * sym.cos(mv_va - lv_va - phi)),
        )),
        parameters=dict((
            (g, sym.Const(0.0)),
            (b, sym.Const(0.0)),
            (gfe, sym.Const(0.0)),
            (bmu, sym.Const(0.0)),
            (m, sym.Const(1.0)),
            (phi, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt), (enums.VarPowerFlowReferenceType.Vaf, mv_va), (enums.VarPowerFlowReferenceType.Vmf, mv_vm), (enums.VarPowerFlowReferenceType.Vmt, lv_vm), (enums.VarPowerFlowReferenceType.Vat, lv_va))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.gFe, gfe), (enums.ParamPowerFlowReferenceType.bsh, bmu), (enums.ParamPowerFlowReferenceType.tap_module, m), (enums.ParamPowerFlowReferenceType.tap_phase, phi), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_loadtx1_rms(signals: T4Signals) -> Block:
    """Construct loadtx1 rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('loadtx1_pf', enums.VarPowerFlowReferenceType.Pf)
    qf: sym.Var = signals.get('loadtx1_qf', enums.VarPowerFlowReferenceType.Qf)
    pt: sym.Var = signals.get('loadtx1_pt', enums.VarPowerFlowReferenceType.Pt)
    qt: sym.Var = signals.get('loadtx1_qt', enums.VarPowerFlowReferenceType.Qt)
    bus4_vm: sym.Var = signals.get('bus4_vm', enums.VarPowerFlowReferenceType.Vm)
    bus4_va: sym.Var = signals.get('bus4_va', enums.VarPowerFlowReferenceType.Va)
    bus7_vm: sym.Var = signals.get('bus7_vm', enums.VarPowerFlowReferenceType.Vm)
    bus7_va: sym.Var = signals.get('bus7_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('loadtx1_g')
    b: sym.Var = signals.get('loadtx1_b')
    gfe: sym.Var = signals.get('loadtx1_gfe')
    bmu: sym.Var = signals.get('loadtx1_bmu')
    m: sym.Var = signals.get('loadtx1_m')
    phi: sym.Var = signals.get('loadtx1_phi')
    vtap_f: sym.Var = signals.get('loadtx1_vtap_f')
    vtap_t: sym.Var = signals.get('loadtx1_vtap_t')
    u: sym.Var = signals.get('loadtx1_u')
    block: Block = Block(
        name='LoadTx1 RMS',
        algebraic_vars=list((pf, qf, pt, qt)),
        in_vars=list((bus4_vm, bus4_va, bus7_vm, bus7_va)),
        out_vars=list((pf, qf, pt, qt)),
        algebraic_eqs=list((
            pf - u * (bus4_vm ** 2 * (gfe / 2 + g) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * bus4_vm * bus7_vm * sym.cos(bus4_va - bus7_va - phi) - b / (m * vtap_f * vtap_t) * bus4_vm * bus7_vm * sym.sin(bus4_va - bus7_va - phi)),
            qf - u * (-bus4_vm ** 2 * (bmu / 2 + b) / (m * vtap_f) ** 2 - g / (m * vtap_f * vtap_t) * bus4_vm * bus7_vm * sym.sin(bus4_va - bus7_va - phi) + b / (m * vtap_f * vtap_t) * bus4_vm * bus7_vm * sym.cos(bus4_va - bus7_va - phi)),
            pt - u * (bus7_vm ** 2 * (gfe / 2 + g) / vtap_t ** 2 - g / (m * vtap_f * vtap_t) * bus7_vm * bus4_vm * sym.cos(bus4_va - bus7_va - phi) + b / (m * vtap_f * vtap_t) * bus7_vm * bus4_vm * sym.sin(bus4_va - bus7_va - phi)),
            qt - u * (-bus7_vm ** 2 * (bmu / 2 + b) / vtap_t ** 2 + g / (m * vtap_f * vtap_t) * bus7_vm * bus4_vm * sym.sin(bus4_va - bus7_va - phi) + b / (m * vtap_f * vtap_t) * bus7_vm * bus4_vm * sym.cos(bus4_va - bus7_va - phi)),
        )),
        parameters=dict((
            (g, sym.Const(0.0)),
            (b, sym.Const(0.0)),
            (gfe, sym.Const(0.0)),
            (bmu, sym.Const(0.0)),
            (m, sym.Const(1.0)),
            (phi, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt), (enums.VarPowerFlowReferenceType.Vaf, bus4_va), (enums.VarPowerFlowReferenceType.Vmf, bus4_vm), (enums.VarPowerFlowReferenceType.Vmt, bus7_vm), (enums.VarPowerFlowReferenceType.Vat, bus7_va))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.gFe, gfe), (enums.ParamPowerFlowReferenceType.bsh, bmu), (enums.ParamPowerFlowReferenceType.tap_module, m), (enums.ParamPowerFlowReferenceType.tap_phase, phi), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_ac_voltage_source_impedance_rms(signals: T4Signals) -> Block:
    """Construct ac voltage source impedance rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('ac_voltage_source_impedance_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('ac_voltage_source_impedance_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('ac_voltage_source_impedance_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('ac_voltage_source_impedance_qt', enums.VarPowerFlowReferenceType.Qt)
    ac_voltage_source_internal_vm: sym.Var = signals.get('ac_voltage_source_internal_vm', enums.VarPowerFlowReferenceType.Vm)
    ac_voltage_source_internal_va: sym.Var = signals.get('ac_voltage_source_internal_va', enums.VarPowerFlowReferenceType.Va)
    bus2_vm: sym.Var = signals.get('bus2_vm', enums.VarPowerFlowReferenceType.Vm)
    bus2_va: sym.Var = signals.get('bus2_va', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('ac_voltage_source_impedance_g')
    b: sym.Var = signals.get('ac_voltage_source_impedance_b')
    bsh: sym.Var = signals.get('ac_voltage_source_impedance_bsh')
    gsh: sym.Var = signals.get('ac_voltage_source_impedance_gsh')
    vtap_f: sym.Var = signals.get('ac_voltage_source_impedance_vtap_f')
    vtap_t: sym.Var = signals.get('ac_voltage_source_impedance_vtap_t')
    u: sym.Var = signals.get('ac_voltage_source_impedance_u')
    block: Block = Block(
        name='AC Voltage Source impedance RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((ac_voltage_source_internal_vm, ac_voltage_source_internal_va, bus2_vm, bus2_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((ac_voltage_source_internal_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (ac_voltage_source_internal_vm / vtap_f) * (bus2_vm / vtap_t) * sym.cos(ac_voltage_source_internal_va - bus2_va) + b * (ac_voltage_source_internal_vm / vtap_f) * (bus2_vm / vtap_t) * sym.cos(ac_voltage_source_internal_va - bus2_va + 1.5707963267948966)),
            pt - u * ((bus2_vm / vtap_t) ** 2 * (g + gsh / 2) - g * (bus2_vm / vtap_t) * (ac_voltage_source_internal_vm / vtap_f) * sym.cos(bus2_va - ac_voltage_source_internal_va) + b * (bus2_vm / vtap_t) * (ac_voltage_source_internal_vm / vtap_f) * sym.cos(bus2_va - ac_voltage_source_internal_va + 1.5707963267948966)),
            qf - u * ((ac_voltage_source_internal_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (ac_voltage_source_internal_vm / vtap_f) * (bus2_vm / vtap_t) * sym.sin(ac_voltage_source_internal_va - bus2_va) + b * (ac_voltage_source_internal_vm / vtap_f) * (bus2_vm / vtap_t) * sym.sin(ac_voltage_source_internal_va - bus2_va + 1.5707963267948966)),
            qt - u * ((bus2_vm / vtap_t) ** 2 * (-bsh / 2 - b) - g * (bus2_vm / vtap_t) * (ac_voltage_source_internal_vm / vtap_f) * sym.sin(bus2_va - ac_voltage_source_internal_va) + b * (bus2_vm / vtap_t) * (ac_voltage_source_internal_vm / vtap_f) * sym.sin(bus2_va - ac_voltage_source_internal_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, ac_voltage_source_internal_va), (enums.VarPowerFlowReferenceType.Vat, bus2_va), (enums.VarPowerFlowReferenceType.Vmf, ac_voltage_source_internal_vm), (enums.VarPowerFlowReferenceType.Vmt, bus2_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_chopper_neg_rms(signals: T4Signals) -> Block:
    """Construct chopper_neg rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    if_dc: sym.Var = signals.get('chopper_neg_if_dc')
    pf: sym.Var = signals.get('chopper_neg_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('chopper_neg_pt', enums.VarPowerFlowReferenceType.Pt)
    chopper_bus_vdc: sym.Var = signals.get('chopper_bus_vdc', enums.VarPowerFlowReferenceType.Vdc)
    chopperterminal_1_vdc: sym.Var = signals.get('chopperterminal_1_vdc', enums.VarPowerFlowReferenceType.Vdc)
    r: sym.Var = signals.get('chopper_neg_r')
    u: sym.Var = signals.get('chopper_neg_u')
    block: Block = Block(
        name='Chopper_neg RMS',
        algebraic_vars=list((if_dc, pf, pt)),
        in_vars=list((chopper_bus_vdc, chopperterminal_1_vdc)),
        out_vars=list((pf, pt)),
        algebraic_eqs=list((
            r * if_dc - u * (chopper_bus_vdc - chopperterminal_1_vdc),
            pf - u * chopper_bus_vdc * if_dc,
            pt + u * chopperterminal_1_vdc * if_dc,
        )),
        init_eqs=dict((
            (if_dc, u * (chopper_bus_vdc - chopperterminal_1_vdc) / r),
            (pf, u * chopper_bus_vdc * if_dc),
            (pt, -u * chopperterminal_1_vdc * if_dc),
        )),
        post_init_seed_eqs=dict((
            (if_dc, u * (chopper_bus_vdc - chopperterminal_1_vdc) / r),
            (pf, u * chopper_bus_vdc * if_dc),
            (pt, -u * chopperterminal_1_vdc * if_dc),
        )),
        parameters=dict((
            (r, sym.Const(0.01)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vmf, chopper_bus_vdc), (enums.VarPowerFlowReferenceType.Vmt, chopperterminal_1_vdc), (enums.VarPowerFlowReferenceType.If_dc, if_dc), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.dc_line_r_pu, r), (enums.ParamPowerFlowReferenceType.r, r))),
    )
    return block


def _build_chopper_pos_rms(signals: T4Signals) -> Block:
    """Construct chopper_pos rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    if_dc: sym.Var = signals.get('chopper_pos_if_dc')
    pf: sym.Var = signals.get('chopper_pos_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('chopper_pos_pt', enums.VarPowerFlowReferenceType.Pt)
    chopperterminal_vdc: sym.Var = signals.get('chopperterminal_vdc', enums.VarPowerFlowReferenceType.Vdc)
    chopper_bus_vdc: sym.Var = signals.get('chopper_bus_vdc', enums.VarPowerFlowReferenceType.Vdc)
    r: sym.Var = signals.get('chopper_pos_r')
    u: sym.Var = signals.get('chopper_pos_u')
    block: Block = Block(
        name='Chopper_pos RMS',
        algebraic_vars=list((if_dc, pf, pt)),
        in_vars=list((chopperterminal_vdc, chopper_bus_vdc)),
        out_vars=list((pf, pt)),
        algebraic_eqs=list((
            r * if_dc - u * (chopperterminal_vdc - chopper_bus_vdc),
            pf - u * chopperterminal_vdc * if_dc,
            pt + u * chopper_bus_vdc * if_dc,
        )),
        init_eqs=dict((
            (if_dc, u * (chopperterminal_vdc - chopper_bus_vdc) / r),
            (pf, u * chopperterminal_vdc * if_dc),
            (pt, -u * chopper_bus_vdc * if_dc),
        )),
        post_init_seed_eqs=dict((
            (if_dc, u * (chopperterminal_vdc - chopper_bus_vdc) / r),
            (pf, u * chopperterminal_vdc * if_dc),
            (pt, -u * chopper_bus_vdc * if_dc),
        )),
        parameters=dict((
            (r, sym.Const(0.01)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vmf, chopperterminal_vdc), (enums.VarPowerFlowReferenceType.Vmt, chopper_bus_vdc), (enums.VarPowerFlowReferenceType.If_dc, if_dc), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.dc_line_r_pu, r), (enums.ParamPowerFlowReferenceType.r, r))),
    )
    return block


def _build_series_reactor_rms(signals: T4Signals) -> Block:
    """Construct series reactor rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('series_reactor_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('series_reactor_pt', enums.VarPowerFlowReferenceType.Pt)
    qf: sym.Var = signals.get('series_reactor_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('series_reactor_qt', enums.VarPowerFlowReferenceType.Qt)
    lv_vm: sym.Var = signals.get('lv_vm', enums.VarPowerFlowReferenceType.Vm)
    lv_va: sym.Var = signals.get('lv_va', enums.VarPowerFlowReferenceType.Va)
    v_ac_magnitude: sym.Var = signals.get('v_ac_magnitude', enums.VarPowerFlowReferenceType.Vm)
    v_ac_angle: sym.Var = signals.get('v_ac_angle', enums.VarPowerFlowReferenceType.Va)
    g: sym.Var = signals.get('series_reactor_g')
    b: sym.Var = signals.get('series_reactor_b')
    bsh: sym.Var = signals.get('series_reactor_bsh')
    gsh: sym.Var = signals.get('series_reactor_gsh')
    vtap_f: sym.Var = signals.get('series_reactor_vtap_f')
    vtap_t: sym.Var = signals.get('series_reactor_vtap_t')
    u: sym.Var = signals.get('series_reactor_u')
    block: Block = Block(
        name='Series Reactor RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((lv_vm, lv_va, v_ac_magnitude, v_ac_angle)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            pf - u * ((lv_vm / vtap_f) ** 2 * (g + gsh / 2) - g * (lv_vm / vtap_f) * (v_ac_magnitude / vtap_t) * sym.cos(lv_va - v_ac_angle) + b * (lv_vm / vtap_f) * (v_ac_magnitude / vtap_t) * sym.cos(lv_va - v_ac_angle + 1.5707963267948966)),
            pt - u * ((v_ac_magnitude / vtap_t) ** 2 * (g + gsh / 2) - g * (v_ac_magnitude / vtap_t) * (lv_vm / vtap_f) * sym.cos(v_ac_angle - lv_va) + b * (v_ac_magnitude / vtap_t) * (lv_vm / vtap_f) * sym.cos(v_ac_angle - lv_va + 1.5707963267948966)),
            qf - u * ((lv_vm / vtap_f) ** 2 * (-bsh / 2 - b) - g * (lv_vm / vtap_f) * (v_ac_magnitude / vtap_t) * sym.sin(lv_va - v_ac_angle) + b * (lv_vm / vtap_f) * (v_ac_magnitude / vtap_t) * sym.sin(lv_va - v_ac_angle + 1.5707963267948966)),
            qt - u * ((v_ac_magnitude / vtap_t) ** 2 * (-bsh / 2 - b) - g * (v_ac_magnitude / vtap_t) * (lv_vm / vtap_f) * sym.sin(v_ac_angle - lv_va) + b * (v_ac_magnitude / vtap_t) * (lv_vm / vtap_f) * sym.sin(v_ac_angle - lv_va + 1.5707963267948966)),
        )),
        parameters=dict((
            (g, sym.Const(5)),
            (b, sym.Const(-12)),
            (bsh, sym.Const(0.03)),
            (gsh, sym.Const(0.0)),
            (vtap_f, sym.Const(1.0)),
            (vtap_t, sym.Const(1.0)),
        )),
        event_dict=dict((
            (u, sym.Const(1)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, lv_va), (enums.VarPowerFlowReferenceType.Vat, v_ac_angle), (enums.VarPowerFlowReferenceType.Vmf, lv_vm), (enums.VarPowerFlowReferenceType.Vmt, v_ac_magnitude), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.g, g), (enums.ParamPowerFlowReferenceType.b, b), (enums.ParamPowerFlowReferenceType.bsh, bsh), (enums.ParamPowerFlowReferenceType.shunt_g_pu, gsh), (enums.ParamPowerFlowReferenceType.vtap_f, vtap_f), (enums.ParamPowerFlowReferenceType.vtap_t, vtap_t))),
    )
    return block


def _build_grid_side_converter(signals: T4Signals) -> Block:
    """Construct grid-side converter as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    p_ac: sym.Var = signals.get('p_ac', enums.VarPowerFlowReferenceType.Pt)
    q_ac: sym.Var = signals.get('q_ac', enums.VarPowerFlowReferenceType.Qt)
    p_dc: sym.Var = signals.get('p_dc', enums.VarPowerFlowReferenceType.Pf)
    i_ac: sym.Var = signals.get('i_ac', enums.VarPowerFlowReferenceType.Im)
    i_dc: sym.Var = signals.get('i_dc', enums.VarPowerFlowReferenceType.Idc)
    p_dc_positive: sym.Var = signals.get('p_dc_positive', enums.VarPowerFlowReferenceType.Pfp_vsc)
    p_dc_negative: sym.Var = signals.get('p_dc_negative', enums.VarPowerFlowReferenceType.Pfn_vsc)
    v_dc_positive: sym.Var = signals.get('v_dc_positive', enums.VarPowerFlowReferenceType.Vdc)
    v_dc_negative: sym.Var = signals.get('v_dc_negative', enums.VarPowerFlowReferenceType.Vdc)
    v_ac_magnitude: sym.Var = signals.get('v_ac_magnitude', enums.VarPowerFlowReferenceType.Vm)
    v_ac_angle: sym.Var = signals.get('v_ac_angle', enums.VarPowerFlowReferenceType.Va)
    modulation_real: sym.Var = signals.get('modulation_real')
    modulation_imag: sym.Var = signals.get('modulation_imag')
    block: Block = Block(
        name='Grid-side converter',
        algebraic_vars=list((p_ac, q_ac, p_dc, i_ac, i_dc, p_dc_positive, p_dc_negative)),
        in_vars=list((v_dc_positive, v_dc_negative, v_ac_magnitude, v_ac_angle)),
        out_vars=list((p_ac, q_ac, p_dc, i_ac, i_dc, p_dc_positive, p_dc_negative)),
        algebraic_eqs=list((
            v_ac_magnitude * sym.cos(v_ac_angle) - 1.0649955403405122 * (v_dc_positive * 0.575 - v_dc_negative * 0.575) * modulation_real,
            v_ac_magnitude * sym.sin(v_ac_angle) - 1.0649955403405122 * (v_dc_positive * 0.575 - v_dc_negative * 0.575) * modulation_imag,
            p_dc + p_ac,
            i_ac - sym.sqrt(p_ac * p_ac + q_ac * q_ac + 1e-09) / (v_ac_magnitude + 1e-09),
            i_dc - p_dc / (v_dc_positive - v_dc_negative + 1e-09),
            p_dc_positive - v_dc_positive * i_dc,
            p_dc_negative - -v_dc_negative * i_dc,
        )),
        init_eqs=dict((
            (modulation_real, v_ac_magnitude * sym.cos(v_ac_angle) / (1.0649955403405122 * (v_dc_positive * 0.575 - v_dc_negative * 0.575) + 1e-12)),
            (modulation_imag, v_ac_magnitude * sym.sin(v_ac_angle) / (1.0649955403405122 * (v_dc_positive * 0.575 - v_dc_negative * 0.575) + 1e-12)),
            (i_ac, sym.sqrt(p_ac * p_ac + q_ac * q_ac + 1e-09) / (v_ac_magnitude + 1e-09)),
            (p_dc, 0.0 - p_ac),
            (i_dc, p_dc / (v_dc_positive - v_dc_negative + 1e-09)),
            (p_dc_positive, v_dc_positive * i_dc),
            (p_dc_negative, -v_dc_negative * i_dc),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vf_dc, v_dc_positive), (enums.VarPowerFlowReferenceType.Vt_dc, v_dc_negative), (enums.VarPowerFlowReferenceType.Vmt, v_ac_magnitude), (enums.VarPowerFlowReferenceType.Vat, v_ac_angle), (enums.VarPowerFlowReferenceType.Pf, p_dc), (enums.VarPowerFlowReferenceType.Pt, p_ac), (enums.VarPowerFlowReferenceType.Qt, q_ac), (enums.VarPowerFlowReferenceType.Im, i_ac), (enums.VarPowerFlowReferenceType.Idc, i_dc), (enums.VarPowerFlowReferenceType.Pfp_vsc, p_dc_positive), (enums.VarPowerFlowReferenceType.Pfn_vsc, p_dc_negative))),
        children=list((_build_t4_control(signals),)),
    )
    return _arrange_children(block)


def _build_t4_control(signals: T4Signals) -> Block:
    """Construct t4 control as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    v_ac_magnitude: sym.Var = signals.get('v_ac_magnitude', enums.VarPowerFlowReferenceType.Vm)
    v_ac_angle: sym.Var = signals.get('v_ac_angle', enums.VarPowerFlowReferenceType.Va)
    p_ac: sym.Var = signals.get('p_ac', enums.VarPowerFlowReferenceType.Pt)
    q_ac: sym.Var = signals.get('q_ac', enums.VarPowerFlowReferenceType.Qt)
    block: Block = Block(
        name='T4 control',
        in_vars=list((v_ac_magnitude, v_ac_angle, p_ac, q_ac)),
        children=list((_build_measurements_and_pll(signals), _build_wind_plant_control(signals), _build_outer_voltage_and_frt_control(signals), _build_inner_current_control(signals), _build_dc_current_command(signals), _build_chopper_hysteresis(signals), _build_converter_voltage_normalization(signals), _build_positive_dc_pole_measurement(signals), _build_negative_dc_pole_measurement(signals), _build_converter_current_measurement(signals), _build_converter_voltage_measurement(signals), _build_plant_voltage_measurement(signals), _build_plant_current_measurement(signals), _build_plant_phase_measurement(signals))),
    )
    return _arrange_children(block)


def _build_measurements_and_pll(signals: T4Signals) -> Block:
    """Construct measurements and pll as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    positive_dc_pole_measurement_udc_p: sym.Var = signals.get('positive_dc_pole_measurement_udc_p')
    negative_dc_pole_measurement_udc_n: sym.Var = signals.get('negative_dc_pole_measurement_udc_n')
    converter_voltage_measurement_vr: sym.Var = signals.get('converter_voltage_measurement_vr')
    converter_voltage_measurement_vi: sym.Var = signals.get('converter_voltage_measurement_vi')
    converter_current_measurement_ir: sym.Var = signals.get('converter_current_measurement_ir')
    converter_current_measurement_ii: sym.Var = signals.get('converter_current_measurement_ii')
    v_dc_filtered: sym.Var = signals.get('v_dc_filtered')
    v_dc_raw: sym.Var = signals.get('v_dc_raw')
    v_d: sym.Var = signals.get('v_d')
    v_q: sym.Var = signals.get('v_q')
    i_d: sym.Var = signals.get('i_d')
    i_q: sym.Var = signals.get('i_q')
    ac_voltage_magnitude_vlv_out: sym.Var = signals.get('ac_voltage_magnitude_vlv_out')
    sin_theta: sym.Var = signals.get('sin_theta')
    cos_theta: sym.Var = signals.get('cos_theta')
    frequency_pu: sym.Var = signals.get('frequency_pu')
    dc_voltage_filter_time: sym.Var = signals.get('dc_voltage_filter_time')
    direction_v: sym.Var = signals.get('measurements_and_pll_direction_v')
    voltage_dq_filter_time: sym.Var = signals.get('voltage_dq_filter_time')
    pll_kp: sym.Var = signals.get('pll_kp')
    pll_ki: sym.Var = signals.get('pll_ki')
    pll_frequency_hz: sym.Var = signals.get('pll_frequency_hz')
    pll_filter_time: sym.Var = signals.get('pll_filter_time')
    direction_i: sym.Var = signals.get('measurements_and_pll_direction_i')
    current_dq_filter_time: sym.Var = signals.get('current_dq_filter_time')
    block: Block = Block(
        name='Measurements and PLL',
        in_vars=list((positive_dc_pole_measurement_udc_p, negative_dc_pole_measurement_udc_n, converter_voltage_measurement_vr, converter_voltage_measurement_vi, converter_current_measurement_ir, converter_current_measurement_ii)),
        out_vars=list((v_dc_filtered, v_dc_raw, v_d, v_q, i_d, i_q, ac_voltage_magnitude_vlv_out, sin_theta, cos_theta, frequency_pu)),
        init_eqs=dict((
            (v_dc_filtered, sym.Const(1.0)),
            (v_dc_raw, sym.Const(1.0)),
            (sin_theta, sym.Const(0.0)),
            (cos_theta, sym.Const(1.0)),
            (frequency_pu, sym.Const(1.0)),
            (v_d, sym.Const(1.0)),
            (v_q, sym.Const(0.0)),
            (i_d, sym.Const(1.0)),
            (i_q, sym.Const(0.0)),
            (ac_voltage_magnitude_vlv_out, sym.Const(1.0)),
        )),
        event_dict=dict((
            (dc_voltage_filter_time, sym.Const(0.0011)),
            (direction_v, sym.Const(1.0)),
            (voltage_dq_filter_time, sym.Const(0.004)),
            (pll_kp, sym.Const(50.0)),
            (pll_ki, sym.Const(200.0)),
            (pll_frequency_hz, sym.Const(60.0)),
            (pll_filter_time, sym.Const(7.5e-05)),
            (direction_i, sym.Const(-1.0)),
            (current_dq_filter_time, sym.Const(0.00016)),
        )),
        children=list((_build_pll(signals), _build_dc_voltage_calculation(signals), _build_dc_voltage_filter(signals), _build_ac_voltage_magnitude(signals), _build_voltage_alpha_beta_to_dq(signals), _build_current_alpha_beta_to_dq(signals))),
    )
    return _arrange_children(block)


def _build_pll(signals: T4Signals) -> Block:
    """Construct pll as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    voltage_q_filter: sym.Var = signals.get('pll_voltage_q_filter')
    angle: sym.Var = signals.get('pll_angle')
    integral: sym.Var = signals.get('pll_integral')
    unwrapped_angle: sym.Var = signals.get('pll_unwrapped_angle')
    cos_theta: sym.Var = signals.get('cos_theta')
    frequency_pu: sym.Var = signals.get('frequency_pu')
    frequency_correction: sym.Var = signals.get('pll_frequency_correction')
    wrapped_angle: sym.Var = signals.get('pll_wrapped_angle')
    sin_theta: sym.Var = signals.get('sin_theta')
    converter_voltage_measurement_vr: sym.Var = signals.get('converter_voltage_measurement_vr')
    converter_voltage_measurement_vi: sym.Var = signals.get('converter_voltage_measurement_vi')
    pll_uq_w_pu: sym.Var = signals.get('pll_pll_uq_w_pu')
    q_out: sym.Var = signals.get('pll_q_out')
    frequency_hz: sym.Var = signals.get('pll_frequency_hz')
    n: sym.Var = signals.get('pll_n')
    direction: sym.Var = signals.get('pll_direction')
    filter_time: sym.Var = signals.get('pll_filter_time')
    ki: sym.Var = signals.get('pll_ki')
    kp: sym.Var = signals.get('pll_kp')
    d_pll_voltage_q_filter: sym.Var = signals.get('d_pll_voltage_q_filter', derivative_of=voltage_q_filter)
    d_pll_angle: sym.Var = signals.get('d_pll_angle', derivative_of=angle)
    d_pll_integral: sym.Var = signals.get('d_pll_integral', derivative_of=integral)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='PLL',
        state_vars=list((voltage_q_filter, angle, integral)),
        algebraic_vars=list((unwrapped_angle, cos_theta, frequency_pu, frequency_correction, wrapped_angle, sin_theta, q_out)),
        diff_vars=list((d_pll_voltage_q_filter, d_pll_angle, d_pll_integral)),
        in_vars=list((converter_voltage_measurement_vr, converter_voltage_measurement_vi)),
        out_vars=list((sin_theta, cos_theta, frequency_pu)),
        state_eqs=list((
            (q_out - voltage_q_filter) / ((sym.heaviside(filter_time) + sym.heaviside(-filter_time)) * filter_time + (1.0 - (sym.heaviside(filter_time) + sym.heaviside(-filter_time))) * 1e-06),
            frequency_correction,
            ki * voltage_q_filter,
        )),
        algebraic_eqs=list((
            unwrapped_angle - angle,
            cos_theta - sym.cos(wrapped_angle),
            frequency_pu - (frequency_hz * 6.283185307179586 + frequency_correction) / (frequency_hz * 6.283185307179586),
            frequency_correction - (kp * voltage_q_filter + integral),
            wrapped_angle - (unwrapped_angle - sym.floor(unwrapped_angle / n) * n),
            sin_theta - sym.sin(wrapped_angle),
            # ab2dq: Sum 1456 -> gain 616 -> Goto q -> From 261.
            q_out - direction * (-converter_voltage_measurement_vr * sin_theta
                                 + converter_voltage_measurement_vi * cos_theta),
        )),
        inequalities=list((
            sym.Comparison(filter_time, sym.CmpOp.GT, 0.0),
        )),
        init_eqs=dict((
            (frequency_correction, sym.Const(0.0)),
            (integral, sym.Const(0.0)),
            (angle, sym.atan(converter_voltage_measurement_vi / ((sym.heaviside(converter_voltage_measurement_vr) + sym.heaviside(-converter_voltage_measurement_vr)) * converter_voltage_measurement_vr + (1.0 - (sym.heaviside(converter_voltage_measurement_vr) + sym.heaviside(-converter_voltage_measurement_vr))) * 1e-06))),
            (voltage_q_filter, sym.Const(0.0)),
            (frequency_pu, sym.Const(1.0)),
            (sin_theta, sym.sin(angle)),
            (cos_theta, sym.cos(angle)),
            (pll_uq_w_pu, sym.Const(1.0)),
            (wrapped_angle, angle),
            (q_out, sym.Const(0.0)),
            (unwrapped_angle, sym.Const(0.0)),
        )),
        post_init_seed_eqs=dict((
            (frequency_pu, (frequency_hz * 6.283185307179586 + frequency_correction) / (frequency_hz * 6.283185307179586)),
        )),
        event_dict=dict((
            (n, sym.Const(6.283185307179586)),
            (direction, sym.Const(1.0)),
        )),
    )
    return block


def _build_dc_voltage_calculation(signals: T4Signals) -> Block:
    """Construct dc voltage calculation as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    v_dc_raw: sym.Var = signals.get('v_dc_raw')
    positive_dc_pole_measurement_udc_p: sym.Var = signals.get('positive_dc_pole_measurement_udc_p')
    negative_dc_pole_measurement_udc_n: sym.Var = signals.get('negative_dc_pole_measurement_udc_n')
    k: sym.Var = signals.get('dc_voltage_calculation_k')
    multiply_1_k_proc_selfix_const_0: sym.Var = signals.get('dc_voltage_calculation_multiply_1_k_proc_selfix_const_0')
    multiply_1_k_proc_selfix_1: sym.Var = signals.get('dc_voltage_calculation_multiply_1_k_proc_selfix_1')
    block: Block = Block(
        name='DC voltage calculation',
        algebraic_vars=list((v_dc_raw,)),
        in_vars=list((positive_dc_pole_measurement_udc_p, negative_dc_pole_measurement_udc_n)),
        out_vars=list((v_dc_raw,)),
        algebraic_eqs=list((
            v_dc_raw - (1.0 - multiply_1_k_proc_selfix_1) * ((positive_dc_pole_measurement_udc_p + negative_dc_pole_measurement_udc_n) / ((sym.heaviside(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k))) * (multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k) + (1.0 - (sym.heaviside(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k)))) * 1e-06)),
        )),
        event_dict=dict((
            (k, sym.Const(2.0)),
        )),
        mode_dict=dict((
            (multiply_1_k_proc_selfix_const_0, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_1, sym.Const(0.0)),
        )),
        procedural_logic=list((
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_const_0.name, output_var_uid=multiply_1_k_proc_selfix_const_0.uid, condition_expr=sym.heaviside(k + 1e-06) * sym.heaviside(0.0 - k + 1e-06), name='Multiply 1/K__proc_selfix_const_0'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_1.name, output_var_uid=multiply_1_k_proc_selfix_1.uid, condition_expr=sym.heaviside(k + 1e-06) * sym.heaviside(0.0 - k + 1e-06), name='Multiply 1/K__proc_selfix_1'),
        )),
    )
    return block


def _build_dc_voltage_filter(signals: T4Signals) -> Block:
    """Construct dc voltage filter as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    dc_voltage_filtered_state: sym.Var = signals.get('dc_voltage_filtered_state')
    v_dc_filtered: sym.Var = signals.get('v_dc_filtered')
    v_dc_raw: sym.Var = signals.get('v_dc_raw')
    time: sym.Var = signals.get('dc_voltage_filter_time')
    d_dc_voltage_filtered_state: sym.Var = signals.get('d_dc_voltage_filtered_state', derivative_of=dc_voltage_filtered_state)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='DC voltage filter',
        state_vars=list((dc_voltage_filtered_state,)),
        algebraic_vars=list((v_dc_filtered,)),
        diff_vars=list((d_dc_voltage_filtered_state,)),
        in_vars=list((v_dc_raw,)),
        out_vars=list((v_dc_filtered,)),
        state_eqs=list((
            (v_dc_raw - dc_voltage_filtered_state) / ((sym.heaviside(time) + sym.heaviside(-time)) * time + (1.0 - (sym.heaviside(time) + sym.heaviside(-time))) * 1e-06),
        )),
        algebraic_eqs=list((
            v_dc_filtered - dc_voltage_filtered_state,
        )),
        inequalities=list((
            sym.Comparison(time, sym.CmpOp.GT, 0.0),
        )),
        init_eqs=dict((
            (dc_voltage_filtered_state, v_dc_raw),
        )),
    )
    return block


def _build_ac_voltage_magnitude(signals: T4Signals) -> Block:
    """Construct ac voltage magnitude as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vlv_out: sym.Var = signals.get('ac_voltage_magnitude_vlv_out')
    v_d: sym.Var = signals.get('v_d')
    v_q: sym.Var = signals.get('v_q')
    block: Block = Block(
        name='AC voltage magnitude',
        algebraic_vars=list((vlv_out,)),
        in_vars=list((v_d, v_q)),
        out_vars=list((vlv_out,)),
        algebraic_eqs=list((
            vlv_out - sym.sqrt(sym.abs(v_d * v_d + v_q * v_q)),
        )),
    )
    return block


def _build_voltage_alpha_beta_to_dq(signals: T4Signals) -> Block:
    """Construct voltage alpha-beta to dq as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    state_1: sym.Var = signals.get('voltage_alpha_beta_to_dq_state_1')
    state_2: sym.Var = signals.get('voltage_alpha_beta_to_dq_state_2')
    v_q: sym.Var = signals.get('v_q')
    v_d: sym.Var = signals.get('v_d')
    converter_voltage_measurement_vr: sym.Var = signals.get('converter_voltage_measurement_vr')
    converter_voltage_measurement_vi: sym.Var = signals.get('converter_voltage_measurement_vi')
    sin_theta: sym.Var = signals.get('sin_theta')
    cos_theta: sym.Var = signals.get('cos_theta')
    voltage_dq_filter_time: sym.Var = signals.get('voltage_dq_filter_time')
    q_out: sym.Var = signals.get('voltage_alpha_beta_to_dq_q_out')
    d_out: sym.Var = signals.get('voltage_alpha_beta_to_dq_d_out')
    direction: sym.Var = signals.get('measurements_and_pll_direction_v')
    d_voltage_alpha_beta_to_dq_state_1: sym.Var = signals.get('d_voltage_alpha_beta_to_dq_state_1', derivative_of=state_1)
    d_voltage_alpha_beta_to_dq_state_2: sym.Var = signals.get('d_voltage_alpha_beta_to_dq_state_2', derivative_of=state_2)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Voltage alpha-beta to dq',
        state_vars=list((state_1, state_2)),
        algebraic_vars=list((v_q, v_d, q_out, d_out)),
        diff_vars=list((d_voltage_alpha_beta_to_dq_state_1, d_voltage_alpha_beta_to_dq_state_2)),
        in_vars=list((converter_voltage_measurement_vr, converter_voltage_measurement_vi, sin_theta, cos_theta)),
        out_vars=list((v_d, v_q)),
        state_eqs=list((
            (q_out - state_1) / ((sym.heaviside(voltage_dq_filter_time) + sym.heaviside(-voltage_dq_filter_time)) * voltage_dq_filter_time + (1.0 - (sym.heaviside(voltage_dq_filter_time) + sym.heaviside(-voltage_dq_filter_time))) * 1e-06),
            (d_out - state_2) / ((sym.heaviside(voltage_dq_filter_time) + sym.heaviside(-voltage_dq_filter_time)) * voltage_dq_filter_time + (1.0 - (sym.heaviside(voltage_dq_filter_time) + sym.heaviside(-voltage_dq_filter_time))) * 1e-06),
        )),
        algebraic_eqs=list((
            v_q - state_1,
            v_d - state_2,
            # Preserve the graphical ab2dq0 outputs as actual algebraic producers.
            q_out - direction * (-converter_voltage_measurement_vr * sin_theta
                                 + converter_voltage_measurement_vi * cos_theta),
            d_out - direction * (converter_voltage_measurement_vr * cos_theta
                                 + converter_voltage_measurement_vi * sin_theta),
        )),
        init_eqs=dict((
            (state_2, v_d),
            (state_1, v_q),
            (v_d, sym.Const(0.0)),
            (v_q, sym.Const(0.0)),
            (sin_theta, sym.Const(0.0)),
            (cos_theta, sym.Const(0.0)),
        )),
    )
    return block


def _build_current_alpha_beta_to_dq(signals: T4Signals) -> Block:
    """Construct current alpha-beta to dq as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    state_1: sym.Var = signals.get('current_alpha_beta_to_dq_state_1')
    state_2: sym.Var = signals.get('current_alpha_beta_to_dq_state_2')
    i_q: sym.Var = signals.get('i_q')
    i_d: sym.Var = signals.get('i_d')
    converter_current_measurement_ir: sym.Var = signals.get('converter_current_measurement_ir')
    converter_current_measurement_ii: sym.Var = signals.get('converter_current_measurement_ii')
    sin_theta: sym.Var = signals.get('sin_theta')
    cos_theta: sym.Var = signals.get('cos_theta')
    q_out: sym.Var = signals.get('current_alpha_beta_to_dq_q_out')
    current_dq_filter_time: sym.Var = signals.get('current_dq_filter_time')
    d_out: sym.Var = signals.get('current_alpha_beta_to_dq_d_out')
    direction: sym.Var = signals.get('measurements_and_pll_direction_i')
    d_current_alpha_beta_to_dq_state_1: sym.Var = signals.get('d_current_alpha_beta_to_dq_state_1', derivative_of=state_1)
    d_current_alpha_beta_to_dq_state_2: sym.Var = signals.get('d_current_alpha_beta_to_dq_state_2', derivative_of=state_2)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Current alpha-beta to dq',
        state_vars=list((state_1, state_2)),
        algebraic_vars=list((i_q, i_d, q_out, d_out)),
        diff_vars=list((d_current_alpha_beta_to_dq_state_1, d_current_alpha_beta_to_dq_state_2)),
        in_vars=list((converter_current_measurement_ir, converter_current_measurement_ii, sin_theta, cos_theta)),
        out_vars=list((i_d, i_q)),
        state_eqs=list((
            (q_out - state_1) / ((sym.heaviside(current_dq_filter_time) + sym.heaviside(-current_dq_filter_time)) * current_dq_filter_time + (1.0 - (sym.heaviside(current_dq_filter_time) + sym.heaviside(-current_dq_filter_time))) * 1e-06),
            (d_out - state_2) / ((sym.heaviside(current_dq_filter_time) + sym.heaviside(-current_dq_filter_time)) * current_dq_filter_time + (1.0 - (sym.heaviside(current_dq_filter_time) + sym.heaviside(-current_dq_filter_time))) * 1e-06),
        )),
        algebraic_eqs=list((
            i_q - state_1,
            i_d - state_2,
            # Use the exported current direction, which is -1 in T4.
            q_out - direction * (-converter_current_measurement_ir * sin_theta
                                 + converter_current_measurement_ii * cos_theta),
            d_out - direction * (converter_current_measurement_ir * cos_theta
                                 + converter_current_measurement_ii * sin_theta),
        )),
        init_eqs=dict((
            (state_2, i_d),
            (state_1, i_q),
            (i_d, sym.Const(0.0)),
            (i_q, sym.Const(0.0)),
            (sin_theta, sym.Const(0.0)),
            (cos_theta, sym.Const(0.0)),
        )),
    )
    return block


def _build_wind_plant_control(signals: T4Signals) -> Block:
    """Construct wind plant control as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    plant_voltage_measurement_ur: sym.Var = signals.get('plant_voltage_measurement_ur', enums.VarPowerFlowReferenceType.URt)
    plant_voltage_measurement_ui: sym.Var = signals.get('plant_voltage_measurement_ui', enums.VarPowerFlowReferenceType.UIt)
    plant_current_measurement_ir: sym.Var = signals.get('plant_current_measurement_ir')
    plant_current_measurement_ii: sym.Var = signals.get('plant_current_measurement_ii')
    plant_phase_measurement_sinphi_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_sinphi_phase_meter_1532')
    plant_phase_measurement_cosphi_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_cosphi_phase_meter_1532')
    plant_phase_measurement_fmeas_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_fmeas_phase_meter_1532')
    plant_reactive_voltage_control_duref: sym.Var = signals.get('plant_reactive_voltage_control_duref')
    plant_power_measurements_wpc_tdel: sym.Var = signals.get('plant_power_measurements_wpc_tdel')
    plant_power_measurements_wpc_tlength: sym.Var = signals.get('plant_power_measurements_wpc_tlength')
    plant_power_measurements_wpc_avg_init: sym.Var = signals.get('plant_power_measurements_wpc_avg_init')
    plant_reference_initialization_wpc_qpoi_pu: sym.Var = signals.get('plant_reference_initialization_wpc_qpoi_pu')
    plant_reactive_voltage_control_wpc_kp_q: sym.Var = signals.get('plant_reactive_voltage_control_wpc_kp_q')
    plant_reactive_voltage_control_wpc_ki_q: sym.Var = signals.get('plant_reactive_voltage_control_wpc_ki_q')
    plant_reactive_voltage_control_wpc_du_max: sym.Var = signals.get('plant_reactive_voltage_control_wpc_du_max')
    plant_reactive_voltage_control_wpc_du_min: sym.Var = signals.get('plant_reactive_voltage_control_wpc_du_min')
    block: Block = Block(
        name='Wind plant control',
        in_vars=list((plant_voltage_measurement_ur, plant_voltage_measurement_ui, plant_current_measurement_ir, plant_current_measurement_ii, plant_phase_measurement_sinphi_phase_meter_1532, plant_phase_measurement_cosphi_phase_meter_1532, plant_phase_measurement_fmeas_phase_meter_1532)),
        out_vars=list((plant_reactive_voltage_control_duref,)),
        event_dict=dict((
            (plant_power_measurements_wpc_tdel, sym.Const(0.001)),
            (plant_power_measurements_wpc_tlength, sym.Const(0.01667)),
            (plant_power_measurements_wpc_avg_init, sym.Const(0.0)),
            (plant_reference_initialization_wpc_qpoi_pu, sym.Const(0.0)),
            (plant_reactive_voltage_control_wpc_kp_q, sym.Const(0.5)),
            (plant_reactive_voltage_control_wpc_ki_q, sym.Const(5.0)),
            (plant_reactive_voltage_control_wpc_du_max, sym.Const(1.0)),
            (plant_reactive_voltage_control_wpc_du_min, sym.Const(-1.0)),
        )),
        children=list((_build_disabled_voltage_bias(signals), _build_plant_reference_initialization(signals), _build_plant_reactive_voltage_control(signals), _build_plant_power_measurements(signals))),
    )
    return _arrange_children(block)


def _build_disabled_voltage_bias(signals: T4Signals) -> Block:
    """Construct disabled voltage bias as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    plant_reference_initialization_yo: sym.Var = signals.get('plant_reference_initialization_yo')
    block: Block = Block(
        name='Disabled voltage bias',
        algebraic_vars=list((plant_reference_initialization_yo,)),
        out_vars=list((plant_reference_initialization_yo,)),
        algebraic_eqs=list((
            plant_reference_initialization_yo,
        )),
    )
    return block


def _build_plant_reference_initialization(signals: T4Signals) -> Block:
    """Construct plant reference initialization as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    state: sym.Var = signals.get('plant_reference_initialization_state')
    aux_1: sym.Var = signals.get('plant_reference_initialization_aux_1')
    aux_2: sym.Var = signals.get('plant_reference_initialization_aux_2')
    qref: sym.Var = signals.get('plant_reference_initialization_qref')
    rc: sym.Var = signals.get('plant_reference_initialization_rc')
    rv: sym.Var = signals.get('plant_reference_initialization_rv')
    t: sym.Var = signals.get('plant_reference_initialization_t')
    t_2: sym.Var = signals.get('plant_reference_initialization_t_2')
    plant_power_measurements_p_meas: sym.Var = signals.get('plant_power_measurements_p_meas')
    plant_power_measurements_q_meas: sym.Var = signals.get('plant_power_measurements_q_meas')
    yo: sym.Var = signals.get('plant_reference_initialization_yo')
    wpc_qpoi_pu: sym.Var = signals.get('plant_reference_initialization_wpc_qpoi_pu')
    c: sym.Var = signals.get('plant_reference_initialization_c')
    c_2: sym.Var = signals.get('plant_reference_initialization_c_2')
    c_3: sym.Var = signals.get('plant_reference_initialization_c_3')
    k: sym.Var = signals.get('plant_reference_initialization_k')
    yi_greater_than_c_proc_select_const_0: sym.Var = signals.get('plant_reference_initialization_yi_greater_than_c_proc_select_const_0')
    yi_greater_than_c_proc_select_const_0_2: sym.Var = signals.get('plant_reference_initialization_yi_greater_than_c_proc_select_const_0_2')
    rc_ctrl_proc_select_0: sym.Var = signals.get('plant_reference_initialization_rc_ctrl_proc_select_0')
    switch_sig_2_1_by_sig_bool_proc_select_0: sym.Var = signals.get('plant_reference_initialization_switch_sig_2_1_by_sig_bool_proc_select_0')
    switch_sig_2_1_by_sig_bool_proc_select_0_2: sym.Var = signals.get('plant_reference_initialization_switch_sig_2_1_by_sig_bool_proc_select_0_2')
    glob_time: sym.Var = signals.get('glob_time')
    d_plant_reference_initialization_state: sym.Var = signals.get('d_plant_reference_initialization_state', derivative_of=state)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Plant reference initialization',
        state_vars=list((state,)),
        algebraic_vars=list((aux_1, aux_2, qref, rc, rv, t, t_2)),
        diff_vars=list((d_plant_reference_initialization_state,)),
        in_vars=list((plant_power_measurements_p_meas, plant_power_measurements_q_meas, yo)),
        out_vars=list((qref, rc, rv)),
        state_eqs=list((
            switch_sig_2_1_by_sig_bool_proc_select_0 * c_3 + (1.0 - switch_sig_2_1_by_sig_bool_proc_select_0) * (k * (wpc_qpoi_pu - plant_power_measurements_q_meas)),
        )),
        algebraic_eqs=list((
            aux_1 - yi_greater_than_c_proc_select_const_0,
            aux_2 - yi_greater_than_c_proc_select_const_0_2,
            qref - wpc_qpoi_pu,
            rc - rc_ctrl_proc_select_0,
            rv - (switch_sig_2_1_by_sig_bool_proc_select_0_2 * state + (1.0 - switch_sig_2_1_by_sig_bool_proc_select_0_2) * yo),
            t - glob_time,
            t_2 - glob_time,
        )),
        init_eqs=dict((
            (yo, sym.Const(0.0)),
            (state, rv),
            (rc, sym.Const(0.0)),
            (rv, sym.Const(-0.17)),
            (plant_power_measurements_q_meas, wpc_qpoi_pu),
        )),
        event_dict=dict((
            (c, sym.Const(0.0)),
            (c_2, sym.Const(0.0)),
            (c_3, sym.Const(0.0)),
            (k, sym.Const(10.0)),
        )),
        mode_dict=dict((
            (yi_greater_than_c_proc_select_const_0, sym.Const(0.0)),
            (yi_greater_than_c_proc_select_const_0_2, sym.Const(0.0)),
            (rc_ctrl_proc_select_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_bool_proc_select_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_bool_proc_select_0_2, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=yi_greater_than_c_proc_select_const_0.name, output_var_uid=yi_greater_than_c_proc_select_const_0.uid, source_expr=sym.heaviside(sym.heaviside(t - c - 1e-06) - 0.5 - 1e-06), name='yi greater than C__proc_select_const_0'),
            SampledValueLogic(output_var_name=yi_greater_than_c_proc_select_const_0_2.name, output_var_uid=yi_greater_than_c_proc_select_const_0_2.uid, source_expr=sym.heaviside(sym.heaviside(t_2 - c_2 - 1e-06) - 0.5 - 1e-06), name='yi greater than C__proc_select_const_0'),
            SampledValueLogic(output_var_name=rc_ctrl_proc_select_0.name, output_var_uid=rc_ctrl_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(0.0 - glob_time - 1e-06) * sym.heaviside(glob_time - -1.0 - 1e-06) - 0.5 - 1e-06), name='RC_Ctrl__proc_select_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_bool_proc_select_0.name, output_var_uid=switch_sig_2_1_by_sig_bool_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(0.5 - aux_2 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig (bool)__proc_select_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_bool_proc_select_0_2.name, output_var_uid=switch_sig_2_1_by_sig_bool_proc_select_0_2.uid, source_expr=sym.heaviside(sym.heaviside(0.5 - aux_1 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig (bool)__proc_select_0'),
        )),
    )
    return block


def _build_plant_reactive_voltage_control(signals: T4Signals) -> Block:
    """Construct plant reactive-voltage control as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    state: sym.Var = signals.get('plant_reactive_voltage_control_state')
    aux_1: sym.Var = signals.get('plant_reactive_voltage_control_aux_1')
    pi_yo: sym.Var = signals.get('plant_reactive_voltage_control_pi_yo')
    aux_3: sym.Var = signals.get('plant_reactive_voltage_control_aux_3')
    duref: sym.Var = signals.get('plant_reactive_voltage_control_duref')
    t: sym.Var = signals.get('plant_reactive_voltage_control_t')
    vblock: sym.Var = signals.get('plant_reactive_voltage_control_vblock')
    plant_reference_initialization_qref: sym.Var = signals.get('plant_reference_initialization_qref')
    plant_power_measurements_q_meas: sym.Var = signals.get('plant_power_measurements_q_meas')
    plant_reference_initialization_rc: sym.Var = signals.get('plant_reference_initialization_rc')
    plant_reference_initialization_rv: sym.Var = signals.get('plant_reference_initialization_rv')
    plant_power_measurements_v_mag: sym.Var = signals.get('plant_power_measurements_v_mag')
    c: sym.Var = signals.get('plant_reactive_voltage_control_c')
    yi_greater_than_c_proc_select_const_0: sym.Var = signals.get('plant_reactive_voltage_control_yi_greater_than_c_proc_select_const_0')
    pi_proc_lastvalue_0: sym.Var = signals.get('plant_reactive_voltage_control_pi_proc_lastvalue_0')
    switch_sig_2_1_by_sig_bool_proc_select_0: sym.Var = signals.get('plant_reactive_voltage_control_switch_sig_2_1_by_sig_bool_proc_select_0')
    switch_sig_2_1_by_sig_bool_proc_select_0_2: sym.Var = signals.get('plant_reactive_voltage_control_switch_sig_2_1_by_sig_bool_proc_select_0_2')
    vblock_proc_flipflop_0: sym.Var = signals.get('plant_reactive_voltage_control_vblock_proc_flipflop_0')
    wpc_ki_q: sym.Var = signals.get('plant_reactive_voltage_control_wpc_ki_q')
    wpc_kp_q: sym.Var = signals.get('plant_reactive_voltage_control_wpc_kp_q')
    wpc_du_min: sym.Var = signals.get('plant_reactive_voltage_control_wpc_du_min')
    wpc_du_max: sym.Var = signals.get('plant_reactive_voltage_control_wpc_du_max')
    glob_time: sym.Var = signals.get('glob_time')
    d_plant_reactive_voltage_control_state: sym.Var = signals.get('d_plant_reactive_voltage_control_state', derivative_of=state)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Plant reactive-voltage control',
        state_vars=list((state,)),
        algebraic_vars=list((aux_1, pi_yo, aux_3, duref, t, vblock)),
        diff_vars=list((d_plant_reactive_voltage_control_state,)),
        in_vars=list((plant_reference_initialization_qref, plant_power_measurements_q_meas, plant_reference_initialization_rc, plant_reference_initialization_rv, plant_power_measurements_v_mag)),
        out_vars=list((duref,)),
        state_eqs=list((
            wpc_ki_q * ((plant_reference_initialization_qref - plant_power_measurements_q_meas) * vblock + pi_proc_lastvalue_0),
        )),
        algebraic_eqs=list((
            aux_1 - yi_greater_than_c_proc_select_const_0,
            pi_yo - (wpc_kp_q * ((plant_reference_initialization_qref - plant_power_measurements_q_meas) * vblock) + state),
            aux_3 - (wpc_du_min + (pi_yo - wpc_du_min) * sym.heaviside(pi_yo - wpc_du_min) - (pi_yo - wpc_du_max) * sym.heaviside(pi_yo - wpc_du_max)),
            duref - (switch_sig_2_1_by_sig_bool_proc_select_0_2 * plant_reference_initialization_rv + (1.0 - switch_sig_2_1_by_sig_bool_proc_select_0_2) * (switch_sig_2_1_by_sig_bool_proc_select_0 * aux_3 + (1.0 - switch_sig_2_1_by_sig_bool_proc_select_0) * plant_reference_initialization_rv)),
            t - glob_time,
            vblock - sym.heaviside(0.5 - vblock_proc_flipflop_0 + 1e-06),
        )),
        init_eqs=dict((
            (vblock, sym.Const(1.0)),
            (state, duref),
            (plant_reference_initialization_qref, plant_power_measurements_q_meas),
            (duref, sym.Const(0.0)),
        )),
        event_dict=dict((
            (c, sym.Const(0.0)),
        )),
        mode_dict=dict((
            (yi_greater_than_c_proc_select_const_0, sym.Const(0.0)),
            (pi_proc_lastvalue_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_bool_proc_select_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_bool_proc_select_0_2, sym.Const(0.0)),
            (vblock_proc_flipflop_0, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=yi_greater_than_c_proc_select_const_0.name, output_var_uid=yi_greater_than_c_proc_select_const_0.uid, source_expr=sym.heaviside(sym.heaviside(t - c - 1e-06) - 0.5 - 1e-06), name='yi greater than C__proc_select_const_0'),
            SampledValueLogic(output_var_name=pi_proc_lastvalue_0.name, output_var_uid=pi_proc_lastvalue_0.uid, source_expr=aux_3 - pi_yo, name='PI__proc_lastvalue_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_bool_proc_select_0.name, output_var_uid=switch_sig_2_1_by_sig_bool_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(0.5 - plant_reference_initialization_rc - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig (bool)__proc_select_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_bool_proc_select_0_2.name, output_var_uid=switch_sig_2_1_by_sig_bool_proc_select_0_2.uid, source_expr=sym.heaviside(sym.heaviside(0.5 - aux_1 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig (bool)__proc_select_0'),
            FlipFlopLogic(output_var_name=vblock_proc_flipflop_0.name, output_var_uid=vblock_proc_flipflop_0.uid, set_expr=sym.heaviside(sym.abs(plant_power_measurements_v_mag - 1.0) - 0.085 - 1e-06), reset_expr=sym.heaviside(0.085 - sym.abs(plant_power_measurements_v_mag - 1.0) - 1e-06), name='VBlock__proc_flipflop_0'),
        )),
    )
    return block


def _build_plant_power_measurements(signals: T4Signals) -> Block:
    """Construct plant power measurements as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    sw: sym.Var = signals.get('plant_power_measurements_sw')
    t: sym.Var = signals.get('plant_power_measurements_t')
    sw_2: sym.Var = signals.get('plant_power_measurements_sw_2')
    t_2: sym.Var = signals.get('plant_power_measurements_t_2')
    sw_3: sym.Var = signals.get('plant_power_measurements_sw_3')
    t_3: sym.Var = signals.get('plant_power_measurements_t_3')
    sw_4: sym.Var = signals.get('plant_power_measurements_sw_4')
    t_4: sym.Var = signals.get('plant_power_measurements_t_4')
    p_meas: sym.Var = signals.get('plant_power_measurements_p_meas')
    q_meas: sym.Var = signals.get('plant_power_measurements_q_meas')
    v_mag: sym.Var = signals.get('plant_power_measurements_v_mag')
    aux_12: sym.Var = signals.get('plant_power_measurements_aux_12')
    aux_13: sym.Var = signals.get('plant_power_measurements_aux_13')
    yi99: sym.Var = signals.get('plant_power_measurements_yi99')
    yi34: sym.Var = signals.get('plant_power_measurements_yi34')
    input: sym.Var = signals.get('plant_power_measurements_input')
    input2: sym.Var = signals.get('plant_power_measurements_input2')
    plant_voltage_measurement_ur: sym.Var = signals.get('plant_voltage_measurement_ur', enums.VarPowerFlowReferenceType.URt)
    plant_voltage_measurement_ui: sym.Var = signals.get('plant_voltage_measurement_ui', enums.VarPowerFlowReferenceType.UIt)
    plant_current_measurement_ir: sym.Var = signals.get('plant_current_measurement_ir')
    plant_current_measurement_ii: sym.Var = signals.get('plant_current_measurement_ii')
    plant_phase_measurement_sinphi_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_sinphi_phase_meter_1532')
    plant_phase_measurement_cosphi_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_cosphi_phase_meter_1532')
    plant_phase_measurement_fmeas_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_fmeas_phase_meter_1532')
    c: sym.Var = signals.get('plant_power_measurements_c')
    c_2: sym.Var = signals.get('plant_power_measurements_c_2')
    c_3: sym.Var = signals.get('plant_power_measurements_c_3')
    c_4: sym.Var = signals.get('plant_power_measurements_c_4')
    c_5: sym.Var = signals.get('plant_power_measurements_c_5')
    c_6: sym.Var = signals.get('plant_power_measurements_c_6')
    c_7: sym.Var = signals.get('plant_power_measurements_c_7')
    c_8: sym.Var = signals.get('plant_power_measurements_c_8')
    c_9: sym.Var = signals.get('plant_power_measurements_c_9')
    c_10: sym.Var = signals.get('plant_power_measurements_c_10')
    yi_less_than_or_equal_c_proc_select_const_0: sym.Var = signals.get('plant_power_measurements_yi_less_than_or_equal_c_proc_select_const_0')
    movingaverage_stateless_proc_movingavg_0: sym.Var = signals.get('plant_power_measurements_movingaverage_stateless_proc_movingavg_0')
    switch_sig_2_1_by_sig_proc_select_0: sym.Var = signals.get('plant_power_measurements_switch_sig_2_1_by_sig_proc_select_0')
    yi_less_than_or_equal_c_proc_select_const_0_2: sym.Var = signals.get('plant_power_measurements_yi_less_than_or_equal_c_proc_select_const_0_2')
    movingaverage_stateless_proc_movingavg_0_2: sym.Var = signals.get('plant_power_measurements_movingaverage_stateless_proc_movingavg_0_2')
    switch_sig_2_1_by_sig_proc_select_0_2: sym.Var = signals.get('plant_power_measurements_switch_sig_2_1_by_sig_proc_select_0_2')
    yi_less_than_or_equal_c_proc_select_const_0_3: sym.Var = signals.get('plant_power_measurements_yi_less_than_or_equal_c_proc_select_const_0_3')
    movingaverage_stateless_proc_movingavg_0_3: sym.Var = signals.get('plant_power_measurements_movingaverage_stateless_proc_movingavg_0_3')
    switch_sig_2_1_by_sig_proc_select_0_3: sym.Var = signals.get('plant_power_measurements_switch_sig_2_1_by_sig_proc_select_0_3')
    yi_less_than_or_equal_c_proc_select_const_0_4: sym.Var = signals.get('plant_power_measurements_yi_less_than_or_equal_c_proc_select_const_0_4')
    movingaverage_stateless_proc_movingavg_0_4: sym.Var = signals.get('plant_power_measurements_movingaverage_stateless_proc_movingavg_0_4')
    switch_sig_2_1_by_sig_proc_select_0_4: sym.Var = signals.get('plant_power_measurements_switch_sig_2_1_by_sig_proc_select_0_4')
    glob_time: sym.Var = signals.get('glob_time')
    wpc_avg_init: sym.Var = signals.get('plant_power_measurements_wpc_avg_init')
    wpc_tdel: sym.Var = signals.get('plant_power_measurements_wpc_tdel')
    wpc_tlength: sym.Var = signals.get('plant_power_measurements_wpc_tlength')
    block: Block = Block(
        name='Plant power measurements',
        algebraic_vars=list((sw, t, sw_2, t_2, sw_3, t_3, sw_4, t_4, p_meas, q_meas, v_mag, aux_12, aux_13, yi99, yi34, input, input2)),
        in_vars=list((plant_voltage_measurement_ur, plant_voltage_measurement_ui, plant_current_measurement_ir, plant_current_measurement_ii, plant_phase_measurement_sinphi_phase_meter_1532, plant_phase_measurement_cosphi_phase_meter_1532, plant_phase_measurement_fmeas_phase_meter_1532)),
        out_vars=list((p_meas, q_meas, v_mag)),
        algebraic_eqs=list((
            sw - (yi_less_than_or_equal_c_proc_select_const_0 + c_2),
            t - glob_time,
            sw_2 - (yi_less_than_or_equal_c_proc_select_const_0_2 + c_4),
            t_2 - glob_time,
            sw_3 - (yi_less_than_or_equal_c_proc_select_const_0_3 + c_6),
            t_3 - glob_time,
            sw_4 - (yi_less_than_or_equal_c_proc_select_const_0_4 + c_8),
            t_4 - glob_time,
            p_meas - sym.cos(yi34) * (v_mag * aux_12),
            q_meas - sym.sin(yi34) * (v_mag * aux_12),
            v_mag - sym.sqrt(sym.abs(((switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4) * sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4 - c_9) + c_9 * (1 - sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4 - c_9))) * ((switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4) * sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4 - c_9) + c_9 * (1 - sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4 - c_9))) + (switch_sig_2_1_by_sig_proc_select_0 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0) * movingaverage_stateless_proc_movingavg_0) * (switch_sig_2_1_by_sig_proc_select_0 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0) * movingaverage_stateless_proc_movingavg_0))),
            aux_12 - sym.sqrt(sym.abs(((switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2) * sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2 - c_10) + c_10 * (1 - sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2 - c_10))) * ((switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2) * sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2 - c_10) + c_10 * (1 - sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2 - c_10))) + (switch_sig_2_1_by_sig_proc_select_0_3 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_3) * movingaverage_stateless_proc_movingavg_0_3) * (switch_sig_2_1_by_sig_proc_select_0_3 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_3) * movingaverage_stateless_proc_movingavg_0_3))),
            aux_13 - (plant_phase_measurement_cosphi_phase_meter_1532 * plant_current_measurement_ir + plant_phase_measurement_sinphi_phase_meter_1532 * plant_current_measurement_ii),
            yi99 - (plant_phase_measurement_cosphi_phase_meter_1532 * plant_current_measurement_ii + plant_phase_measurement_sinphi_phase_meter_1532 * -plant_current_measurement_ir),
            yi34 - (sym.atan((switch_sig_2_1_by_sig_proc_select_0 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0) * movingaverage_stateless_proc_movingavg_0) / ((switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4) * sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4 - c_9) + c_9 * (1 - sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_4 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_4) * movingaverage_stateless_proc_movingavg_0_4 - c_9)))) - sym.atan((switch_sig_2_1_by_sig_proc_select_0_3 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_3) * movingaverage_stateless_proc_movingavg_0_3) / ((switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2) * sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2 - c_10) + c_10 * (1 - sym.heaviside(switch_sig_2_1_by_sig_proc_select_0_2 * wpc_avg_init + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * movingaverage_stateless_proc_movingavg_0_2 - c_10))))),
            input - (plant_phase_measurement_cosphi_phase_meter_1532 * plant_voltage_measurement_ur + plant_phase_measurement_sinphi_phase_meter_1532 * plant_voltage_measurement_ui),
            input2 - (plant_phase_measurement_cosphi_phase_meter_1532 * plant_voltage_measurement_ui + plant_phase_measurement_sinphi_phase_meter_1532 * -plant_voltage_measurement_ur),
        )),
        inequalities=list((
            sym.Comparison(wpc_tdel, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tlength, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tdel, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tlength, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tdel, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tlength, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tdel, sym.CmpOp.GT, 0.0),
            sym.Comparison(wpc_tlength, sym.CmpOp.GT, 0.0),
        )),
        init_eqs=dict((
            (p_meas, sym.Const(1.0)),
            (q_meas, sym.Const(0.0)),
            (v_mag, sym.Const(1.0)),
            (aux_13, plant_phase_measurement_cosphi_phase_meter_1532 * plant_current_measurement_ir + plant_phase_measurement_sinphi_phase_meter_1532 * plant_current_measurement_ii),
        )),
        post_init_seed_eqs=dict((
            (p_meas, sym.cos(yi34) * (v_mag * aux_12)),
            (q_meas, sym.sin(yi34) * (v_mag * aux_12)),
        )),
        event_dict=dict((
            (c, sym.Const(0.02)),
            (c_2, sym.Const(-0.5)),
            (c_3, sym.Const(0.02)),
            (c_4, sym.Const(-0.5)),
            (c_5, sym.Const(0.02)),
            (c_6, sym.Const(-0.5)),
            (c_7, sym.Const(0.02)),
            (c_8, sym.Const(-0.5)),
            (c_9, sym.Const(5e-05)),
            (c_10, sym.Const(5e-05)),
        )),
        mode_dict=dict((
            (yi_less_than_or_equal_c_proc_select_const_0, sym.Const(0.0)),
            (movingaverage_stateless_proc_movingavg_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_proc_select_0, sym.Const(0.0)),
            (yi_less_than_or_equal_c_proc_select_const_0_2, sym.Const(0.0)),
            (movingaverage_stateless_proc_movingavg_0_2, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_proc_select_0_2, sym.Const(0.0)),
            (yi_less_than_or_equal_c_proc_select_const_0_3, sym.Const(0.0)),
            (movingaverage_stateless_proc_movingavg_0_3, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_proc_select_0_3, sym.Const(0.0)),
            (yi_less_than_or_equal_c_proc_select_const_0_4, sym.Const(0.0)),
            (movingaverage_stateless_proc_movingavg_0_4, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_proc_select_0_4, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=yi_less_than_or_equal_c_proc_select_const_0.name, output_var_uid=yi_less_than_or_equal_c_proc_select_const_0.uid, source_expr=sym.heaviside(sym.heaviside(c - t + 1e-06) - 0.5 - 1e-06), name='yi less than or equal C__proc_select_const_0'),
            MovingAverageLogic(output_var_name=movingaverage_stateless_proc_movingavg_0.name, output_var_uid=movingaverage_stateless_proc_movingavg_0.uid, source_expr=input2, delay_expr=wpc_tdel, window_expr=wpc_tlength, name='MovingAverage (stateless)__proc_movingavg_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_proc_select_0.name, output_var_uid=switch_sig_2_1_by_sig_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(sw - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig__proc_select_0'),
            SampledValueLogic(output_var_name=yi_less_than_or_equal_c_proc_select_const_0_2.name, output_var_uid=yi_less_than_or_equal_c_proc_select_const_0_2.uid, source_expr=sym.heaviside(sym.heaviside(c_3 - t_2 + 1e-06) - 0.5 - 1e-06), name='yi less than or equal C__proc_select_const_0'),
            MovingAverageLogic(output_var_name=movingaverage_stateless_proc_movingavg_0_2.name, output_var_uid=movingaverage_stateless_proc_movingavg_0_2.uid, source_expr=aux_13, delay_expr=wpc_tdel, window_expr=wpc_tlength, name='MovingAverage (stateless)__proc_movingavg_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_proc_select_0_2.name, output_var_uid=switch_sig_2_1_by_sig_proc_select_0_2.uid, source_expr=sym.heaviside(sym.heaviside(sw_2 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig__proc_select_0'),
            SampledValueLogic(output_var_name=yi_less_than_or_equal_c_proc_select_const_0_3.name, output_var_uid=yi_less_than_or_equal_c_proc_select_const_0_3.uid, source_expr=sym.heaviside(sym.heaviside(c_5 - t_3 + 1e-06) - 0.5 - 1e-06), name='yi less than or equal C__proc_select_const_0'),
            MovingAverageLogic(output_var_name=movingaverage_stateless_proc_movingavg_0_3.name, output_var_uid=movingaverage_stateless_proc_movingavg_0_3.uid, source_expr=yi99, delay_expr=wpc_tdel, window_expr=wpc_tlength, name='MovingAverage (stateless)__proc_movingavg_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_proc_select_0_3.name, output_var_uid=switch_sig_2_1_by_sig_proc_select_0_3.uid, source_expr=sym.heaviside(sym.heaviside(sw_3 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig__proc_select_0'),
            SampledValueLogic(output_var_name=yi_less_than_or_equal_c_proc_select_const_0_4.name, output_var_uid=yi_less_than_or_equal_c_proc_select_const_0_4.uid, source_expr=sym.heaviside(sym.heaviside(c_7 - t_4 + 1e-06) - 0.5 - 1e-06), name='yi less than or equal C__proc_select_const_0'),
            MovingAverageLogic(output_var_name=movingaverage_stateless_proc_movingavg_0_4.name, output_var_uid=movingaverage_stateless_proc_movingavg_0_4.uid, source_expr=input, delay_expr=wpc_tdel, window_expr=wpc_tlength, name='MovingAverage (stateless)__proc_movingavg_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_proc_select_0_4.name, output_var_uid=switch_sig_2_1_by_sig_proc_select_0_4.uid, source_expr=sym.heaviside(sym.heaviside(sw_4 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig__proc_select_0'),
        )),
    )
    return block


def _build_outer_voltage_and_frt_control(signals: T4Signals) -> Block:
    """Construct outer voltage and frt control as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    v_dc_filtered: sym.Var = signals.get('v_dc_filtered')
    ac_voltage_magnitude_vlv_out: sym.Var = signals.get('ac_voltage_magnitude_vlv_out')
    plant_reactive_voltage_control_duref: sym.Var = signals.get('plant_reactive_voltage_control_duref')
    current_reference_limiter_outer_control_loop_pramp_plus: sym.Var = signals.get('current_reference_limiter_outer_control_loop_pramp_plus')
    current_reference_limiter_outer_control_loop_pramp_minus: sym.Var = signals.get('current_reference_limiter_outer_control_loop_pramp_minus')
    i_d_ref: sym.Var = signals.get('i_d_ref')
    i_q_ref: sym.Var = signals.get('i_q_ref')
    dc_voltage_pi_controller_outer_control_loop_kp_vdc: sym.Var = signals.get('dc_voltage_pi_controller_outer_control_loop_kp_vdc')
    dc_voltage_pi_controller_outer_control_loop_ki_vdc: sym.Var = signals.get('dc_voltage_pi_controller_outer_control_loop_ki_vdc')
    dc_voltage_pi_controller_outer_control_loop_vdc_ref: sym.Var = signals.get('dc_voltage_pi_controller_outer_control_loop_vdc_ref')
    reactive_current_reference_outer_control_loop_voltreggain: sym.Var = signals.get('reactive_current_reference_outer_control_loop_voltreggain')
    reactive_current_reference_outer_control_loop_voltregfrtgain: sym.Var = signals.get('reactive_current_reference_outer_control_loop_voltregfrtgain')
    reactive_current_reference_outer_control_loop_iq_lim_pu: sym.Var = signals.get('reactive_current_reference_outer_control_loop_iq_lim_pu')
    reactive_current_reference_outer_control_loop_iq_lim_frt_pu: sym.Var = signals.get('reactive_current_reference_outer_control_loop_iq_lim_frt_pu')
    current_reference_limiter_outer_control_loop_iq_max_frt: sym.Var = signals.get('current_reference_limiter_outer_control_loop_iq_max_frt')
    current_reference_limiter_outer_control_loop_i_max_frt: sym.Var = signals.get('current_reference_limiter_outer_control_loop_i_max_frt')
    current_reference_limiter_outer_control_loop_id_max_frt: sym.Var = signals.get('current_reference_limiter_outer_control_loop_id_max_frt')
    frt_on: sym.Var = signals.get('outer_voltage_and_frt_control_frt_on')
    frt_off: sym.Var = signals.get('outer_voltage_and_frt_control_frt_off')
    frt_time: sym.Var = signals.get('outer_voltage_and_frt_control_frt_time')
    block: Block = Block(
        name='Outer voltage and FRT control',
        in_vars=list((v_dc_filtered, ac_voltage_magnitude_vlv_out, plant_reactive_voltage_control_duref, current_reference_limiter_outer_control_loop_pramp_plus, current_reference_limiter_outer_control_loop_pramp_minus)),
        out_vars=list((i_d_ref, i_q_ref)),
        event_dict=dict((
            (dc_voltage_pi_controller_outer_control_loop_kp_vdc, sym.Const(5.0)),
            (dc_voltage_pi_controller_outer_control_loop_ki_vdc, sym.Const(200.0)),
            (dc_voltage_pi_controller_outer_control_loop_vdc_ref, sym.Const(1.0)),
            (reactive_current_reference_outer_control_loop_voltreggain, sym.Const(2.0)),
            (reactive_current_reference_outer_control_loop_voltregfrtgain, sym.Const(2.0)),
            (reactive_current_reference_outer_control_loop_iq_lim_pu, sym.Const(1.0)),
            (reactive_current_reference_outer_control_loop_iq_lim_frt_pu, sym.Const(1.0)),
            (current_reference_limiter_outer_control_loop_iq_max_frt, sym.Const(1.0)),
            (current_reference_limiter_outer_control_loop_i_max_frt, sym.Const(1.1)),
            (current_reference_limiter_outer_control_loop_id_max_frt, sym.Const(1.0)),
            (frt_on, sym.Const(0.125)),
            (frt_off, sym.Const(0.075)),
            (frt_time, sym.Const(0.02)),
            (current_reference_limiter_outer_control_loop_pramp_minus, sym.Const(-999999999.0)),
            (current_reference_limiter_outer_control_loop_pramp_plus, sym.Const(999999999.0)),
        )),
        children=list((_build_fault_ride_through_detection(signals), _build_current_reference_limiter(signals), _build_dc_voltage_pi_controller(signals), _build_reactive_current_reference(signals))),
    )
    return _arrange_children(block)


def _build_fault_ride_through_detection(signals: T4Signals) -> Block:
    """Construct fault ride-through detection as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    frt_timer_state: sym.Var = signals.get('frt_timer_state')
    frt_v3: sym.Var = signals.get('fault_ride_through_detection_frt_v3')
    frt_reset_timer: sym.Var = signals.get('fault_ride_through_detection_frt_reset_timer')
    frt: sym.Var = signals.get('fault_ride_through_detection_frt')
    ac_voltage_magnitude_vlv_out: sym.Var = signals.get('ac_voltage_magnitude_vlv_out')
    frt_proc_select_0: sym.Var = signals.get('fault_ride_through_detection_frt_proc_select_0')
    frt_proc_flipflop_1: sym.Var = signals.get('fault_ride_through_detection_frt_proc_flipflop_1')
    glob_time: sym.Var = signals.get('glob_time')
    outer_voltage_and_frt_control_frt_time: sym.Var = signals.get('outer_voltage_and_frt_control_frt_time')
    outer_voltage_and_frt_control_frt_off: sym.Var = signals.get('outer_voltage_and_frt_control_frt_off')
    outer_voltage_and_frt_control_frt_on: sym.Var = signals.get('outer_voltage_and_frt_control_frt_on')
    d_frt_timer_state: sym.Var = signals.get('d_frt_timer_state', derivative_of=frt_timer_state)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Fault ride-through detection',
        state_vars=list((frt_timer_state,)),
        algebraic_vars=list((frt_v3, frt_reset_timer, frt)),
        diff_vars=list((d_frt_timer_state,)),
        in_vars=list((ac_voltage_magnitude_vlv_out,)),
        out_vars=list((frt,)),
        state_eqs=list((
            sym.Const(1.0),
        )),
        algebraic_eqs=list((
            frt_v3 - frt_proc_select_0 * sym.abs(ac_voltage_magnitude_vlv_out - 1.0),
            frt_reset_timer - (frt - 0.5),
            frt - frt_proc_flipflop_1,
        )),
        init_eqs=dict((
            (frt, sym.Const(0.0)),
            (frt_timer_state, sym.Const(0.0)),
        )),
        mode_dict=dict((
            (frt_proc_select_0, sym.Const(0.0)),
            (frt_proc_flipflop_1, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=frt_proc_select_0.name, output_var_uid=frt_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(glob_time - 0.5 - 1e-06) - 0.5 - 1e-06), name='FRT__proc_select_0'),
            FlipFlopLogic(output_var_name=frt_proc_flipflop_1.name, output_var_uid=frt_proc_flipflop_1.uid, set_expr=sym.heaviside(frt_v3 - outer_voltage_and_frt_control_frt_on - 1e-06), reset_expr=sym.heaviside(outer_voltage_and_frt_control_frt_off - frt_v3 - 1e-06) * sym.heaviside(frt_timer_state - outer_voltage_and_frt_control_frt_time - 1e-06), name='FRT__proc_flipflop_1'),
            ResetOnRisingEdgeLogic(target_var_name=frt_timer_state.name, target_var_uid=frt_timer_state.uid, reset_expr=sym.heaviside(frt_reset_timer - 1e-06), value_expr=sym.Const(0.0), accepted_boundary_only=True, forced_event_time=None, name='FRT__x1_event'),
        )),
    )
    return block


def _build_current_reference_limiter(signals: T4Signals) -> Block:
    """Construct current reference limiter as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    aux_1: sym.Var = signals.get('current_reference_limiter_aux_1')
    aux_2: sym.Var = signals.get('current_reference_limiter_aux_2')
    aux_3: sym.Var = signals.get('current_reference_limiter_aux_3')
    i_q_ref: sym.Var = signals.get('i_q_ref')
    i_d_ref: sym.Var = signals.get('i_d_ref')
    aux_6: sym.Var = signals.get('current_reference_limiter_aux_6')
    aux_7: sym.Var = signals.get('current_reference_limiter_aux_7')
    aux_8: sym.Var = signals.get('current_reference_limiter_aux_8')
    i_d_demand: sym.Var = signals.get('i_d_demand')
    i_q_demand: sym.Var = signals.get('i_q_demand')
    fault_ride_through_detection_frt: sym.Var = signals.get('fault_ride_through_detection_frt')
    outer_control_loop_pramp_plus: sym.Var = signals.get('current_reference_limiter_outer_control_loop_pramp_plus')
    outer_control_loop_pramp_minus: sym.Var = signals.get('current_reference_limiter_outer_control_loop_pramp_minus')
    c: sym.Var = signals.get('current_reference_limiter_c')
    dt: sym.Var = signals.get('current_reference_limiter_dt')
    glob_time: sym.Var = signals.get('glob_time')
    yi_greater_than_or_equal_c_proc_select_const_0: sym.Var = signals.get('current_reference_limiter_yi_greater_than_or_equal_c_proc_select_const_0')
    rate_limiter_p_p_proc_gradlim_const_0: sym.Var = signals.get('current_reference_limiter_rate_limiter_p_p_proc_gradlim_const_0')
    rate_limiter_p_p_proc_gradlim_const_1: sym.Var = signals.get('current_reference_limiter_rate_limiter_p_p_proc_gradlim_const_1')
    rate_limiter_p_p_proc_selfix_2: sym.Var = signals.get('current_reference_limiter_rate_limiter_p_p_proc_selfix_2')
    switch_sig_2_1_by_sig1_proc_select_0: sym.Var = signals.get('current_reference_limiter_switch_sig_2_1_by_sig1_proc_select_0')
    switch_sig_2_1_by_sig_proc_select_0: sym.Var = signals.get('current_reference_limiter_switch_sig_2_1_by_sig_proc_select_0')
    switch_sig_2_1_by_sig_proc_select_0_2: sym.Var = signals.get('current_reference_limiter_switch_sig_2_1_by_sig_proc_select_0_2')
    lastvalue_proc_lastvalue_0: sym.Var = signals.get('current_reference_limiter_lastvalue_proc_lastvalue_0')
    lastvalue_proc_lastvalue_0_2: sym.Var = signals.get('current_reference_limiter_lastvalue_proc_lastvalue_0_2')
    outer_control_loop_i_max_frt: sym.Var = signals.get('current_reference_limiter_outer_control_loop_i_max_frt')
    outer_control_loop_iq_max_frt: sym.Var = signals.get('current_reference_limiter_outer_control_loop_iq_max_frt')
    outer_control_loop_id_max_frt: sym.Var = signals.get('current_reference_limiter_outer_control_loop_id_max_frt')
    block: Block = Block(
        name='Current reference limiter',
        algebraic_vars=list((aux_1, aux_2, aux_3, i_q_ref, i_d_ref, aux_6, aux_7, aux_8)),
        in_vars=list((i_d_demand, i_q_demand, fault_ride_through_detection_frt, outer_control_loop_pramp_plus, outer_control_loop_pramp_minus)),
        out_vars=list((i_d_ref, i_q_ref)),
        algebraic_eqs=list((
            aux_1,
            aux_2 - yi_greater_than_or_equal_c_proc_select_const_0,
            aux_3 - (-lastvalue_proc_lastvalue_0 + (i_d_demand - -lastvalue_proc_lastvalue_0) * sym.heaviside(i_d_demand - -lastvalue_proc_lastvalue_0) - (i_d_demand - lastvalue_proc_lastvalue_0) * sym.heaviside(i_d_demand - lastvalue_proc_lastvalue_0)),
            i_q_ref - (-lastvalue_proc_lastvalue_0_2 + (i_q_demand - -lastvalue_proc_lastvalue_0_2) * sym.heaviside(i_q_demand - -lastvalue_proc_lastvalue_0_2) - (i_q_demand - lastvalue_proc_lastvalue_0_2) * sym.heaviside(i_q_demand - lastvalue_proc_lastvalue_0_2)),
            i_d_ref - (switch_sig_2_1_by_sig1_proc_select_0 * (rate_limiter_p_p_proc_selfix_2 * rate_limiter_p_p_proc_gradlim_const_0 + (1.0 - rate_limiter_p_p_proc_selfix_2) * rate_limiter_p_p_proc_gradlim_const_1) + (1.0 - switch_sig_2_1_by_sig1_proc_select_0) * aux_3),
            aux_6 - (switch_sig_2_1_by_sig_proc_select_0 * outer_control_loop_iq_max_frt + (1.0 - switch_sig_2_1_by_sig_proc_select_0) * sym.sqrt(sym.abs(outer_control_loop_i_max_frt * outer_control_loop_i_max_frt + -1.0 * (i_d_ref * i_d_ref)))),
            aux_7 - (switch_sig_2_1_by_sig_proc_select_0_2 * sym.sqrt(sym.abs(outer_control_loop_i_max_frt * outer_control_loop_i_max_frt + -1.0 * (i_q_ref * i_q_ref))) + (1.0 - switch_sig_2_1_by_sig_proc_select_0_2) * outer_control_loop_id_max_frt),
            aux_8 - (glob_time - dt),
        )),
        inequalities=list((
            sym.Comparison(outer_control_loop_pramp_plus, sym.CmpOp.GT, 0.0),
        )),
        init_eqs=dict((
            (i_d_ref, sym.Const(1.0)),
            (i_q_ref, sym.Const(0.0)),
            (i_d_demand, sym.Const(1.0)),
            (i_q_demand, sym.Const(0.0)),
            (aux_3, sym.Const(1.0)),
        )),
        event_dict=dict((
            (c, sym.Const(0.0)),
            (dt, glob_time),
        )),
        mode_dict=dict((
            (yi_greater_than_or_equal_c_proc_select_const_0, sym.Const(0.0)),
            (rate_limiter_p_p_proc_gradlim_const_0, sym.Const(0.0)),
            (rate_limiter_p_p_proc_gradlim_const_1, sym.Const(0.0)),
            (rate_limiter_p_p_proc_selfix_2, sym.Const(0.0)),
            (switch_sig_2_1_by_sig1_proc_select_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_proc_select_0, sym.Const(0.0)),
            (switch_sig_2_1_by_sig_proc_select_0_2, sym.Const(0.0)),
            (lastvalue_proc_lastvalue_0, sym.Const(0.0)),
            (lastvalue_proc_lastvalue_0_2, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=yi_greater_than_or_equal_c_proc_select_const_0.name, output_var_uid=yi_greater_than_or_equal_c_proc_select_const_0.uid, source_expr=sym.heaviside(sym.heaviside(aux_8 - c + 1e-06) - 0.5 - 1e-06), name='yi greater than or equal C__proc_select_const_0'),
            GradientLimiterLogic(output_var_name=rate_limiter_p_p_proc_gradlim_const_0.name, output_var_uid=rate_limiter_p_p_proc_gradlim_const_0.uid, source_expr=aux_3, lower_rate_expr=-outer_control_loop_pramp_minus, upper_rate_expr=outer_control_loop_pramp_plus, name='Rate limiter {p;p}__proc_gradlim_const_0'),
            GradientLimiterLogic(output_var_name=rate_limiter_p_p_proc_gradlim_const_1.name, output_var_uid=rate_limiter_p_p_proc_gradlim_const_1.uid, source_expr=aux_3, lower_rate_expr=outer_control_loop_pramp_minus, upper_rate_expr=outer_control_loop_pramp_plus, name='Rate limiter {p;p}__proc_gradlim_const_1'),
            FixedSampleLogic(output_var_name=rate_limiter_p_p_proc_selfix_2.name, output_var_uid=rate_limiter_p_p_proc_selfix_2.uid, condition_expr=sym.heaviside(outer_control_loop_pramp_minus - 1e-06), name='Rate limiter {p;p}__proc_selfix_2'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig1_proc_select_0.name, output_var_uid=switch_sig_2_1_by_sig1_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(aux_2 - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig1__proc_select_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_proc_select_0.name, output_var_uid=switch_sig_2_1_by_sig_proc_select_0.uid, source_expr=sym.heaviside(sym.heaviside(fault_ride_through_detection_frt - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig__proc_select_0'),
            SampledValueLogic(output_var_name=switch_sig_2_1_by_sig_proc_select_0_2.name, output_var_uid=switch_sig_2_1_by_sig_proc_select_0_2.uid, source_expr=sym.heaviside(sym.heaviside(fault_ride_through_detection_frt - 1e-06) - 0.5 - 1e-06), name='Switch sig 2->1 by sig__proc_select_0'),
            ResetOnRisingEdgeLogic(target_var_name=dt.name, target_var_uid=dt.uid, reset_expr=aux_1, value_expr=glob_time, accepted_boundary_only=False, forced_event_time=None, name='Timer  _reset__dt_reset'),
            SampledValueLogic(output_var_name=lastvalue_proc_lastvalue_0.name, output_var_uid=lastvalue_proc_lastvalue_0.uid, source_expr=aux_7, name='lastvalue__proc_lastvalue_0'),
            SampledValueLogic(output_var_name=lastvalue_proc_lastvalue_0_2.name, output_var_uid=lastvalue_proc_lastvalue_0_2.uid, source_expr=aux_6, name='lastvalue__proc_lastvalue_0'),
        )),
    )
    return block


def _build_dc_voltage_pi_controller(signals: T4Signals) -> Block:
    """Construct dc voltage pi controller as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    dc_voltage_integral: sym.Var = signals.get('dc_voltage_integral')
    pi_yo: sym.Var = signals.get('dc_voltage_pi_controller_pi_yo')
    i_d_demand: sym.Var = signals.get('i_d_demand')
    v_dc_filtered: sym.Var = signals.get('v_dc_filtered')
    y_max: sym.Var = signals.get('dc_voltage_pi_controller_y_max')
    y_min: sym.Var = signals.get('dc_voltage_pi_controller_y_min')
    pi_proc_lastvalue_0: sym.Var = signals.get('dc_voltage_pi_controller_pi_proc_lastvalue_0')
    outer_control_loop_vdc_ref: sym.Var = signals.get('dc_voltage_pi_controller_outer_control_loop_vdc_ref')
    outer_control_loop_ki_vdc: sym.Var = signals.get('dc_voltage_pi_controller_outer_control_loop_ki_vdc')
    outer_control_loop_kp_vdc: sym.Var = signals.get('dc_voltage_pi_controller_outer_control_loop_kp_vdc')
    d_dc_voltage_integral: sym.Var = signals.get('d_dc_voltage_integral', derivative_of=dc_voltage_integral)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='DC voltage PI controller',
        state_vars=list((dc_voltage_integral,)),
        algebraic_vars=list((pi_yo, i_d_demand)),
        diff_vars=list((d_dc_voltage_integral,)),
        in_vars=list((v_dc_filtered,)),
        out_vars=list((i_d_demand,)),
        state_eqs=list((
            outer_control_loop_ki_vdc * (-v_dc_filtered + outer_control_loop_vdc_ref + pi_proc_lastvalue_0),
        )),
        algebraic_eqs=list((
            pi_yo - (outer_control_loop_kp_vdc * (-v_dc_filtered + outer_control_loop_vdc_ref) + dc_voltage_integral),
            i_d_demand - (y_min + (pi_yo - y_min) * sym.heaviside(pi_yo - y_min) - (pi_yo - y_max) * sym.heaviside(pi_yo - y_max)),
        )),
        init_eqs=dict((
            (dc_voltage_integral, sym.Const(1.0)),
        )),
        event_dict=dict((
            (y_max, sym.Const(0.0)),
            (y_min, sym.Const(-1.0)),
        )),
        mode_dict=dict((
            (pi_proc_lastvalue_0, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=pi_proc_lastvalue_0.name, output_var_uid=pi_proc_lastvalue_0.uid, source_expr=i_d_demand - pi_yo, name='PI__proc_lastvalue_0'),
        )),
    )
    return block


def _build_reactive_current_reference(signals: T4Signals) -> Block:
    """Construct reactive current reference as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    i_q_demand: sym.Var = signals.get('i_q_demand')
    ac_voltage_magnitude_vlv_out: sym.Var = signals.get('ac_voltage_magnitude_vlv_out')
    plant_reactive_voltage_control_duref: sym.Var = signals.get('plant_reactive_voltage_control_duref')
    fault_ride_through_detection_frt: sym.Var = signals.get('fault_ride_through_detection_frt')
    iq_ref_coupled_proc_select_0: sym.Var = signals.get('reactive_current_reference_iq_ref_coupled_proc_select_0')
    outer_control_loop_iq_lim_frt_pu: sym.Var = signals.get('reactive_current_reference_outer_control_loop_iq_lim_frt_pu')
    outer_control_loop_iq_lim_pu: sym.Var = signals.get('reactive_current_reference_outer_control_loop_iq_lim_pu')
    outer_control_loop_voltregfrtgain: sym.Var = signals.get('reactive_current_reference_outer_control_loop_voltregfrtgain')
    outer_control_loop_voltreggain: sym.Var = signals.get('reactive_current_reference_outer_control_loop_voltreggain')
    block: Block = Block(
        name='Reactive current reference',
        algebraic_vars=list((i_q_demand,)),
        in_vars=list((ac_voltage_magnitude_vlv_out, plant_reactive_voltage_control_duref, fault_ride_through_detection_frt)),
        out_vars=list((i_q_demand,)),
        algebraic_eqs=list((
            i_q_demand - (iq_ref_coupled_proc_select_0 * (-outer_control_loop_iq_lim_frt_pu + (outer_control_loop_voltregfrtgain * (1.0 - ac_voltage_magnitude_vlv_out) - -outer_control_loop_iq_lim_frt_pu) * sym.heaviside(outer_control_loop_voltregfrtgain * (1.0 - ac_voltage_magnitude_vlv_out) - -outer_control_loop_iq_lim_frt_pu) - (outer_control_loop_voltregfrtgain * (1.0 - ac_voltage_magnitude_vlv_out) - outer_control_loop_iq_lim_frt_pu) * sym.heaviside(outer_control_loop_voltregfrtgain * (1.0 - ac_voltage_magnitude_vlv_out) - outer_control_loop_iq_lim_frt_pu)) + (1.0 - iq_ref_coupled_proc_select_0) * (-outer_control_loop_iq_lim_pu + (outer_control_loop_voltreggain * (1.0 + plant_reactive_voltage_control_duref - ac_voltage_magnitude_vlv_out) - -outer_control_loop_iq_lim_pu) * sym.heaviside(outer_control_loop_voltreggain * (1.0 + plant_reactive_voltage_control_duref - ac_voltage_magnitude_vlv_out) - -outer_control_loop_iq_lim_pu) - (outer_control_loop_voltreggain * (1.0 + plant_reactive_voltage_control_duref - ac_voltage_magnitude_vlv_out) - outer_control_loop_iq_lim_pu) * sym.heaviside(outer_control_loop_voltreggain * (1.0 + plant_reactive_voltage_control_duref - ac_voltage_magnitude_vlv_out) - outer_control_loop_iq_lim_pu))),
        )),
        init_eqs=dict((
            (i_q_demand, sym.Const(0.0)),
        )),
        mode_dict=dict((
            (iq_ref_coupled_proc_select_0, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=iq_ref_coupled_proc_select_0.name, output_var_uid=iq_ref_coupled_proc_select_0.uid, source_expr=sym.heaviside(fault_ride_through_detection_frt - 0.5 - 1e-06), name='Iq_ref_coupled__proc_select_0'),
        )),
    )
    return block


def _build_inner_current_control(signals: T4Signals) -> Block:
    """Construct inner current control as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    i_d_ref: sym.Var = signals.get('i_d_ref')
    i_q_ref: sym.Var = signals.get('i_q_ref')
    i_d: sym.Var = signals.get('i_d')
    i_q: sym.Var = signals.get('i_q')
    v_d: sym.Var = signals.get('v_d')
    v_q: sym.Var = signals.get('v_q')
    frequency_pu: sym.Var = signals.get('frequency_pu')
    sin_theta: sym.Var = signals.get('sin_theta')
    cos_theta: sym.Var = signals.get('cos_theta')
    u_alpha_command: sym.Var = signals.get('u_alpha_command')
    u_beta_command: sym.Var = signals.get('u_beta_command')
    dq_current_pi_controllers_inner_control_loop_kp: sym.Var = signals.get('dq_current_pi_controllers_inner_control_loop_kp')
    dq_current_pi_controllers_inner_control_loop_ki: sym.Var = signals.get('dq_current_pi_controllers_inner_control_loop_ki')
    current_feedforward_and_decoupling_inner_control_loop_rchoke_pu: sym.Var = signals.get('current_feedforward_and_decoupling_inner_control_loop_rchoke_pu')
    current_feedforward_and_decoupling_inner_control_loop_lchoke_pu: sym.Var = signals.get('current_feedforward_and_decoupling_inner_control_loop_lchoke_pu')
    current_feedforward_and_decoupling_inner_control_loop_t: sym.Var = signals.get('current_feedforward_and_decoupling_inner_control_loop_t')
    block: Block = Block(
        name='Inner current control',
        in_vars=list((i_d_ref, i_q_ref, i_d, i_q, v_d, v_q, frequency_pu, sin_theta, cos_theta)),
        out_vars=list((u_alpha_command, u_beta_command)),
        event_dict=dict((
            (dq_current_pi_controllers_inner_control_loop_kp, sym.Const(5.0)),
            (dq_current_pi_controllers_inner_control_loop_ki, sym.Const(10.0)),
            (current_feedforward_and_decoupling_inner_control_loop_rchoke_pu, sym.Const(0.0025)),
            (current_feedforward_and_decoupling_inner_control_loop_lchoke_pu, sym.Const(0.15)),
            (current_feedforward_and_decoupling_inner_control_loop_t, sym.Const(0.159155)),
        )),
        children=list((_build_negative_sequence_reference(signals), _build_dq_current_pi_controllers(signals), _build_current_feedforward_and_decoupling(signals), _build_dq_to_alpha_beta_voltage_commands(signals))),
    )
    return _arrange_children(block)


def _build_negative_sequence_reference(signals: T4Signals) -> Block:
    """Construct negative-sequence reference as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    dq_to_alpha_beta_voltage_commands_yo: sym.Var = signals.get('dq_to_alpha_beta_voltage_commands_yo')
    block: Block = Block(
        name='Negative-sequence reference',
        algebraic_vars=list((dq_to_alpha_beta_voltage_commands_yo,)),
        out_vars=list((dq_to_alpha_beta_voltage_commands_yo,)),
        algebraic_eqs=list((
            dq_to_alpha_beta_voltage_commands_yo,
        )),
    )
    return block


def _build_dq_current_pi_controllers(signals: T4Signals) -> Block:
    """Construct dq current pi controllers as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    current_d_integral: sym.Var = signals.get('current_d_integral')
    current_q_integral: sym.Var = signals.get('current_q_integral')
    pi_yo: sym.Var = signals.get('dq_current_pi_controllers_pi_yo')
    u_d_pi: sym.Var = signals.get('u_d_pi')
    pi_yo_2: sym.Var = signals.get('dq_current_pi_controllers_pi_yo_2')
    u_q_pi: sym.Var = signals.get('u_q_pi')
    i_d_ref: sym.Var = signals.get('i_d_ref')
    i_q_ref: sym.Var = signals.get('i_q_ref')
    i_d: sym.Var = signals.get('i_d')
    i_q: sym.Var = signals.get('i_q')
    y_max: sym.Var = signals.get('dq_current_pi_controllers_y_max')
    y_min: sym.Var = signals.get('dq_current_pi_controllers_y_min')
    y_max_2: sym.Var = signals.get('dq_current_pi_controllers_y_max_2')
    y_min_2: sym.Var = signals.get('dq_current_pi_controllers_y_min_2')
    pi_proc_lastvalue_0: sym.Var = signals.get('dq_current_pi_controllers_pi_proc_lastvalue_0')
    pi_proc_lastvalue_0_2: sym.Var = signals.get('dq_current_pi_controllers_pi_proc_lastvalue_0_2')
    inner_control_loop_ki: sym.Var = signals.get('dq_current_pi_controllers_inner_control_loop_ki')
    inner_control_loop_kp: sym.Var = signals.get('dq_current_pi_controllers_inner_control_loop_kp')
    d_current_d_integral: sym.Var = signals.get('d_current_d_integral', derivative_of=current_d_integral)
    d_current_q_integral: sym.Var = signals.get('d_current_q_integral', derivative_of=current_q_integral)
    error_d: sym.Expr = i_d_ref - i_d
    error_q: sym.Expr = i_q_ref - i_q
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='dq current PI controllers',
        state_vars=list((current_d_integral, current_q_integral)),
        algebraic_vars=list((pi_yo, u_d_pi, pi_yo_2, u_q_pi)),
        diff_vars=list((d_current_d_integral, d_current_q_integral)),
        in_vars=list((i_d_ref, i_q_ref, i_d, i_q)),
        out_vars=list((u_d_pi, u_q_pi)),
        state_eqs=list((
            inner_control_loop_ki * (error_d + pi_proc_lastvalue_0),
            inner_control_loop_ki * (error_q + pi_proc_lastvalue_0_2),
        )),
        algebraic_eqs=list((
            pi_yo - (inner_control_loop_kp * (error_d) + current_d_integral),
            u_d_pi - (y_min + (pi_yo - y_min) * sym.heaviside(pi_yo - y_min) - (pi_yo - y_max) * sym.heaviside(pi_yo - y_max)),
            pi_yo_2 - (inner_control_loop_kp * (error_q) + current_q_integral),
            u_q_pi - (y_min_2 + (pi_yo_2 - y_min_2) * sym.heaviside(pi_yo_2 - y_min_2) - (pi_yo_2 - y_max_2) * sym.heaviside(pi_yo_2 - y_max_2)),
        )),
        init_eqs=dict((
            (current_d_integral, u_d_pi),
            (current_q_integral, u_q_pi),
            (i_d_ref, i_d),
            (i_q_ref, i_q),
            (u_d_pi, sym.Const(0.0)),
            (u_q_pi, sym.Const(0.0)),
        )),
        event_dict=dict((
            (y_max, sym.Const(2.0)),
            (y_min, sym.Const(-2.0)),
            (y_max_2, sym.Const(2.0)),
            (y_min_2, sym.Const(-2.0)),
        )),
        mode_dict=dict((
            (pi_proc_lastvalue_0, sym.Const(0.0)),
            (pi_proc_lastvalue_0_2, sym.Const(0.0)),
        )),
        procedural_logic=list((
            SampledValueLogic(output_var_name=pi_proc_lastvalue_0.name, output_var_uid=pi_proc_lastvalue_0.uid, source_expr=u_d_pi - pi_yo, name='PI__proc_lastvalue_0'),
            SampledValueLogic(output_var_name=pi_proc_lastvalue_0_2.name, output_var_uid=pi_proc_lastvalue_0_2.uid, source_expr=u_q_pi - pi_yo_2, name='PI__proc_lastvalue_0'),
        )),
    )
    return block


def _build_current_feedforward_and_decoupling(signals: T4Signals) -> Block:
    """Construct current feedforward and decoupling as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    feedforward_d_filter: sym.Var = signals.get('feedforward_d_filter')
    feedforward_q_filter: sym.Var = signals.get('feedforward_q_filter')
    e_q: sym.Var = signals.get('e_q')
    e_d: sym.Var = signals.get('e_d')
    yi1: sym.Var = signals.get('current_feedforward_and_decoupling_yi1')
    yi: sym.Var = signals.get('current_feedforward_and_decoupling_yi')
    i_d: sym.Var = signals.get('i_d')
    i_q: sym.Var = signals.get('i_q')
    u_d_pi: sym.Var = signals.get('u_d_pi')
    u_q_pi: sym.Var = signals.get('u_q_pi')
    v_d: sym.Var = signals.get('v_d')
    v_q: sym.Var = signals.get('v_q')
    frequency_pu: sym.Var = signals.get('frequency_pu')
    innerctrl_ffdt_id_ref: sym.Var = signals.get('current_feedforward_and_decoupling_innerctrl_ffdt_id_ref')
    innerctrl_ffdt_iq_ref: sym.Var = signals.get('current_feedforward_and_decoupling_innerctrl_ffdt_iq_ref')
    multiply_1_k_proc_selfix_const_0: sym.Var = signals.get('current_feedforward_and_decoupling_multiply_1_k_proc_selfix_const_0')
    multiply_1_k_proc_selfix_1: sym.Var = signals.get('current_feedforward_and_decoupling_multiply_1_k_proc_selfix_1')
    multiply_1_k_proc_selfix_const_0_2: sym.Var = signals.get('current_feedforward_and_decoupling_multiply_1_k_proc_selfix_const_0_2')
    multiply_1_k_proc_selfix_1_2: sym.Var = signals.get('current_feedforward_and_decoupling_multiply_1_k_proc_selfix_1_2')
    inner_control_loop_t: sym.Var = signals.get('current_feedforward_and_decoupling_inner_control_loop_t')
    inner_control_loop_lchoke_pu: sym.Var = signals.get('current_feedforward_and_decoupling_inner_control_loop_lchoke_pu')
    inner_control_loop_rchoke_pu: sym.Var = signals.get('current_feedforward_and_decoupling_inner_control_loop_rchoke_pu')
    d_feedforward_d_filter: sym.Var = signals.get('d_feedforward_d_filter', derivative_of=feedforward_d_filter)
    d_feedforward_q_filter: sym.Var = signals.get('d_feedforward_q_filter', derivative_of=feedforward_q_filter)
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Current feedforward and decoupling',
        state_vars=list((feedforward_d_filter, feedforward_q_filter)),
        algebraic_vars=list((e_q, e_d, yi1, yi)),
        diff_vars=list((d_feedforward_d_filter, d_feedforward_q_filter)),
        in_vars=list((i_d, i_q, u_d_pi, u_q_pi, v_d, v_q, frequency_pu)),
        out_vars=list((e_d, e_q)),
        state_eqs=list((
            (yi - feedforward_d_filter) / ((sym.heaviside(inner_control_loop_t) + sym.heaviside(-inner_control_loop_t)) * inner_control_loop_t + (1.0 - (sym.heaviside(inner_control_loop_t) + sym.heaviside(-inner_control_loop_t))) * 1e-06),
            (yi1 - feedforward_q_filter) / ((sym.heaviside(inner_control_loop_t) + sym.heaviside(-inner_control_loop_t)) * inner_control_loop_t + (1.0 - (sym.heaviside(inner_control_loop_t) + sym.heaviside(-inner_control_loop_t))) * 1e-06),
        )),
        algebraic_eqs=list((
            e_q - feedforward_d_filter,
            e_d - feedforward_q_filter,
            yi1 - (-1.0 * (i_d * inner_control_loop_rchoke_pu) + v_d + (1.0 - multiply_1_k_proc_selfix_1_2) * (u_q_pi * inner_control_loop_lchoke_pu * frequency_pu / ((sym.heaviside(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * inner_control_loop_rchoke_pu) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * inner_control_loop_rchoke_pu))) * (multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * inner_control_loop_rchoke_pu) + (1.0 - (sym.heaviside(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * inner_control_loop_rchoke_pu) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * inner_control_loop_rchoke_pu)))) * 1e-06))),
            yi - (-1.0 * (i_q * inner_control_loop_rchoke_pu) + v_q + -1.0 * ((1.0 - multiply_1_k_proc_selfix_1) * (u_d_pi * inner_control_loop_lchoke_pu * frequency_pu / ((sym.heaviside(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * inner_control_loop_rchoke_pu) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * inner_control_loop_rchoke_pu))) * (multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * inner_control_loop_rchoke_pu) + (1.0 - (sym.heaviside(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * inner_control_loop_rchoke_pu) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * inner_control_loop_rchoke_pu)))) * 1e-06)))),
        )),
        inequalities=list((
            sym.Comparison(inner_control_loop_t, sym.CmpOp.GT, 0.0),
            sym.Comparison(inner_control_loop_t, sym.CmpOp.GT, 0.0),
        )),
        init_eqs=dict((
            (innerctrl_ffdt_id_ref, i_d),
            (innerctrl_ffdt_iq_ref, i_q),
            (feedforward_q_filter, sym.Const(1.0)),
            (feedforward_d_filter, sym.Const(0.0)),
        )),
        mode_dict=dict((
            (multiply_1_k_proc_selfix_const_0, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_1, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_const_0_2, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_1_2, sym.Const(0.0)),
        )),
        procedural_logic=list((
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_const_0.name, output_var_uid=multiply_1_k_proc_selfix_const_0.uid, condition_expr=sym.heaviside(inner_control_loop_rchoke_pu + 1e-06) * sym.heaviside(0.0 - inner_control_loop_rchoke_pu + 1e-06), name='Multiply 1/K__proc_selfix_const_0'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_1.name, output_var_uid=multiply_1_k_proc_selfix_1.uid, condition_expr=sym.heaviside(inner_control_loop_rchoke_pu + 1e-06) * sym.heaviside(0.0 - inner_control_loop_rchoke_pu + 1e-06), name='Multiply 1/K__proc_selfix_1'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_const_0_2.name, output_var_uid=multiply_1_k_proc_selfix_const_0_2.uid, condition_expr=sym.heaviside(inner_control_loop_rchoke_pu + 1e-06) * sym.heaviside(0.0 - inner_control_loop_rchoke_pu + 1e-06), name='Multiply 1/K__proc_selfix_const_0'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_1_2.name, output_var_uid=multiply_1_k_proc_selfix_1_2.uid, condition_expr=sym.heaviside(inner_control_loop_rchoke_pu + 1e-06) * sym.heaviside(0.0 - inner_control_loop_rchoke_pu + 1e-06), name='Multiply 1/K__proc_selfix_1'),
        )),
    )
    return block


def _build_dq_to_alpha_beta_voltage_commands(signals: T4Signals) -> Block:
    """Construct dq to alpha-beta voltage commands as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    u_beta_command: sym.Var = signals.get('u_beta_command')
    u_alpha_command: sym.Var = signals.get('u_alpha_command')
    sin_theta: sym.Var = signals.get('sin_theta')
    cos_theta: sym.Var = signals.get('cos_theta')
    frequency_pu: sym.Var = signals.get('frequency_pu')
    v_d: sym.Var = signals.get('v_d')
    v_q: sym.Var = signals.get('v_q')
    e_d: sym.Var = signals.get('e_d')
    e_q: sym.Var = signals.get('e_q')
    yo: sym.Var = signals.get('dq_to_alpha_beta_voltage_commands_yo')
    i_d: sym.Var = signals.get('i_d')
    i_q: sym.Var = signals.get('i_q')
    block: Block = Block(
        name='dq to alpha-beta voltage commands',
        algebraic_vars=list((u_beta_command, u_alpha_command)),
        in_vars=list((sin_theta, cos_theta, frequency_pu, v_d, v_q, e_d, e_q, yo, yo, i_d, i_q)),
        out_vars=list((u_alpha_command, u_beta_command)),
        algebraic_eqs=list((
            u_beta_command - (-(cos_theta * yo + sin_theta * -yo) + (cos_theta * e_q + sin_theta * e_d)),
            u_alpha_command - (-(cos_theta * yo + sin_theta * yo) + (cos_theta * e_d + sin_theta * -e_q)),
        )),
    )
    return block


def _build_dc_current_command(signals: T4Signals) -> Block:
    """Construct dc current command as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    idc: sym.Var = signals.get('dc_current_command_idc')
    v_dc_raw: sym.Var = signals.get('v_dc_raw')
    power: sym.Var = signals.get('dc_current_command_power')
    block: Block = Block(
        name='DC current command',
        algebraic_vars=list((idc,)),
        in_vars=list((v_dc_raw,)),
        out_vars=list((idc,)),
        algebraic_eqs=list((
            idc - (power / ((sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw)) * v_dc_raw + (1.0 - (sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw))) * 1e-06) * sym.heaviside(power / ((sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw)) * v_dc_raw + (1.0 - (sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw))) * 1e-06)) - (power / ((sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw)) * v_dc_raw + (1.0 - (sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw))) * 1e-06) - 10.0) * sym.heaviside(power / ((sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw)) * v_dc_raw + (1.0 - (sym.heaviside(v_dc_raw) + sym.heaviside(-v_dc_raw))) * 1e-06) - 10.0)),
        )),
        init_eqs=dict((
            (idc, sym.Const(1.0)),
            (v_dc_raw, sym.Const(1.0)),
        )),
        event_dict=dict((
            (power, sym.Const(1.0)),
        )),
    )
    return block


def _build_chopper_hysteresis(signals: T4Signals) -> Block:
    """Construct chopper hysteresis as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    chopper_chopper_set: sym.Var = signals.get('chopper_hysteresis_chopper_chopper_set')
    chopper_chopper_reset: sym.Var = signals.get('chopper_hysteresis_chopper_chopper_reset')
    gatep: sym.Var = signals.get('chopper_hysteresis_gatep')
    gaten: sym.Var = signals.get('chopper_hysteresis_gaten')
    v_dc_filtered: sym.Var = signals.get('v_dc_filtered')
    chopper_high_lim: sym.Var = signals.get('chopper_hysteresis_chopper_high_lim')
    chopper_low_lim: sym.Var = signals.get('chopper_hysteresis_chopper_low_lim')
    chopper_proc_flipflop_0: sym.Var = signals.get('chopper_hysteresis_chopper_proc_flipflop_0')
    block: Block = Block(
        name='Chopper hysteresis',
        algebraic_vars=list((chopper_chopper_set, chopper_chopper_reset, gatep, gaten)),
        in_vars=list((v_dc_filtered,)),
        out_vars=list((gatep, gaten)),
        algebraic_eqs=list((
            chopper_chopper_set - sym.heaviside(v_dc_filtered - chopper_high_lim - 1e-06),
            chopper_chopper_reset - sym.heaviside(chopper_low_lim - v_dc_filtered - 1e-06),
            gatep - (chopper_proc_flipflop_0 - 0.5),
            gaten - (chopper_proc_flipflop_0 - 0.5),
        )),
        init_eqs=dict((
            (gatep, sym.Const(-0.5)),
            (gaten, sym.Const(-0.5)),
            (v_dc_filtered, sym.Const(1.0)),
        )),
        event_dict=dict((
            (chopper_high_lim, sym.Const(1.1)),
            (chopper_low_lim, sym.Const(1.025)),
        )),
        mode_dict=dict((
            (chopper_proc_flipflop_0, sym.Const(0.0)),
        )),
        procedural_logic=list((
            FlipFlopLogic(output_var_name=chopper_proc_flipflop_0.name, output_var_uid=chopper_proc_flipflop_0.uid, set_expr=chopper_chopper_set, reset_expr=chopper_chopper_reset, name='Chopper__proc_flipflop_0'),
        )),
    )
    return block


def _build_converter_voltage_normalization(signals: T4Signals) -> Block:
    """Construct converter voltage normalization as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    modulation_real: sym.Var = signals.get('modulation_real')
    modulation_imag: sym.Var = signals.get('modulation_imag')
    u_alpha_command: sym.Var = signals.get('u_alpha_command')
    u_beta_command: sym.Var = signals.get('u_beta_command')
    v_dc_filtered: sym.Var = signals.get('v_dc_filtered')
    k: sym.Var = signals.get('converter_voltage_normalization_k')
    k_2: sym.Var = signals.get('converter_voltage_normalization_k_2')
    k_3: sym.Var = signals.get('converter_voltage_normalization_k_3')
    k_4: sym.Var = signals.get('converter_voltage_normalization_k_4')
    multiply_1_k_proc_selfix_const_0: sym.Var = signals.get('converter_voltage_normalization_multiply_1_k_proc_selfix_const_0')
    multiply_1_k_proc_selfix_1: sym.Var = signals.get('converter_voltage_normalization_multiply_1_k_proc_selfix_1')
    multiply_1_k_proc_selfix_const_0_2: sym.Var = signals.get('converter_voltage_normalization_multiply_1_k_proc_selfix_const_0_2')
    multiply_1_k_proc_selfix_1_2: sym.Var = signals.get('converter_voltage_normalization_multiply_1_k_proc_selfix_1_2')
    block: Block = Block(
        name='Converter voltage normalization',
        algebraic_vars=list((modulation_real, modulation_imag)),
        in_vars=list((u_alpha_command, u_beta_command, v_dc_filtered)),
        out_vars=list((modulation_real, modulation_imag)),
        algebraic_eqs=list((
            modulation_real - (1.0 - multiply_1_k_proc_selfix_1) * (k_4 * u_alpha_command / ((sym.heaviside(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k))) * (multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k) + (1.0 - (sym.heaviside(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0 + (1.0 - multiply_1_k_proc_selfix_const_0) * k)))) * 1e-06)) / v_dc_filtered,
            modulation_imag - (1.0 - multiply_1_k_proc_selfix_1_2) * (k_3 * u_beta_command / ((sym.heaviside(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * k_2) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * k_2))) * (multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * k_2) + (1.0 - (sym.heaviside(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * k_2) + sym.heaviside(-(multiply_1_k_proc_selfix_const_0_2 + (1.0 - multiply_1_k_proc_selfix_const_0_2) * k_2)))) * 1e-06)) / v_dc_filtered,
        )),
        init_eqs=dict((
            (u_alpha_command, modulation_real * v_dc_filtered / ((sym.heaviside(2.0) + sym.heaviside(-2.0)) * 2.0 + (1.0 - (sym.heaviside(2.0) + sym.heaviside(-2.0))) * 1e-06)),
            (u_beta_command, modulation_imag * v_dc_filtered / ((sym.heaviside(2.0) + sym.heaviside(-2.0)) * 2.0 + (1.0 - (sym.heaviside(2.0) + sym.heaviside(-2.0))) * 1e-06)),
        )),
        event_dict=dict((
            (k, sym.Const(3.0)),
            (k_2, sym.Const(3.0)),
            (k_3, sym.Const(2.0)),
            (k_4, sym.Const(2.0)),
        )),
        mode_dict=dict((
            (multiply_1_k_proc_selfix_const_0, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_1, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_const_0_2, sym.Const(0.0)),
            (multiply_1_k_proc_selfix_1_2, sym.Const(0.0)),
        )),
        procedural_logic=list((
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_const_0.name, output_var_uid=multiply_1_k_proc_selfix_const_0.uid, condition_expr=sym.heaviside(k + 1e-06) * sym.heaviside(0.0 - k + 1e-06), name='Multiply 1/K__proc_selfix_const_0'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_1.name, output_var_uid=multiply_1_k_proc_selfix_1.uid, condition_expr=sym.heaviside(k + 1e-06) * sym.heaviside(0.0 - k + 1e-06), name='Multiply 1/K__proc_selfix_1'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_const_0_2.name, output_var_uid=multiply_1_k_proc_selfix_const_0_2.uid, condition_expr=sym.heaviside(k_2 + 1e-06) * sym.heaviside(0.0 - k_2 + 1e-06), name='Multiply 1/K__proc_selfix_const_0'),
            FixedSampleLogic(output_var_name=multiply_1_k_proc_selfix_1_2.name, output_var_uid=multiply_1_k_proc_selfix_1_2.uid, condition_expr=sym.heaviside(k_2 + 1e-06) * sym.heaviside(0.0 - k_2 + 1e-06), name='Multiply 1/K__proc_selfix_1'),
        )),
    )
    return block


def _build_positive_dc_pole_measurement(signals: T4Signals) -> Block:
    """Construct positive dc pole measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    udc_p: sym.Var = signals.get('positive_dc_pole_measurement_udc_p')
    v_dc_positive: sym.Var = signals.get('v_dc_positive', enums.VarPowerFlowReferenceType.Vdc)
    block: Block = Block(
        name='Positive DC pole measurement',
        algebraic_vars=list((udc_p,)),
        in_vars=list((v_dc_positive,)),
        out_vars=list((udc_p,)),
        algebraic_eqs=list((
            udc_p - v_dc_positive,
        )),
        init_eqs=dict((
            (udc_p, v_dc_positive),
        )),
        post_init_seed_eqs=dict((
            (udc_p, v_dc_positive),
        )),
    )
    return block


def _build_negative_dc_pole_measurement(signals: T4Signals) -> Block:
    """Construct negative dc pole measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    udc_n: sym.Var = signals.get('negative_dc_pole_measurement_udc_n')
    v_dc_negative: sym.Var = signals.get('v_dc_negative', enums.VarPowerFlowReferenceType.Vdc)
    block: Block = Block(
        name='Negative DC pole measurement',
        algebraic_vars=list((udc_n,)),
        in_vars=list((v_dc_negative,)),
        out_vars=list((udc_n,)),
        algebraic_eqs=list((
            udc_n - v_dc_negative,
        )),
        init_eqs=dict((
            (udc_n, v_dc_negative),
        )),
        post_init_seed_eqs=dict((
            (udc_n, v_dc_negative),
        )),
    )
    return block


def _build_converter_current_measurement(signals: T4Signals) -> Block:
    """Construct converter current measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    ir: sym.Var = signals.get('converter_current_measurement_ir')
    ii: sym.Var = signals.get('converter_current_measurement_ii')
    v_ac_magnitude: sym.Var = signals.get('v_ac_magnitude', enums.VarPowerFlowReferenceType.Vm)
    v_ac_angle: sym.Var = signals.get('v_ac_angle', enums.VarPowerFlowReferenceType.Va)
    p_ac: sym.Var = signals.get('p_ac', enums.VarPowerFlowReferenceType.Pt)
    q_ac: sym.Var = signals.get('q_ac', enums.VarPowerFlowReferenceType.Qt)
    block: Block = Block(
        name='Converter current measurement',
        algebraic_vars=list((ir, ii)),
        in_vars=list((v_ac_magnitude, v_ac_angle, p_ac, q_ac)),
        out_vars=list((ir, ii)),
        algebraic_eqs=list((
            ir - -1.333333330692054 * ((p_ac * (v_ac_magnitude * sym.cos(v_ac_angle)) + q_ac * (v_ac_magnitude * sym.sin(v_ac_angle))) / (v_ac_magnitude * v_ac_magnitude + 1e-09)),
            ii - -1.333333330692054 * ((p_ac * (v_ac_magnitude * sym.sin(v_ac_angle)) - q_ac * (v_ac_magnitude * sym.cos(v_ac_angle))) / (v_ac_magnitude * v_ac_magnitude + 1e-09)),
        )),
        init_eqs=dict((
            (ir, -1.333333330692054 * ((p_ac * (v_ac_magnitude * sym.cos(v_ac_angle)) + q_ac * (v_ac_magnitude * sym.sin(v_ac_angle))) / (v_ac_magnitude * v_ac_magnitude + 1e-09))),
            (ii, -1.333333330692054 * ((p_ac * (v_ac_magnitude * sym.sin(v_ac_angle)) - q_ac * (v_ac_magnitude * sym.cos(v_ac_angle))) / (v_ac_magnitude * v_ac_magnitude + 1e-09))),
        )),
        post_init_seed_eqs=dict((
            (ir, -1.333333330692054 * ((p_ac * (v_ac_magnitude * sym.cos(v_ac_angle)) + q_ac * (v_ac_magnitude * sym.sin(v_ac_angle))) / (v_ac_magnitude * v_ac_magnitude + 1e-09))),
            (ii, -1.333333330692054 * ((p_ac * (v_ac_magnitude * sym.sin(v_ac_angle)) - q_ac * (v_ac_magnitude * sym.cos(v_ac_angle))) / (v_ac_magnitude * v_ac_magnitude + 1e-09))),
        )),
    )
    return block


def _build_converter_voltage_measurement(signals: T4Signals) -> Block:
    """Construct converter voltage measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    vr: sym.Var = signals.get('converter_voltage_measurement_vr')
    vi: sym.Var = signals.get('converter_voltage_measurement_vi')
    lv_vm: sym.Var = signals.get('lv_vm', enums.VarPowerFlowReferenceType.Vm)
    lv_va: sym.Var = signals.get('lv_va', enums.VarPowerFlowReferenceType.Va)
    block: Block = Block(
        name='Converter voltage measurement',
        algebraic_vars=list((vr, vi)),
        in_vars=list((lv_vm, lv_va)),
        out_vars=list((vr, vi)),
        algebraic_eqs=list((
            vr - lv_vm * sym.cos(lv_va),
            vi - lv_vm * sym.sin(lv_va),
        )),
        init_eqs=dict((
            (vr, lv_vm * sym.cos(lv_va)),
            (vi, lv_vm * sym.sin(lv_va)),
        )),
        post_init_seed_eqs=dict((
            (vr, lv_vm * sym.cos(lv_va)),
            (vi, lv_vm * sym.sin(lv_va)),
        )),
    )
    return block


def _build_plant_voltage_measurement(signals: T4Signals) -> Block:
    """Construct plant voltage measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    ur: sym.Var = signals.get('plant_voltage_measurement_ur', enums.VarPowerFlowReferenceType.URt)
    ui: sym.Var = signals.get('plant_voltage_measurement_ui', enums.VarPowerFlowReferenceType.UIt)
    poi_vm: sym.Var = signals.get('poi_vm', enums.VarPowerFlowReferenceType.Vm)
    poi_va: sym.Var = signals.get('poi_va', enums.VarPowerFlowReferenceType.Va)
    block: Block = Block(
        name='Plant voltage measurement',
        algebraic_vars=list((ur, ui)),
        in_vars=list((poi_vm, poi_va)),
        out_vars=list((ur, ui)),
        algebraic_eqs=list((
            ur - poi_vm * sym.cos(poi_va),
            ui - poi_vm * sym.sin(poi_va),
        )),
        init_eqs=dict((
            (ur, poi_vm * sym.cos(poi_va)),
            (ui, poi_vm * sym.sin(poi_va)),
        )),
        post_init_seed_eqs=dict((
            (ur, poi_vm * sym.cos(poi_va)),
            (ui, poi_vm * sym.sin(poi_va)),
        )),
    )
    return block


def _build_plant_current_measurement(signals: T4Signals) -> Block:
    """Construct plant current measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    ir: sym.Var = signals.get('plant_current_measurement_ir')
    ii: sym.Var = signals.get('plant_current_measurement_ii')
    poi_va: sym.Var = signals.get('poi_va', enums.VarPowerFlowReferenceType.Va)
    poi_vm: sym.Var = signals.get('poi_vm', enums.VarPowerFlowReferenceType.Vm)
    breaker_switch_qt: sym.Var = signals.get('breaker_switch_qt')
    breaker_switch_pt: sym.Var = signals.get('breaker_switch_pt')
    block: Block = Block(
        name='Plant current measurement',
        algebraic_vars=list((ir, ii)),
        in_vars=list((poi_va, poi_vm, breaker_switch_qt, breaker_switch_pt)),
        out_vars=list((ir, ii)),
        algebraic_eqs=list((
            ir - 1.3333330312397829 * ((breaker_switch_pt * (poi_vm * sym.cos(poi_va)) + breaker_switch_qt * (poi_vm * sym.sin(poi_va))) / (poi_vm * poi_vm + 1e-09)),
            ii - 1.3333330312397829 * ((breaker_switch_pt * (poi_vm * sym.sin(poi_va)) - breaker_switch_qt * (poi_vm * sym.cos(poi_va))) / (poi_vm * poi_vm + 1e-09)),
        )),
        init_eqs=dict((
            (ir, 1.3333330312397829 * ((breaker_switch_pt * (poi_vm * sym.cos(poi_va)) + breaker_switch_qt * (poi_vm * sym.sin(poi_va))) / (poi_vm * poi_vm + 1e-09))),
            (ii, 1.3333330312397829 * ((breaker_switch_pt * (poi_vm * sym.sin(poi_va)) - breaker_switch_qt * (poi_vm * sym.cos(poi_va))) / (poi_vm * poi_vm + 1e-09))),
        )),
        post_init_seed_eqs=dict((
            (ir, 1.3333330312397829 * ((breaker_switch_pt * (poi_vm * sym.cos(poi_va)) + breaker_switch_qt * (poi_vm * sym.sin(poi_va))) / (poi_vm * poi_vm + 1e-09))),
            (ii, 1.3333330312397829 * ((breaker_switch_pt * (poi_vm * sym.sin(poi_va)) - breaker_switch_qt * (poi_vm * sym.cos(poi_va))) / (poi_vm * poi_vm + 1e-09))),
        )),
    )
    return block


def _build_plant_phase_measurement(signals: T4Signals) -> Block:
    """Construct plant phase measurement as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    state_1: sym.Var = signals.get('plant_phase_measurement_state_1')
    state_2: sym.Var = signals.get('plant_phase_measurement_state_2')
    fmeas_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_fmeas_phase_meter_1532')
    fmeas_phase_meter_1532_2: sym.Var = signals.get('plant_phase_measurement_fmeas_phase_meter_1532_2')
    cosphi_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_cosphi_phase_meter_1532')
    sinphi_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_sinphi_phase_meter_1532')
    poi_va: sym.Var = signals.get('poi_va', enums.VarPowerFlowReferenceType.Va)
    kp_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_kp_phase_meter_1532')
    ki_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_ki_phase_meter_1532')
    fn_phase_meter_1532: sym.Var = signals.get('plant_phase_measurement_fn_phase_meter_1532')
    # Differential states and their right-hand-side equations.
    block: Block = Block(
        name='Plant phase measurement',
        state_vars=list((state_1, state_2)),
        algebraic_vars=list((fmeas_phase_meter_1532, fmeas_phase_meter_1532_2, cosphi_phase_meter_1532, sinphi_phase_meter_1532)),
        in_vars=list((poi_va,)),
        out_vars=list((sinphi_phase_meter_1532, cosphi_phase_meter_1532, fmeas_phase_meter_1532)),
        state_eqs=list((
            kp_phase_meter_1532 * sym.sin(poi_va - state_1) + ki_phase_meter_1532 * state_2,
            sym.sin(poi_va - state_1),
        )),
        algebraic_eqs=list((
            fmeas_phase_meter_1532 - (fn_phase_meter_1532 + (kp_phase_meter_1532 * sym.sin(poi_va - state_1) + ki_phase_meter_1532 * state_2) / 6.283185307179586),
            fmeas_phase_meter_1532_2 - fmeas_phase_meter_1532 / fn_phase_meter_1532,
            cosphi_phase_meter_1532 - sym.cos(state_1),
            sinphi_phase_meter_1532 - sym.sin(state_1),
        )),
        init_eqs=dict((
            (state_1, poi_va),
            (state_2, sym.Const(0.0)),
            (fmeas_phase_meter_1532, sym.Const(60.0)),
            (fmeas_phase_meter_1532_2, sym.Const(1.0)),
            (cosphi_phase_meter_1532, sym.cos(state_1)),
            (sinphi_phase_meter_1532, sym.sin(state_1)),
        )),
        parameters=dict((
            (kp_phase_meter_1532, sym.Const(10.0)),
            (ki_phase_meter_1532, sym.Const(30.0)),
            (fn_phase_meter_1532, sym.Const(60.0)),
        )),
    )
    return block


def _build_breaker_switch_rms(signals: T4Signals) -> Block:
    """Construct breaker/switch rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    pf: sym.Var = signals.get('breaker_switch_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('breaker_switch_pt')
    qf: sym.Var = signals.get('breaker_switch_qf', enums.VarPowerFlowReferenceType.Qf)
    qt: sym.Var = signals.get('breaker_switch_qt')
    bus1_vm: sym.Var = signals.get('bus1_vm', enums.VarPowerFlowReferenceType.Vm)
    bus1_va: sym.Var = signals.get('bus1_va', enums.VarPowerFlowReferenceType.Va)
    poi_vm: sym.Var = signals.get('poi_vm', enums.VarPowerFlowReferenceType.Vm)
    poi_va: sym.Var = signals.get('poi_va', enums.VarPowerFlowReferenceType.Va)
    u: sym.Var = signals.get('breaker_switch_u')
    c_topology: sym.Var = signals.get('breaker_switch_c_topology', enums.VarPowerFlowReferenceType.topology_constraint_status)
    block: Block = Block(
        name='Breaker/Switch RMS',
        algebraic_vars=list((pf, pt, qf, qt)),
        in_vars=list((bus1_vm, bus1_va, poi_vm, poi_va)),
        out_vars=list((pf, pt, qf, qt)),
        algebraic_eqs=list((
            u * c_topology * (pf + pt) + (1.0 - u * c_topology) * pf,
            u * c_topology * (qf + qt) + (1.0 - u * c_topology) * qf,
            u * c_topology * (bus1_vm - poi_vm) + (1.0 - u * c_topology) * pt,
            u * c_topology * (bus1_va - poi_va) + (1.0 - u * c_topology) * qt,
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
            (c_topology, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vaf, bus1_va), (enums.VarPowerFlowReferenceType.Vat, poi_va), (enums.VarPowerFlowReferenceType.Vmf, bus1_vm), (enums.VarPowerFlowReferenceType.Vmt, poi_vm), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt), (enums.VarPowerFlowReferenceType.Qf, qf), (enums.VarPowerFlowReferenceType.Qt, qt), (enums.VarPowerFlowReferenceType.topology_constraint_status, c_topology))),
    )
    return block


def _build_dcn_valve_rms(signals: T4Signals) -> Block:
    """Construct dcn valve rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    if_dc: sym.Var = signals.get('dcn_valve_if_dc')
    pf: sym.Var = signals.get('dcn_valve_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('dcn_valve_pt', enums.VarPowerFlowReferenceType.Pt)
    chopperterminal_1_vdc: sym.Var = signals.get('chopperterminal_1_vdc', enums.VarPowerFlowReferenceType.Vdc)
    v_dc_negative: sym.Var = signals.get('v_dc_negative', enums.VarPowerFlowReferenceType.Vdc)
    r: sym.Var = signals.get('dcn_valve_r')
    u: sym.Var = signals.get('dcn_valve_u')
    block: Block = Block(
        name='DCn Valve RMS',
        algebraic_vars=list((if_dc, pf, pt)),
        in_vars=list((chopperterminal_1_vdc, v_dc_negative)),
        out_vars=list((pf, pt)),
        algebraic_eqs=list((
            r * if_dc - u * (chopperterminal_1_vdc - v_dc_negative),
            pf - u * chopperterminal_1_vdc * if_dc,
            pt + u * v_dc_negative * if_dc,
        )),
        init_eqs=dict((
            (if_dc, u * (chopperterminal_1_vdc - v_dc_negative) / r),
            (pf, u * chopperterminal_1_vdc * if_dc),
            (pt, -u * v_dc_negative * if_dc),
        )),
        post_init_seed_eqs=dict((
            (if_dc, u * (chopperterminal_1_vdc - v_dc_negative) / r),
            (pf, u * chopperterminal_1_vdc * if_dc),
            (pt, -u * v_dc_negative * if_dc),
        )),
        parameters=dict((
            (r, sym.Const(0.01)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vmf, chopperterminal_1_vdc), (enums.VarPowerFlowReferenceType.Vmt, v_dc_negative), (enums.VarPowerFlowReferenceType.If_dc, if_dc), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.dc_line_r_pu, r), (enums.ParamPowerFlowReferenceType.r, r))),
    )
    return block


def _build_dcp_valve_rms(signals: T4Signals) -> Block:
    """Construct dcp valve rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    if_dc: sym.Var = signals.get('dcp_valve_if_dc')
    pf: sym.Var = signals.get('dcp_valve_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('dcp_valve_pt', enums.VarPowerFlowReferenceType.Pt)
    v_dc_positive: sym.Var = signals.get('v_dc_positive', enums.VarPowerFlowReferenceType.Vdc)
    chopperterminal_vdc: sym.Var = signals.get('chopperterminal_vdc', enums.VarPowerFlowReferenceType.Vdc)
    r: sym.Var = signals.get('dcp_valve_r')
    u: sym.Var = signals.get('dcp_valve_u')
    block: Block = Block(
        name='DCp Valve RMS',
        algebraic_vars=list((if_dc, pf, pt)),
        in_vars=list((v_dc_positive, chopperterminal_vdc)),
        out_vars=list((pf, pt)),
        algebraic_eqs=list((
            r * if_dc - u * (v_dc_positive - chopperterminal_vdc),
            pf - u * v_dc_positive * if_dc,
            pt + u * chopperterminal_vdc * if_dc,
        )),
        init_eqs=dict((
            (if_dc, u * (v_dc_positive - chopperterminal_vdc) / r),
            (pf, u * v_dc_positive * if_dc),
            (pt, -u * chopperterminal_vdc * if_dc),
        )),
        post_init_seed_eqs=dict((
            (if_dc, u * (v_dc_positive - chopperterminal_vdc) / r),
            (pf, u * v_dc_positive * if_dc),
            (pt, -u * chopperterminal_vdc * if_dc),
        )),
        parameters=dict((
            (r, sym.Const(0.01)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vmf, v_dc_positive), (enums.VarPowerFlowReferenceType.Vmt, chopperterminal_vdc), (enums.VarPowerFlowReferenceType.If_dc, if_dc), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.dc_line_r_pu, r), (enums.ParamPowerFlowReferenceType.r, r))),
    )
    return block


def _build_cdc_rms(signals: T4Signals) -> Block:
    """Construct cdc rms as an equation block.

    :param signals: Shared physical and control signal namespace.
    :return: Functional block with visible equations and initialization.
    """
    if_dc: sym.Var = signals.get('cdc_if_dc')
    pf: sym.Var = signals.get('cdc_pf', enums.VarPowerFlowReferenceType.Pf)
    pt: sym.Var = signals.get('cdc_pt', enums.VarPowerFlowReferenceType.Pt)
    v_dc_positive: sym.Var = signals.get('v_dc_positive', enums.VarPowerFlowReferenceType.Vdc)
    v_dc_negative: sym.Var = signals.get('v_dc_negative', enums.VarPowerFlowReferenceType.Vdc)
    r: sym.Var = signals.get('cdc_r')
    u: sym.Var = signals.get('cdc_u')
    block: Block = Block(
        name='Cdc RMS',
        algebraic_vars=list((if_dc, pf, pt)),
        in_vars=list((v_dc_positive, v_dc_negative)),
        out_vars=list((pf, pt)),
        algebraic_eqs=list((
            r * if_dc - u * (v_dc_positive - v_dc_negative),
            pf - u * v_dc_positive * if_dc,
            pt + u * v_dc_negative * if_dc,
        )),
        init_eqs=dict((
            (if_dc, u * (v_dc_positive - v_dc_negative) / r),
            (pf, u * v_dc_positive * if_dc),
            (pt, -u * v_dc_negative * if_dc),
        )),
        post_init_seed_eqs=dict((
            (if_dc, u * (v_dc_positive - v_dc_negative) / r),
            (pf, u * v_dc_positive * if_dc),
            (pt, -u * v_dc_negative * if_dc),
        )),
        parameters=dict((
            (r, sym.Const(0.01)),
        )),
        event_dict=dict((
            (u, sym.Const(1.0)),
        )),
        external_mapping=dict(((enums.VarPowerFlowReferenceType.Vmf, v_dc_positive), (enums.VarPowerFlowReferenceType.Vmt, v_dc_negative), (enums.VarPowerFlowReferenceType.If_dc, if_dc), (enums.VarPowerFlowReferenceType.Pf, pf), (enums.VarPowerFlowReferenceType.Pt, pt))),
        api_obj_mapping=dict(((enums.ParamPowerFlowReferenceType.dc_line_r_pu, r), (enums.ParamPowerFlowReferenceType.r, r))),
    )
    return block


def build_t4_grid() -> MultiCircuit:
    """Build the electrical network and install the functional T4 models.

    :return: Standalone circuit ready for native export.
    """
    grid: MultiCircuit = MultiCircuit(name='T4 functional RMS model', Sbase=100.0, fbase=60.0)
    grid.comments = 'T4 functional equation blocks; documented DC constant-power approximation and blocked valves.'
    signals: T4Signals = T4Signals(grid.var_factory)
    # Electrical equipment is declared explicitly before its connections.
    bus1: dev.Bus = dev.Bus(name='BUS1', idtag='1542', Vnom=120.0, Vm0=1.00181603088022, Va0=0.0780380612934548)
    bus1.disable_auto_updates()
    bus2: dev.Bus = dev.Bus(name='BUS2', idtag='1543', Vnom=120.0, Vm0=1.00000000004248, Va0=2.8834649409194194e-11)
    bus2.disable_auto_updates()
    bus3: dev.Bus = dev.Bus(name='BUS3', idtag='1544', Vnom=120.0, Vm0=0.97114287457692, Va0=0.005473494709027634)
    bus3.disable_auto_updates()
    bus4: dev.Bus = dev.Bus(name='BUS4', idtag='1545', Vnom=120.0, Vm0=0.96375006831033, Va0=-0.019719907311651252)
    bus4.disable_auto_updates()
    bus5: dev.Bus = dev.Bus(name='BUS5', idtag='1546', Vnom=25.0, Vm0=0.91128397733847, Va0=-0.624036543072389)
    bus5.disable_auto_updates()
    bus7: dev.Bus = dev.Bus(name='BUS7', idtag='1547', Vnom=25.0, Vm0=0.90326846712383, Va0=-0.6509962110626955)
    bus7.disable_auto_updates()
    chopperterminal_1: dev.Bus = dev.Bus(name='ChopperTerminal(1)', idtag='1548', Vnom=0.575, is_dc=True, Vm0=1.40308472490936e-09, Va0=3.141592653589793, graphic_type=enums.BusGraphicType.Connectivity)
    chopperterminal_1.disable_auto_updates()
    chopperterminal: dev.Bus = dev.Bus(name='ChopperTerminal', idtag='1549', Vnom=0.575, is_dc=True, Vm0=1.38548472501004e-09, Va0=3.141592653589793, graphic_type=enums.BusGraphicType.Connectivity)
    chopperterminal.disable_auto_updates()
    chopper_bus: dev.Bus = dev.Bus(name='Chopper_Bus', idtag='1550', Vnom=0.575, is_dc=True, Vm0=1.39428472475559e-09, Va0=3.141592653589793, graphic_type=enums.BusGraphicType.Connectivity)
    chopper_bus.disable_auto_updates()
    collectorgrid: dev.Bus = dev.Bus(name='CollectorGrid', idtag='1551', Vnom=66.0, Vm0=1.01015907360426, Va0=-0.3395506366170878)
    collectorgrid.disable_auto_updates()
    dc: dev.Bus = dev.Bus(name='DC+', idtag='1552', Vnom=0.575, is_dc=True, Vm0=0.99999992902345)
    dc.disable_auto_updates()
    dc_1553: dev.Bus = dev.Bus(name='DC-', idtag='1553', Vnom=0.575, is_dc=True, Vm0=1.00000007097654, Va0=3.141592653589793)
    dc_1553.disable_auto_updates()
    lv: dev.Bus = dev.Bus(name='LV', idtag='1554', Vnom=0.575, Vm0=1.01193667172577, Va0=0.23008015958092023)
    lv.disable_auto_updates()
    mv: dev.Bus = dev.Bus(name='MV', idtag='1555', Vnom=66.0, Vm0=1.01213238311773, Va0=-0.3374107762374676)
    mv.disable_auto_updates()
    poi: dev.Bus = dev.Bus(name='POI', idtag='1556', Vnom=120.0, Vm0=1.00181603094703, Va0=0.0780380612934548)
    poi.disable_auto_updates()
    seriesreactor: dev.Bus = dev.Bus(name='SeriesReactor', idtag='1557', Vnom=0.575, Vm0=1.00637678258956, Va0=0.363013453944152)
    seriesreactor.disable_auto_updates()
    fault: dev.Bus = dev.Bus(name='Fault', idtag='1558', Vnom=120.0, Vm0=0.97114287457692, Va0=0.005473494709027634)
    fault.disable_auto_updates()
    ac_voltage_source_internal: dev.Bus = dev.Bus(name='AC Voltage Source internal', idtag='1563:internal', Vnom=120.0, is_slack=True)
    ac_voltage_source_internal.disable_auto_updates()
    general_load: dev.Load = dev.Load(name='General Load', idtag='1524', P=30.0, Q=15.0)
    general_load.disable_auto_updates()
    load1: dev.Load = dev.Load(name='Load1', idtag='1525', P=30.0, Q=15.0)
    load1.disable_auto_updates()
    filter1: dev.Shunt = dev.Shunt(name='Filter1', idtag='1537', G=4.6912135216268704e-08, B=3.376948999998871)
    filter1.disable_auto_updates()
    filter2: dev.Shunt = dev.Shunt(name='Filter2', idtag='1538', G=5.703723510331312e-09, B=3.375479999999932)
    filter2.disable_auto_updates()
    ac_voltage_source: dev.ExternalGrid = dev.ExternalGrid(name='AC Voltage Source', idtag='1563', mode=enums.ExternalGridMode.VD)
    ac_voltage_source.disable_auto_updates()
    dc_current_source_two_terminals_terminal_1: dev.CurrentInjection = dev.CurrentInjection(name='DC Current Source/two terminals / terminal 1', idtag='1479:1', Ir=33.749998749999996)
    dc_current_source_two_terminals_terminal_1.disable_auto_updates()
    dc_current_source_two_terminals_terminal_2: dev.CurrentInjection = dev.CurrentInjection(name='DC Current Source/two terminals / terminal 2', idtag='1479:2', Ir=-33.749998749999996)
    dc_current_source_two_terminals_terminal_2.disable_auto_updates()
    transmissionline: dev.SequenceLineType = dev.SequenceLineType(name='TransmissionLine', idtag='b60915d65b004c0fbfc46ea74363654f', Imax=0.360843, Vnom=120.0, R=0.127, X=0.4794, B=3.4788, R0=0.3125, X0=1.6621, B0=1.8166)
    transmissionline.disable_auto_updates()
    collectorgrid_dfa74d3dc0384ac58a344748fe55d470: dev.SequenceLineType = dev.SequenceLineType(name='CollectorGrid', idtag='dfa74d3dc0384ac58a344748fe55d470', Imax=0.65608, Vnom=66.0, R=0.1265, X=0.144425, B=2638.938, R0=0.1265, X0=0.144425, B0=2638.938)
    collectorgrid_dfa74d3dc0384ac58a344748fe55d470.disable_auto_updates()
    loadtx: dev.TransformerType = dev.TransformerType(nominal_power=50.0, copper_losses=187.5, short_circuit_voltage=15.78446, total_positions=1, neutral_position=0, dV=0.0, asymmetry_angle=0.0, name='LoadTx', idtag='0d045ad271f84890b42ee84a77516332', vector_group_number=1)
    loadtx.disable_auto_updates()
    wptx: dev.TransformerType = dev.TransformerType(nominal_power=75.0, copper_losses=225.0, short_circuit_voltage=12.00375, total_positions=1, neutral_position=0, dV=0.0, asymmetry_angle=0.0, tc_type=enums.TapChangerTypes.VoltageRegulation, name='WPTx', idtag='5e5dfa14a22245879b78b82c5f89055c', vector_group_number=1)
    wptx.disable_auto_updates()
    wttx: dev.TransformerType = dev.TransformerType(nominal_power=75.0, copper_losses=150.0, short_circuit_voltage=5.003998, total_positions=1, neutral_position=0, dV=0.0, asymmetry_angle=0.0, tc_type=enums.TapChangerTypes.VoltageRegulation, name='WTTx', idtag='5030b18408824035b3ac80fc3f71a11f', vector_group_number=11)
    wttx.disable_auto_updates()
    v_2_winding_transformer: dev.Transformer2W = dev.Transformer2W(name='2-Winding Transformer', idtag='1559', HV=120.0, LV=25.0, nominal_power=50.0, copper_losses=187.5, short_circuit_voltage=15.78446, r=0.0075, x=0.31560009663598015, g=0.0, b=0.0, rate=50.0, tap_module_max=1.0, tap_module_min=1.0, tap_phase_max=0.0, tap_phase_min=0.0, r0=0.0075, x0=0.31560009663598015, r2=0.0075, x2=0.31560009663598015, conn_f=enums.WindingType.Delta)
    v_2_winding_transformer.disable_auto_updates()
    wptx_1560: dev.Transformer2W = dev.Transformer2W(name='WPTx', idtag='1560', HV=120.0, LV=66.0, nominal_power=75.0, copper_losses=225.0, short_circuit_voltage=12.00375, r=0.004, x=0.16000000781249982, g=0.0, b=0.0, rate=75.0, tap_module_max=1.0, tap_module_min=1.0, tap_phase_max=0.0, tap_phase_min=0.0, r0=0.004, x0=0.16000000781249982, r2=0.004, x2=0.16000000781249982, conn_t=enums.WindingType.Delta)
    wptx_1560.disable_auto_updates()
    wttx_1561: dev.Transformer2W = dev.Transformer2W(name='WTTx', idtag='1561', HV=66.0, LV=0.575, nominal_power=75.0, copper_losses=150.0, short_circuit_voltage=5.003998, r=0.002666666666666667, x=0.06666666131200513, g=0.0, b=0.0, rate=75.0, tap_module_max=1.0, tap_module_min=1.0, tap_phase_max=0.0, tap_phase_min=0.0, r0=0.0026666666666666666, x0=0.06666666131200512, r2=0.002666666666666667, x2=0.06666666131200513, conn_f=enums.WindingType.Delta)
    wttx_1561.disable_auto_updates()
    loadtx1: dev.Transformer2W = dev.Transformer2W(name='LoadTx1', idtag='1562', HV=120.0, LV=25.0, nominal_power=50.0, copper_losses=187.5, short_circuit_voltage=15.78446, r=0.0075, x=0.31560009663598015, g=0.0, b=0.0, rate=50.0, tap_module_max=1.0, tap_module_min=1.0, tap_phase_max=0.0, tap_phase_min=0.0, r0=0.0075, x0=0.31560009663598015, r2=0.0075, x2=0.31560009663598015, conn_f=enums.WindingType.Delta)
    loadtx1.disable_auto_updates()
    line_6: dev.Line = dev.Line(name='Line(6)', idtag='1517', r=0.0029040404040404, x=0.0033155417814509, b=0.11495213928, rate=75.0000169928147, r0=0.0029040404040404, x0=0.0033155417814509, b0=0.11495213928, length=1.0)
    line_6.disable_auto_updates()
    line_1: dev.Line = dev.Line(name='Line(1)', idtag='1518', r=0.04403595547160111, x=0.16635079979067183, b=0.025056065958725546, g=2.3073640409233647e-06, rate=74.9998091467178, length=50.0, r0=0.10823407823040226, x0=0.5764179107335238, b0=0.013087753478818276, g0=1.5492296353473671e-06)
    line_1.disable_auto_updates()
    line_2: dev.Line = dev.Line(name='Line(2)', idtag='1519', r=0.06593913697449587, x=0.2493246545851186, b=0.03760043686035023, g=7.795480218748834e-06, rate=74.9998091467178, length=75.0, r0=0.16184013709112782, x0=0.863315127486533, b0=0.019647093323442333, g0=5.238538496018781e-06)
    line_2.disable_auto_updates()
    line_3: dev.Line = dev.Line(name='Line(3)', idtag='1520', r=0.04403595547160111, x=0.16635079979067183, b=0.025056065958725546, g=2.3073640409233647e-06, rate=74.9998091467178, length=50.0, r0=0.10823407823040226, x0=0.5764179107335238, b0=0.013087753478818276, g0=1.5492296353473671e-06)
    line_3.disable_auto_updates()
    line_4: dev.Line = dev.Line(name='Line(4)', idtag='1521', r=0.08770475933322605, x=0.332056855036687, b=0.050164448785361415, g=1.8505193638238605e-05, rate=74.9998091467178, length=100.0, r0=0.2148346207349429, x0=1.1486408271136326, b0=0.026225052122911697, g0=1.245020338756288e-05)
    line_4.disable_auto_updates()
    line_5: dev.Line = dev.Line(name='Line(5)', idtag='1522', r=0.0, x=0.0, b=0.0, rate=74.9998091467178, length=0.0, r0=0.0, x0=0.0, b0=0.0)
    line_5.disable_auto_updates()
    line: dev.Line = dev.Line(name='Line', idtag='1523', r=0.04403595547160111, x=0.16635079979067183, b=0.025056065958725546, g=2.3073640409233647e-06, rate=74.9998091467178, length=50.0, r0=0.10823407823040226, x0=0.5764179107335238, b0=0.013087753478818276, g0=1.5492296353473671e-06)
    line.disable_auto_updates()
    pwm_converter: dev.VSC = dev.VSC(name='PWM Converter', idtag='1566', design_rate=75.0, rate=75.0, alpha1=0.0, alpha2=0.0, alpha3=0.0, dc_voltage_base=1.15, control1=enums.ConverterControlType.Vm_dc, control1_val=2.0, control2=enums.ConverterControlType.Qac)
    pwm_converter.disable_auto_updates()
    ac_voltage_source_impedance: dev.SeriesReactance = dev.SeriesReactance(name='AC Voltage Source impedance', idtag='1563:impedance', r=0.006944444444444444, x=0.0625, r0=0.020833333333333332, x0=0.20833333333333334, r2=0.006944444444444444, x2=0.0625)
    ac_voltage_source_impedance.disable_auto_updates()
    chopper_neg: dev.SeriesReactance = dev.SeriesReactance(name='Chopper_neg', idtag='1539', r=0.0, x=0.0, rate=75.0, r0=0.0, x0=0.0, r2=0.0, x2=0.0)
    chopper_neg.disable_auto_updates()
    chopper_pos: dev.SeriesReactance = dev.SeriesReactance(name='Chopper_pos', idtag='1540', r=0.0, x=0.0, rate=75.0, r0=0.0, x0=0.0, r2=0.0, x2=0.0)
    chopper_pos.disable_auto_updates()
    series_reactor: dev.SeriesReactance = dev.SeriesReactance(name='Series Reactor', idtag='1541', r=0.003327031111111111, x=0.19999766208407738, rate=75.0, r0=0.003327031111111111, x0=0.19999766208407738, r2=0.003327031111111111, x2=0.19999766208407738)
    series_reactor.disable_auto_updates()
    breaker_switch: dev.Switch = dev.Switch(name='Breaker/Switch', idtag='1478')
    breaker_switch.disable_auto_updates()
    dcn_valve: dev.Switch = dev.Switch(name='DCn Valve', idtag='1564', r=0.0, x=0.0, rate=33.749998749999996, active=False, normal_open=True, rated_current=58.69565)
    dcn_valve.disable_auto_updates()
    dcp_valve: dev.Switch = dev.Switch(name='DCp Valve', idtag='1565', r=0.0, x=0.0, rate=33.749998749999996, active=False, normal_open=True, rated_current=58.69565)
    dcp_valve.disable_auto_updates()
    cdc: dev.Switch = dev.Switch(name='Cdc', idtag='1536', r=0.0, x=0.0, rate=74.99999849999999, active=False, normal_open=True, rated_current=65.21739)
    cdc.disable_auto_updates()
    # BUS1
    bus1.x = 656.25
    bus1.y = -371.875
    bus1.active_prof.default_value = True
    bus1.is_slack_prof.default_value = False
    bus1.Vm0_prof.default_value = 1.00181603088022
    bus1.Va0_prof.default_value = 0.0780380612934548
    bus1.Vmin_prof.default_value = 0.9
    bus1.Vmax_prof.default_value = 1.1
    # BUS2
    bus2.x = 656.25
    bus2.y = -853.125
    bus2.active_prof.default_value = True
    bus2.is_slack_prof.default_value = False
    bus2.Vm0_prof.default_value = 1.00000000004248
    bus2.Va0_prof.default_value = 2.8834649409194194e-11
    bus2.Vmin_prof.default_value = 0.9
    bus2.Vmax_prof.default_value = 1.1
    # BUS3
    bus3.x = 754.6875
    bus3.y = -612.5
    bus3.active_prof.default_value = True
    bus3.is_slack_prof.default_value = False
    bus3.Vm0_prof.default_value = 0.97114287457692
    bus3.Va0_prof.default_value = 0.005473494709027634
    bus3.Vmin_prof.default_value = 0.9
    bus3.Vmax_prof.default_value = 1.1
    # BUS4
    bus4.x = 831.25
    bus4.y = -721.875
    bus4.active_prof.default_value = True
    bus4.is_slack_prof.default_value = False
    bus4.Vm0_prof.default_value = 0.96375006831033
    bus4.Va0_prof.default_value = -0.019719907311651252
    bus4.Vmin_prof.default_value = 0.9
    bus4.Vmax_prof.default_value = 1.1
    # BUS5
    bus5.x = 731.682
    bus5.y = -458.39585
    bus5.active_prof.default_value = True
    bus5.is_slack_prof.default_value = False
    bus5.Vm0_prof.default_value = 0.91128397733847
    bus5.Va0_prof.default_value = -0.624036543072389
    bus5.Vmin_prof.default_value = 0.9
    bus5.Vmax_prof.default_value = 1.1
    # BUS7
    bus7.x = 918.75
    bus7.y = -612.5
    bus7.active_prof.default_value = True
    bus7.is_slack_prof.default_value = False
    bus7.Vm0_prof.default_value = 0.90326846712383
    bus7.Va0_prof.default_value = -0.6509962110626955
    bus7.Vmin_prof.default_value = 0.9
    bus7.Vmax_prof.default_value = 1.1
    # ChopperTerminal(1)
    chopperterminal_1.x = 1290.625
    chopperterminal_1.y = -306.25005
    chopperterminal_1.active_prof.default_value = True
    chopperterminal_1.is_slack_prof.default_value = False
    chopperterminal_1.Vm0_prof.default_value = 1.40308472490936e-09
    chopperterminal_1.Va0_prof.default_value = 3.141592653589793
    chopperterminal_1.Vmin_prof.default_value = 0.9
    chopperterminal_1.Vmax_prof.default_value = 1.1
    # ChopperTerminal
    chopperterminal.x = 1290.625
    chopperterminal.y = -546.875
    chopperterminal.active_prof.default_value = True
    chopperterminal.is_slack_prof.default_value = False
    chopperterminal.Vm0_prof.default_value = 1.38548472501004e-09
    chopperterminal.Va0_prof.default_value = 3.141592653589793
    chopperterminal.Vmin_prof.default_value = 0.9
    chopperterminal.Vmax_prof.default_value = 1.1
    # Chopper_Bus
    chopper_bus.x = 1290.625
    chopper_bus.y = -415.625
    chopper_bus.active_prof.default_value = True
    chopper_bus.is_slack_prof.default_value = False
    chopper_bus.Vm0_prof.default_value = 1.39428472475559e-09
    chopper_bus.Va0_prof.default_value = 3.141592653589793
    chopper_bus.Vmin_prof.default_value = 0.9
    chopper_bus.Vmax_prof.default_value = 1.1
    # CollectorGrid
    collectorgrid.x = 459.375
    collectorgrid.y = -831.25
    collectorgrid.active_prof.default_value = True
    collectorgrid.is_slack_prof.default_value = False
    collectorgrid.Vm0_prof.default_value = 1.01015907360426
    collectorgrid.Va0_prof.default_value = -0.3395506366170878
    collectorgrid.Vmin_prof.default_value = 0.9
    collectorgrid.Vmax_prof.default_value = 1.1
    # DC+
    dc.x = 940.625
    dc.y = -459.375
    dc.active_prof.default_value = True
    dc.is_slack_prof.default_value = False
    dc.Vm0_prof.default_value = 0.99999992902345
    dc.Va0_prof.default_value = 0.0
    dc.Vmin_prof.default_value = 0.9
    dc.Vmax_prof.default_value = 1.1
    # DC-
    dc_1553.x = 940.625
    dc_1553.y = -262.5
    dc_1553.active_prof.default_value = True
    dc_1553.is_slack_prof.default_value = False
    dc_1553.Vm0_prof.default_value = 1.00000007097654
    dc_1553.Va0_prof.default_value = 3.141592653589793
    dc_1553.Vmin_prof.default_value = 0.9
    dc_1553.Vmax_prof.default_value = 1.1
    # LV
    lv.x = 525.0
    lv.y = -612.5
    lv.active_prof.default_value = True
    lv.is_slack_prof.default_value = False
    lv.Vm0_prof.default_value = 1.01193667172577
    lv.Va0_prof.default_value = 0.23008015958092023
    lv.Vmin_prof.default_value = 0.9
    lv.Vmax_prof.default_value = 1.1
    # MV
    mv.x = 459.375
    mv.y = -743.75
    mv.active_prof.default_value = True
    mv.is_slack_prof.default_value = False
    mv.Vm0_prof.default_value = 1.01213238311773
    mv.Va0_prof.default_value = -0.3374107762374676
    mv.Vmin_prof.default_value = 0.9
    mv.Vmax_prof.default_value = 1.1
    # POI
    poi.x = 459.375
    poi.y = -940.625
    poi.active_prof.default_value = True
    poi.is_slack_prof.default_value = False
    poi.Vm0_prof.default_value = 1.00181603094703
    poi.Va0_prof.default_value = 0.0780380612934548
    poi.Vmin_prof.default_value = 0.9
    poi.Vmax_prof.default_value = 1.1
    # SeriesReactor
    seriesreactor.x = 525.0
    seriesreactor.y = -481.25
    seriesreactor.active_prof.default_value = True
    seriesreactor.is_slack_prof.default_value = False
    seriesreactor.Vm0_prof.default_value = 1.00637678258956
    seriesreactor.Va0_prof.default_value = 0.363013453944152
    seriesreactor.Vmin_prof.default_value = 0.9
    seriesreactor.Vmax_prof.default_value = 1.1
    # Fault
    fault.x = 853.125
    fault.y = -481.25
    fault.active_prof.default_value = True
    fault.is_slack_prof.default_value = False
    fault.Vm0_prof.default_value = 0.97114287457692
    fault.Va0_prof.default_value = 0.005473494709027634
    fault.Vmin_prof.default_value = 0.9
    fault.Vmax_prof.default_value = 1.1
    # AC Voltage Source internal
    ac_voltage_source_internal.active_prof.default_value = True
    ac_voltage_source_internal.is_slack_prof.default_value = True
    ac_voltage_source_internal.Vm0_prof.default_value = 1.0
    ac_voltage_source_internal.Va0_prof.default_value = 0.0
    ac_voltage_source_internal.Vmin_prof.default_value = 0.9
    ac_voltage_source_internal.Vmax_prof.default_value = 1.1
    # General Load
    general_load.Pa = 10.0
    general_load.Pb = 10.0
    general_load.Pc = 10.0
    general_load.Qa = 5.0
    general_load.Qb = 5.0
    general_load.Qc = 5.0
    general_load.active_prof.default_value = True
    general_load.Cost_prof.default_value = 1200.0
    general_load.shift_key_prof.default_value = 1.0
    general_load.P_prof.default_value = 30.0
    general_load.Pa_prof.default_value = 10.0
    general_load.Pb_prof.default_value = 10.0
    general_load.Pc_prof.default_value = 10.0
    general_load.Q_prof.default_value = 15.0
    general_load.Qa_prof.default_value = 5.0
    general_load.Qb_prof.default_value = 5.0
    general_load.Qc_prof.default_value = 5.0
    general_load.Ir_prof.default_value = 0.0
    general_load.Ir1_prof.default_value = 0.0
    general_load.Ir2_prof.default_value = 0.0
    general_load.Ir3_prof.default_value = 0.0
    general_load.Ii_prof.default_value = 0.0
    general_load.Ii1_prof.default_value = 0.0
    general_load.Ii2_prof.default_value = 0.0
    general_load.Ii3_prof.default_value = 0.0
    general_load.G_prof.default_value = 0.0
    general_load.G1_prof.default_value = 0.0
    general_load.G2_prof.default_value = 0.0
    general_load.G3_prof.default_value = 0.0
    general_load.B_prof.default_value = 0.0
    general_load.B1_prof.default_value = 0.0
    general_load.B2_prof.default_value = 0.0
    general_load.B3_prof.default_value = 0.0
    general_load.n_customers_prof.default_value = 0
    # Load1
    load1.Pa = 10.0
    load1.Pb = 10.0
    load1.Pc = 10.0
    load1.Qa = 5.0
    load1.Qb = 5.0
    load1.Qc = 5.0
    load1.active_prof.default_value = True
    load1.Cost_prof.default_value = 1200.0
    load1.shift_key_prof.default_value = 1.0
    load1.P_prof.default_value = 30.0
    load1.Pa_prof.default_value = 10.0
    load1.Pb_prof.default_value = 10.0
    load1.Pc_prof.default_value = 10.0
    load1.Q_prof.default_value = 15.0
    load1.Qa_prof.default_value = 5.0
    load1.Qb_prof.default_value = 5.0
    load1.Qc_prof.default_value = 5.0
    load1.Ir_prof.default_value = 0.0
    load1.Ir1_prof.default_value = 0.0
    load1.Ir2_prof.default_value = 0.0
    load1.Ir3_prof.default_value = 0.0
    load1.Ii_prof.default_value = 0.0
    load1.Ii1_prof.default_value = 0.0
    load1.Ii2_prof.default_value = 0.0
    load1.Ii3_prof.default_value = 0.0
    load1.G_prof.default_value = 0.0
    load1.G1_prof.default_value = 0.0
    load1.G2_prof.default_value = 0.0
    load1.G3_prof.default_value = 0.0
    load1.B_prof.default_value = 0.0
    load1.B1_prof.default_value = 0.0
    load1.B2_prof.default_value = 0.0
    load1.B3_prof.default_value = 0.0
    load1.n_customers_prof.default_value = 0
    # Filter1
    filter1.conn = enums.ShuntConnectionType.FloatingStar
    filter1.Ga = 1.56373784054229e-08
    filter1.Gb = 1.56373784054229e-08
    filter1.Gc = 1.56373784054229e-08
    filter1.Ba = 1.1256496666662903
    filter1.Bb = 1.1256496666662903
    filter1.Bc = 1.1256496666662903
    filter1.ysh.parse(dict((('size', 4), ('values_r', list((list((3.12747568108458e-08, -1.56373784054229e-08, -1.56373784054229e-08, -1.56373784054229e-08)), list((-1.56373784054229e-08, 3.12747568108458e-08, -1.56373784054229e-08, -1.56373784054229e-08)), list((-1.56373784054229e-08, -1.56373784054229e-08, 3.12747568108458e-08, -1.56373784054229e-08)), list((-1.56373784054229e-08, -1.56373784054229e-08, -1.56373784054229e-08, 3.12747568108458e-08))))), ('values_i', list((list((2.2512993333325806, -1.1256496666662903, -1.1256496666662903, -1.1256496666662903)), list((-1.1256496666662903, 2.2512993333325806, -1.1256496666662903, -1.1256496666662903)), list((-1.1256496666662903, -1.1256496666662903, 2.2512993333325806, -1.1256496666662903)), list((-1.1256496666662903, -1.1256496666662903, -1.1256496666662903, 2.2512993333325806))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    filter1.active_prof.default_value = True
    filter1.Cost_prof.default_value = 0.0
    filter1.shift_key_prof.default_value = 1.0
    filter1.G_prof.default_value = 4.6912135216268704e-08
    filter1.G0_prof.default_value = 0.0
    filter1.Ga_prof.default_value = 1.56373784054229e-08
    filter1.Gb_prof.default_value = 1.56373784054229e-08
    filter1.Gc_prof.default_value = 1.56373784054229e-08
    filter1.B_prof.default_value = 3.376948999998871
    filter1.B0_prof.default_value = 0.0
    filter1.Ba_prof.default_value = 1.1256496666662903
    filter1.Bb_prof.default_value = 1.1256496666662903
    filter1.Bc_prof.default_value = 1.1256496666662903
    # Filter2
    filter2.conn = enums.ShuntConnectionType.FloatingStar
    filter2.Ga = 1.9012411701104373e-09
    filter2.Gb = 1.9012411701104373e-09
    filter2.Gc = 1.9012411701104373e-09
    filter2.Ba = 1.1251599999999773
    filter2.Bb = 1.1251599999999773
    filter2.Bc = 1.1251599999999773
    filter2.ysh.parse(dict((('size', 4), ('values_r', list((list((3.8024823402208746e-09, -1.9012411701104373e-09, -1.9012411701104373e-09, -1.9012411701104373e-09)), list((-1.9012411701104373e-09, 3.8024823402208746e-09, -1.9012411701104373e-09, -1.9012411701104373e-09)), list((-1.9012411701104373e-09, -1.9012411701104373e-09, 3.8024823402208746e-09, -1.9012411701104373e-09)), list((-1.9012411701104373e-09, -1.9012411701104373e-09, -1.9012411701104373e-09, 3.8024823402208746e-09))))), ('values_i', list((list((2.2503199999999546, -1.1251599999999773, -1.1251599999999773, -1.1251599999999773)), list((-1.1251599999999773, 2.2503199999999546, -1.1251599999999773, -1.1251599999999773)), list((-1.1251599999999773, -1.1251599999999773, 2.2503199999999546, -1.1251599999999773)), list((-1.1251599999999773, -1.1251599999999773, -1.1251599999999773, 2.2503199999999546))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    filter2.active_prof.default_value = True
    filter2.Cost_prof.default_value = 0.0
    filter2.shift_key_prof.default_value = 1.0
    filter2.G_prof.default_value = 5.703723510331312e-09
    filter2.G0_prof.default_value = 0.0
    filter2.Ga_prof.default_value = 1.9012411701104373e-09
    filter2.Gb_prof.default_value = 1.9012411701104373e-09
    filter2.Gc_prof.default_value = 1.9012411701104373e-09
    filter2.B_prof.default_value = 3.375479999999932
    filter2.B0_prof.default_value = 0.0
    filter2.Ba_prof.default_value = 1.1251599999999773
    filter2.Bb_prof.default_value = 1.1251599999999773
    filter2.Bc_prof.default_value = 1.1251599999999773
    # AC Voltage Source
    ac_voltage_source.active_prof.default_value = True
    ac_voltage_source.Cost_prof.default_value = 0.0
    ac_voltage_source.shift_key_prof.default_value = 1.0
    ac_voltage_source.P_prof.default_value = 0.0
    ac_voltage_source.Pa_prof.default_value = 0.0
    ac_voltage_source.Pb_prof.default_value = 0.0
    ac_voltage_source.Pc_prof.default_value = 0.0
    ac_voltage_source.Q_prof.default_value = 0.0
    ac_voltage_source.Qa_prof.default_value = 0.0
    ac_voltage_source.Qb_prof.default_value = 0.0
    ac_voltage_source.Qc_prof.default_value = 0.0
    ac_voltage_source.Vm_prof.default_value = 1.0
    ac_voltage_source.Va_prof.default_value = 0.0
    # DC Current Source/two terminals / terminal 1
    dc_current_source_two_terminals_terminal_1.active_prof.default_value = True
    dc_current_source_two_terminals_terminal_1.Cost_prof.default_value = 1200.0
    dc_current_source_two_terminals_terminal_1.shift_key_prof.default_value = 1.0
    dc_current_source_two_terminals_terminal_1.Ir_prof.default_value = 33.749998749999996
    dc_current_source_two_terminals_terminal_1.Ir1_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_1.Ir2_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_1.Ir3_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_1.Ii_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_1.Ii1_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_1.Ii2_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_1.Ii3_prof.default_value = 0.0
    # DC Current Source/two terminals / terminal 2
    dc_current_source_two_terminals_terminal_2.active_prof.default_value = True
    dc_current_source_two_terminals_terminal_2.Cost_prof.default_value = 1200.0
    dc_current_source_two_terminals_terminal_2.shift_key_prof.default_value = 1.0
    dc_current_source_two_terminals_terminal_2.Ir_prof.default_value = -33.749998749999996
    dc_current_source_two_terminals_terminal_2.Ir1_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_2.Ir2_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_2.Ir3_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_2.Ii_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_2.Ii1_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_2.Ii2_prof.default_value = 0.0
    dc_current_source_two_terminals_terminal_2.Ii3_prof.default_value = 0.0
    # TransmissionLine
    transmissionline.Cnf = 0.0
    transmissionline.Cnf0 = 0.0
    # CollectorGrid
    collectorgrid_dfa74d3dc0384ac58a344748fe55d470.Cnf = 0.0
    collectorgrid_dfa74d3dc0384ac58a344748fe55d470.Cnf0 = 0.0
    # LoadTx
    loadtx.HV = 120.0
    loadtx.LV = 25.0
    loadtx.conn_hv = enums.WindingType.Delta
    loadtx.conn_lv = enums.WindingType.GroundedStar
    # WPTx
    wptx.HV = 120.0
    wptx.LV = 66.0
    # WTTx
    wttx.HV = 66.0
    wttx.LV = 0.575
    wttx.conn_hv = enums.WindingType.Delta
    wttx.conn_lv = enums.WindingType.GroundedStar
    # 2-Winding Transformer
    v_2_winding_transformer.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'NoRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', False), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    v_2_winding_transformer.vector_group_number = 1
    v_2_winding_transformer.active_prof.default_value = True
    v_2_winding_transformer.rate_prof.default_value = 50.0
    v_2_winding_transformer.contingency_factor_prof.default_value = 1.0
    v_2_winding_transformer.protection_rating_factor_prof.default_value = 1.4
    v_2_winding_transformer.Cost_prof.default_value = 100.0
    v_2_winding_transformer.temp_oper_prof.default_value = 20.0
    v_2_winding_transformer.tap_module_prof.default_value = 1.0
    v_2_winding_transformer.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    v_2_winding_transformer.vset_prof.default_value = 1.0
    v_2_winding_transformer.Qset_prof.default_value = 0.0
    v_2_winding_transformer.tap_phase_prof.default_value = 0.0
    v_2_winding_transformer.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    v_2_winding_transformer.Pset_prof.default_value = 0.0
    # WPTx
    wptx_1560.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'VoltageRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', True), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    wptx_1560.vector_group_number = 1
    wptx_1560.active_prof.default_value = True
    wptx_1560.rate_prof.default_value = 75.0
    wptx_1560.contingency_factor_prof.default_value = 1.0
    wptx_1560.protection_rating_factor_prof.default_value = 1.4
    wptx_1560.Cost_prof.default_value = 100.0
    wptx_1560.temp_oper_prof.default_value = 20.0
    wptx_1560.tap_module_prof.default_value = 1.0
    wptx_1560.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    wptx_1560.vset_prof.default_value = 1.0
    wptx_1560.Qset_prof.default_value = 0.0
    wptx_1560.tap_phase_prof.default_value = 0.0
    wptx_1560.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    wptx_1560.Pset_prof.default_value = 0.0
    # WTTx
    wttx_1561.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'VoltageRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', True), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    wttx_1561.vector_group_number = 11
    wttx_1561.active_prof.default_value = True
    wttx_1561.rate_prof.default_value = 75.0
    wttx_1561.contingency_factor_prof.default_value = 1.0
    wttx_1561.protection_rating_factor_prof.default_value = 1.4
    wttx_1561.Cost_prof.default_value = 100.0
    wttx_1561.temp_oper_prof.default_value = 20.0
    wttx_1561.tap_module_prof.default_value = 1.0
    wttx_1561.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    wttx_1561.vset_prof.default_value = 1.0
    wttx_1561.Qset_prof.default_value = 0.0
    wttx_1561.tap_phase_prof.default_value = 0.0
    wttx_1561.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    wttx_1561.Pset_prof.default_value = 0.0
    # LoadTx1
    loadtx1.tap_changer.parse(dict((('asymmetry_angle', 0.0), ('total_positions', 1), ('dV', 0.0), ('neutral_position', 0), ('normal_position', 2), ('tap_position', 0), ('type', 'NoRegulation'), ('low_step', 0), ('negative_low', False), ('tap_module_table', list((1.0,))), ('tap_phase_table', list((0.0,))), ('uses_explicit_table', False), ('impedance_factor_real', list((1.0,))), ('impedance_factor_imag', list((1.0,))))))
    loadtx1.vector_group_number = 1
    loadtx1.active_prof.default_value = True
    loadtx1.rate_prof.default_value = 50.0
    loadtx1.contingency_factor_prof.default_value = 1.0
    loadtx1.protection_rating_factor_prof.default_value = 1.4
    loadtx1.Cost_prof.default_value = 100.0
    loadtx1.temp_oper_prof.default_value = 20.0
    loadtx1.tap_module_prof.default_value = 1.0
    loadtx1.tap_module_control_mode_prof.default_value = enums.TapModuleControl.fixed
    loadtx1.vset_prof.default_value = 1.0
    loadtx1.Qset_prof.default_value = 0.0
    loadtx1.tap_phase_prof.default_value = 0.0
    loadtx1.tap_phase_control_mode_prof.default_value = enums.TapPhaseControl.fixed
    loadtx1.Pset_prof.default_value = 0.0
    # Line(6)
    line_6.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 149.49039146889672, 0.0, 0.0)), list((0.0, 0.0, 149.49039146889672, 0.0)), list((0.0, 0.0, 0.0, 149.49039146889672))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -170.6731208529298, 0.0, 0.0)), list((0.0, 0.0, -170.6731208529298, 0.0)), list((0.0, 0.0, 0.0, -170.6731208529298))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_6.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 114952.13928, 0.0, 0.0)), list((0.0, 0.0, 114952.13928, 0.0)), list((0.0, 0.0, 0.0, 114952.13928))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_6.active_prof.default_value = True
    line_6.rate_prof.default_value = 9999.0
    line_6.contingency_factor_prof.default_value = 1.0
    line_6.protection_rating_factor_prof.default_value = 1.4
    line_6.Cost_prof.default_value = 100.0
    line_6.temp_oper_prof.default_value = 20.0
    # Line(1)
    line_1.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 1.0962935695685008, -0.39081710692888655, -0.39081710692888644)), list((0.0, -0.39081710692888655, 1.0962935695685012, -0.3908171069288867)), list((0.0, -0.3908171069288865, -0.3908171069288867, 1.096293569568501))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -4.303742050329612, 1.3139866389485095, 1.3139866389485095)), list((0.0, 1.31398663894851, -4.303742050329613, 1.3139866389485104)), list((0.0, 1.3139866389485098, 1.3139866389485106, -4.303742050329613))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_1.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 2.0546525723980325, -0.2527114685253326, -0.2527114685253326)), list((0.0, -0.2527114685253326, 2.0546525723980325, -0.2527114685253326)), list((0.0, -0.2527114685253326, -0.2527114685253326, 2.0546525723980325))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 21066.628465423124, -3989.437493302424, -3989.437493302424)), list((0.0, -3989.437493302424, 21066.628465423124, -3989.437493302424)), list((0.0, -3989.437493302424, -3989.437493302424, 21066.628465423124))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_1.active_prof.default_value = True
    line_1.rate_prof.default_value = 9999.0
    line_1.contingency_factor_prof.default_value = 1.0
    line_1.protection_rating_factor_prof.default_value = 1.4
    line_1.Cost_prof.default_value = 100.0
    line_1.temp_oper_prof.default_value = 20.0
    # Line(2)
    line_2.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.7308610790711761, -0.26054457840225054, -0.26054457840225054)), list((0.0, -0.2605445784022506, 0.730861079071176, -0.26054457840225054)), list((0.0, -0.26054457840225054, -0.26054457840225054, 0.7308610790711761))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -2.8720915069359627, 0.8765452578870317, 0.8765452578870317)), list((0.0, 0.876545257887032, -2.8720915069359627, 0.876545257887032)), list((0.0, 0.8765452578870317, 0.876545257887032, -2.8720915069359627))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_2.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 6.943166311172149, -0.8523139075766842, -0.8523139075766842)), list((0.0, -0.8523139075766842, 6.943166311172149, -0.8523139075766842)), list((0.0, -0.8523139075766842, -0.8523139075766842, 6.943166311172149))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 31615.98901471426, -5984.447845635966, -5984.447845635966)), list((0.0, -5984.447845635966, 31615.98901471426, -5984.447845635966)), list((0.0, -5984.447845635966, -5984.447845635966, 31615.98901471426))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_2.active_prof.default_value = True
    line_2.rate_prof.default_value = 9999.0
    line_2.contingency_factor_prof.default_value = 1.0
    line_2.protection_rating_factor_prof.default_value = 1.4
    line_2.Cost_prof.default_value = 100.0
    line_2.temp_oper_prof.default_value = 20.0
    # Line(3)
    line_3.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 1.0962935695685008, -0.39081710692888655, -0.39081710692888644)), list((0.0, -0.39081710692888655, 1.0962935695685012, -0.3908171069288867)), list((0.0, -0.3908171069288865, -0.3908171069288867, 1.096293569568501))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -4.303742050329612, 1.3139866389485095, 1.3139866389485095)), list((0.0, 1.31398663894851, -4.303742050329613, 1.3139866389485104)), list((0.0, 1.3139866389485098, 1.3139866389485106, -4.303742050329613))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_3.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 2.0546525723980325, -0.2527114685253326, -0.2527114685253326)), list((0.0, -0.2527114685253326, 2.0546525723980325, -0.2527114685253326)), list((0.0, -0.2527114685253326, -0.2527114685253326, 2.0546525723980325))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 21066.628465423124, -3989.437493302424, -3989.437493302424)), list((0.0, -3989.437493302424, 21066.628465423124, -3989.437493302424)), list((0.0, -3989.437493302424, -3989.437493302424, 21066.628465423124))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_3.active_prof.default_value = True
    line_3.rate_prof.default_value = 9999.0
    line_3.contingency_factor_prof.default_value = 1.0
    line_3.protection_rating_factor_prof.default_value = 1.4
    line_3.Cost_prof.default_value = 100.0
    line_3.temp_oper_prof.default_value = 20.0
    # Line(4)
    line_4.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.5481431767315051, -0.19540811205978958, -0.1954081120597897)), list((0.0, -0.19540811205978964, 0.5481431767315051, -0.1954081120597897)), list((0.0, -0.19540811205978975, -0.1954081120597897, 0.5481431767315054))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -2.1571505305229204, 0.6579909098228004, 0.6579909098228004)), list((0.0, 0.6579909098228005, -2.157150530522921, 0.6579909098228005)), list((0.0, 0.6579909098228005, 0.6579909098228005, -2.157150530522921))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_4.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 16.48686355468003, -2.0183300835585753, -2.0183300835585753)), list((0.0, -2.0183300835585753, 16.48686355468003, -2.0183300835585753)), list((0.0, -2.0183300835585753, -2.0183300835585753, 16.48686355468003))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 42184.649897878175, -7979.798887483238, -7979.798887483238)), list((0.0, -7979.798887483238, 42184.649897878175, -7979.798887483238)), list((0.0, -7979.798887483238, -7979.798887483238, 42184.649897878175))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_4.active_prof.default_value = True
    line_4.rate_prof.default_value = 9999.0
    line_4.contingency_factor_prof.default_value = 1.0
    line_4.protection_rating_factor_prof.default_value = 1.4
    line_4.Cost_prof.default_value = 100.0
    line_4.temp_oper_prof.default_value = 20.0
    # Line(5)
    line_5.reducible = True
    line_5.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_5.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0)), list((0.0, 0.0, 0.0, 0.0))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line_5.active_prof.default_value = True
    line_5.rate_prof.default_value = 9999.0
    line_5.contingency_factor_prof.default_value = 1.0
    line_5.protection_rating_factor_prof.default_value = 1.4
    line_5.Cost_prof.default_value = 100.0
    line_5.temp_oper_prof.default_value = 20.0
    # Line
    line.ys.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 1.0962935695685008, -0.39081710692888655, -0.39081710692888644)), list((0.0, -0.39081710692888655, 1.0962935695685012, -0.3908171069288867)), list((0.0, -0.3908171069288865, -0.3908171069288867, 1.096293569568501))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, -4.303742050329612, 1.3139866389485095, 1.3139866389485095)), list((0.0, 1.31398663894851, -4.303742050329613, 1.3139866389485104)), list((0.0, 1.3139866389485098, 1.3139866389485106, -4.303742050329613))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line.ysh.parse(dict((('size', 4), ('values_r', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 2.0546525723980325, -0.2527114685253326, -0.2527114685253326)), list((0.0, -0.2527114685253326, 2.0546525723980325, -0.2527114685253326)), list((0.0, -0.2527114685253326, -0.2527114685253326, 2.0546525723980325))))), ('values_i', list((list((0.0, 0.0, 0.0, 0.0)), list((0.0, 21066.628465423124, -3989.437493302424, -3989.437493302424)), list((0.0, -3989.437493302424, 21066.628465423124, -3989.437493302424)), list((0.0, -3989.437493302424, -3989.437493302424, 21066.628465423124))))), ('phase_n', False), ('phase_a', True), ('phase_b', True), ('phase_c', True))))
    line.active_prof.default_value = True
    line.rate_prof.default_value = 9999.0
    line.contingency_factor_prof.default_value = 1.0
    line.protection_rating_factor_prof.default_value = 1.4
    line.Cost_prof.default_value = 100.0
    line.temp_oper_prof.default_value = 20.0
    # PWM Converter
    pwm_converter.active_prof.default_value = True
    pwm_converter.rate_prof.default_value = 75.0
    pwm_converter.contingency_factor_prof.default_value = 1.0
    pwm_converter.protection_rating_factor_prof.default_value = 1.4
    pwm_converter.Cost_prof.default_value = 100.0
    pwm_converter.temp_oper_prof.default_value = 25.0
    pwm_converter.control1_prof.default_value = enums.ConverterControlType.Vm_dc
    pwm_converter.control1_val_prof.default_value = 2.0
    pwm_converter.control1_val_droop_prof.default_value = 0.1
    pwm_converter.control1_droop_val_prof.default_value = 1.0
    pwm_converter.control2_prof.default_value = enums.ConverterControlType.Qac
    pwm_converter.control2_val_prof.default_value = -0.0
    pwm_converter.control2_val_droop_prof.default_value = 0.1
    pwm_converter.control2_droop_val_prof.default_value = 1.0
    pwm_converter.fault_control_prof.default_value = enums.ConverterFaultControlType.Standard
    # AC Voltage Source impedance
    ac_voltage_source_impedance.active_prof.default_value = True
    ac_voltage_source_impedance.rate_prof.default_value = 9999.0
    ac_voltage_source_impedance.contingency_factor_prof.default_value = 1.0
    ac_voltage_source_impedance.protection_rating_factor_prof.default_value = 1.4
    ac_voltage_source_impedance.Cost_prof.default_value = 100.0
    ac_voltage_source_impedance.temp_oper_prof.default_value = 20.0
    # Chopper_neg
    chopper_neg.active_prof.default_value = True
    chopper_neg.rate_prof.default_value = 75.0
    chopper_neg.contingency_factor_prof.default_value = 1.0
    chopper_neg.protection_rating_factor_prof.default_value = 1.4
    chopper_neg.Cost_prof.default_value = 100.0
    chopper_neg.temp_oper_prof.default_value = 20.0
    # Chopper_pos
    chopper_pos.active_prof.default_value = True
    chopper_pos.rate_prof.default_value = 75.0
    chopper_pos.contingency_factor_prof.default_value = 1.0
    chopper_pos.protection_rating_factor_prof.default_value = 1.4
    chopper_pos.Cost_prof.default_value = 100.0
    chopper_pos.temp_oper_prof.default_value = 20.0
    # Series Reactor
    series_reactor.active_prof.default_value = True
    series_reactor.rate_prof.default_value = 75.0
    series_reactor.contingency_factor_prof.default_value = 1.0
    series_reactor.protection_rating_factor_prof.default_value = 1.4
    series_reactor.Cost_prof.default_value = 100.0
    series_reactor.temp_oper_prof.default_value = 20.0
    # Breaker/Switch
    breaker_switch.code = None
    breaker_switch.active_prof.default_value = True
    breaker_switch.rate_prof.default_value = 9999.0
    breaker_switch.contingency_factor_prof.default_value = 1.0
    breaker_switch.protection_rating_factor_prof.default_value = 1.4
    breaker_switch.Cost_prof.default_value = 0.0
    breaker_switch.temp_oper_prof.default_value = 25.0
    # DCn Valve
    dcn_valve.active_prof.default_value = False
    dcn_valve.rate_prof.default_value = 33.749998749999996
    dcn_valve.contingency_factor_prof.default_value = 1.0
    dcn_valve.protection_rating_factor_prof.default_value = 1.4
    dcn_valve.Cost_prof.default_value = 0.0
    dcn_valve.temp_oper_prof.default_value = 25.0
    # DCp Valve
    dcp_valve.active_prof.default_value = False
    dcp_valve.rate_prof.default_value = 33.749998749999996
    dcp_valve.contingency_factor_prof.default_value = 1.0
    dcp_valve.protection_rating_factor_prof.default_value = 1.4
    dcp_valve.Cost_prof.default_value = 0.0
    dcp_valve.temp_oper_prof.default_value = 25.0
    # Cdc
    cdc.active_prof.default_value = False
    cdc.rate_prof.default_value = 74.99999849999999
    cdc.contingency_factor_prof.default_value = 1.0
    cdc.protection_rating_factor_prof.default_value = 1.4
    cdc.Cost_prof.default_value = 0.0
    cdc.temp_oper_prof.default_value = 25.0
    # Topology and equipment type pointers.
    general_load.bus = bus5
    load1.bus = bus7
    filter1.bus = lv
    filter2.bus = lv
    ac_voltage_source.bus = ac_voltage_source_internal
    dc_current_source_two_terminals_terminal_1.bus = dc_1553
    dc_current_source_two_terminals_terminal_2.bus = dc
    v_2_winding_transformer.bus_from = bus3
    v_2_winding_transformer.bus_to = bus5
    v_2_winding_transformer.template = loadtx
    wptx_1560.bus_from = poi
    wptx_1560.bus_to = collectorgrid
    wptx_1560.template = wptx
    wttx_1561.bus_from = mv
    wttx_1561.bus_to = lv
    wttx_1561.template = wttx
    loadtx1.bus_from = bus4
    loadtx1.bus_to = bus7
    loadtx1.template = loadtx
    line_6.bus_from = collectorgrid
    line_6.bus_to = mv
    line_6.template = collectorgrid_dfa74d3dc0384ac58a344748fe55d470
    line_1.bus_from = bus4
    line_1.bus_to = bus3
    line_1.template = transmissionline
    line_2.bus_from = bus2
    line_2.bus_to = bus3
    line_2.template = transmissionline
    line_3.bus_from = bus3
    line_3.bus_to = bus1
    line_3.template = transmissionline
    line_4.bus_from = bus2
    line_4.bus_to = bus1
    line_4.template = transmissionline
    line_5.bus_from = bus3
    line_5.bus_to = fault
    line_5.template = transmissionline
    line.bus_from = bus2
    line.bus_to = bus4
    line.template = transmissionline
    pwm_converter.bus_from = dc
    pwm_converter.bus_to = seriesreactor
    pwm_converter.bus_dc_n = dc_1553
    ac_voltage_source_impedance.bus_from = ac_voltage_source_internal
    ac_voltage_source_impedance.bus_to = bus2
    chopper_neg.bus_from = chopper_bus
    chopper_neg.bus_to = chopperterminal_1
    chopper_pos.bus_from = chopperterminal
    chopper_pos.bus_to = chopper_bus
    series_reactor.bus_from = lv
    series_reactor.bus_to = seriesreactor
    breaker_switch.bus_from = bus1
    breaker_switch.bus_to = poi
    dcn_valve.bus_from = chopperterminal_1
    dcn_valve.bus_to = dc_1553
    dcp_valve.bus_from = dc
    dcp_valve.bus_to = chopperterminal
    cdc.bus_from = dc
    cdc.bus_to = dc_1553
    grid.add_element(bus1)
    grid.add_element(bus2)
    grid.add_element(bus3)
    grid.add_element(bus4)
    grid.add_element(bus5)
    grid.add_element(bus7)
    grid.add_element(chopperterminal_1)
    grid.add_element(chopperterminal)
    grid.add_element(chopper_bus)
    grid.add_element(collectorgrid)
    grid.add_element(dc)
    grid.add_element(dc_1553)
    grid.add_element(lv)
    grid.add_element(mv)
    grid.add_element(poi)
    grid.add_element(seriesreactor)
    grid.add_element(fault)
    grid.add_element(ac_voltage_source_internal)
    grid.add_element(general_load)
    grid.add_element(load1)
    grid.add_element(filter1)
    grid.add_element(filter2)
    grid.add_element(ac_voltage_source)
    grid.add_element(dc_current_source_two_terminals_terminal_1)
    grid.add_element(dc_current_source_two_terminals_terminal_2)
    grid.add_element(transmissionline)
    grid.add_element(collectorgrid_dfa74d3dc0384ac58a344748fe55d470)
    grid.add_element(loadtx)
    grid.add_element(wptx)
    grid.add_element(wttx)
    grid.add_element(v_2_winding_transformer)
    grid.add_element(wptx_1560)
    grid.add_element(wttx_1561)
    grid.add_element(loadtx1)
    grid.add_element(line_6)
    grid.add_element(line_1)
    grid.add_element(line_2)
    grid.add_element(line_3)
    grid.add_element(line_4)
    grid.add_element(line_5)
    grid.add_element(line)
    grid.add_element(pwm_converter)
    grid.add_element(ac_voltage_source_impedance)
    grid.add_element(chopper_neg)
    grid.add_element(chopper_pos)
    grid.add_element(series_reactor)
    grid.add_element(breaker_switch)
    grid.add_element(dcn_valve)
    grid.add_element(dcp_valve)
    grid.add_element(cdc)
    # Install the visible equation models on their physical owners.
    _install_rms_model(grid, bus1, _build_bus1_rms(signals))
    bus1.enable_auto_updates()
    _install_rms_model(grid, bus2, _build_bus2_rms(signals))
    bus2.enable_auto_updates()
    _install_rms_model(grid, bus3, _build_bus3_rms(signals))
    bus3.enable_auto_updates()
    _install_rms_model(grid, bus4, _build_bus4_rms(signals))
    bus4.enable_auto_updates()
    _install_rms_model(grid, bus5, _build_bus5_rms(signals))
    bus5.enable_auto_updates()
    _install_rms_model(grid, bus7, _build_bus7_rms(signals))
    bus7.enable_auto_updates()
    _install_rms_model(grid, chopperterminal_1, _build_chopperterminal_1_rms(signals))
    chopperterminal_1.enable_auto_updates()
    _install_rms_model(grid, chopperterminal, _build_chopperterminal_rms(signals))
    chopperterminal.enable_auto_updates()
    _install_rms_model(grid, chopper_bus, _build_chopper_bus_rms(signals))
    chopper_bus.enable_auto_updates()
    _install_rms_model(grid, collectorgrid, _build_collectorgrid_rms(signals))
    collectorgrid.enable_auto_updates()
    _install_rms_model(grid, dc, _build_dc_rms(signals))
    dc.enable_auto_updates()
    _install_rms_model(grid, dc_1553, _build_dc_rms_4914(signals))
    dc_1553.enable_auto_updates()
    _install_rms_model(grid, lv, _build_lv_rms(signals))
    lv.enable_auto_updates()
    _install_rms_model(grid, mv, _build_mv_rms(signals))
    mv.enable_auto_updates()
    _install_rms_model(grid, poi, _build_poi_rms(signals))
    poi.enable_auto_updates()
    _install_rms_model(grid, seriesreactor, _build_seriesreactor_rms(signals))
    seriesreactor.enable_auto_updates()
    _install_rms_model(grid, fault, _build_fault_rms(signals))
    fault.enable_auto_updates()
    _install_rms_model(grid, ac_voltage_source_internal, _build_ac_voltage_source_internal_rms(signals))
    ac_voltage_source_internal.enable_auto_updates()
    _install_rms_model(grid, general_load, _build_general_load_rms(signals))
    general_load.enable_auto_updates()
    _install_rms_model(grid, load1, _build_load1_rms(signals))
    load1.enable_auto_updates()
    _install_rms_model(grid, filter1, _build_filter1_rms(signals))
    filter1.enable_auto_updates()
    _install_rms_model(grid, filter2, _build_filter2_rms(signals))
    filter2.enable_auto_updates()
    _install_rms_model(grid, ac_voltage_source, _build_ac_voltage_source_rms(signals))
    ac_voltage_source.enable_auto_updates()
    _install_rms_model(grid, dc_current_source_two_terminals_terminal_1, _build_dc_current_source_two_terminals_terminal_1_rms(signals))
    dc_current_source_two_terminals_terminal_1.enable_auto_updates()
    _install_rms_model(grid, dc_current_source_two_terminals_terminal_2, _build_dc_current_source_two_terminals_terminal_2_rms(signals))
    dc_current_source_two_terminals_terminal_2.enable_auto_updates()
    transmissionline.enable_auto_updates()
    collectorgrid_dfa74d3dc0384ac58a344748fe55d470.enable_auto_updates()
    loadtx.enable_auto_updates()
    wptx.enable_auto_updates()
    wttx.enable_auto_updates()
    _install_rms_model(grid, v_2_winding_transformer, _build_v_2_winding_transformer_rms(signals))
    v_2_winding_transformer.enable_auto_updates()
    _install_rms_model(grid, wptx_1560, _build_wptx_rms(signals))
    wptx_1560.enable_auto_updates()
    _install_rms_model(grid, wttx_1561, _build_wttx_rms(signals))
    wttx_1561.enable_auto_updates()
    _install_rms_model(grid, loadtx1, _build_loadtx1_rms(signals))
    loadtx1.enable_auto_updates()
    _install_rms_model(grid, line_6, _build_line_6_rms(signals))
    line_6.enable_auto_updates()
    _install_rms_model(grid, line_1, _build_line_1_rms(signals))
    line_1.enable_auto_updates()
    _install_rms_model(grid, line_2, _build_line_2_rms(signals))
    line_2.enable_auto_updates()
    _install_rms_model(grid, line_3, _build_line_3_rms(signals))
    line_3.enable_auto_updates()
    _install_rms_model(grid, line_4, _build_line_4_rms(signals))
    line_4.enable_auto_updates()
    _install_rms_model(grid, line_5, _build_line_5_rms(signals))
    line_5.enable_auto_updates()
    _install_rms_model(grid, line, _build_line_rms(signals))
    line.enable_auto_updates()
    _install_rms_model(grid, pwm_converter, _build_grid_side_converter(signals))
    pwm_converter.enable_auto_updates()
    _install_rms_model(grid, ac_voltage_source_impedance, _build_ac_voltage_source_impedance_rms(signals))
    ac_voltage_source_impedance.enable_auto_updates()
    _install_rms_model(grid, chopper_neg, _build_chopper_neg_rms(signals))
    chopper_neg.enable_auto_updates()
    _install_rms_model(grid, chopper_pos, _build_chopper_pos_rms(signals))
    chopper_pos.enable_auto_updates()
    _install_rms_model(grid, series_reactor, _build_series_reactor_rms(signals))
    series_reactor.enable_auto_updates()
    _install_rms_model(grid, breaker_switch, _build_breaker_switch_rms(signals))
    breaker_switch.enable_auto_updates()
    _install_rms_model(grid, dcn_valve, _build_dcn_valve_rms(signals))
    dcn_valve.enable_auto_updates()
    _install_rms_model(grid, dcp_valve, _build_dcp_valve_rms(signals))
    dcp_valve.enable_auto_updates()
    _install_rms_model(grid, cdc, _build_cdc_rms(signals))
    cdc.enable_auto_updates()
    return grid


def main() -> None:
    """Construct and export the functional model without reading a source file.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
        default=Path(__file__).resolve().parent / "output" / "T4_RMS_from_python.veragrid")
    arguments: argparse.Namespace = parser.parse_args()
    grid: MultiCircuit = build_t4_grid()
    output: Path = arguments.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    logger: Logger = save_veragrid_circuit(grid, str(output), FileSavingOptions(scn_idx=0))
    if logger.error_count() > 0:
        raise RuntimeError(str(logger))
    else:
        print(f"Saved {output}")
        print("T4 functional blocks: measurements/PLL, plant, outer and inner controls, DC command and chopper.")


if __name__ == "__main__":
    main()
else:
    pass
