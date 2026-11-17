# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Attach native integrated transformer voltage timers to RMS tap equations."""

import math
from enum import Enum

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Branches.transformer import Transformer2W
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_import_metadata import assign_import_template
from VeraGridEngine.IO.dgs.dgs_objects import ElmTr2, TypTr2
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var, heaviside
from VeraGridEngine.Utils.procedural_logic import DelayedStepControlLogic
from VeraGridEngine.enumerations import ParamPowerFlowReferenceType, VarPowerFlowReferenceType


class DgsTransformerRmsControlMode(Enum):
    """Integrated control modes with native trajectory evidence."""

    Voltage = 'V'


def install_dgs_transformer_controllers(circuit: MultiCircuit, source: DgsCircuit, logger: Logger) -> None:
    """Install enabled native controllers after physical branch preparation.

    :param circuit: Imported electrical circuit with connected RMS shells.
    :param source: Native equipment and type records.
    :param logger: Diagnostics for unsupported or incomplete source controls.
    :return: None.
    """
    element: ElmTr2
    for element in source.elmtr2s:
        if element.iIntTapCtrl != 0 and element.outserv == 0:
            control_mode: DgsTransformerRmsControlMode | None
            try:
                control_mode = DgsTransformerRmsControlMode(element.imldc)
            except ValueError:
                control_mode = None
            host: Transformer2W | None = next((device for device in circuit.transformers2w
                                               if device.idtag == str(element.ID)), None)
            transformer_type: TypTr2 | None = next((record for record in source.typtr2s
                                                    if record.ID == element.typ_id), None)
            if host is None or transformer_type is None:
                logger.add_error('Integrated transformer RMS controller has no exact host/type', device=element.loc_name)
            elif control_mode is None:
                logger.add_error('Integrated transformer RMS control mode is unsupported',
                                 device=element.loc_name, value=element.imldc)
            elif not math.isfinite(element.Tctrl) or element.Tctrl <= 0.0:
                logger.add_error('Integrated transformer RMS controller requires positive Tctrl', device=element.loc_name)
            elif element.uset_mode != 0 or transformer_type.itapch == 0:
                logger.add_error('Integrated transformer RMS controller requires an explicit voltage band and tap table',
                                 device=element.loc_name)
            else:
                install_transformer_voltage_controller(circuit, element, transformer_type, host, logger)
        else:
            pass


def install_transformer_voltage_controller(circuit: MultiCircuit, element: ElmTr2,
                                         transformer_type: TypTr2, host: Transformer2W,
                                         logger: Logger) -> None:
    """Drive the existing physical tap magnitude with a bounded delayed counter.

    :param circuit: Imported circuit owning canonical bus variables.
    :param element: Native controller settings and initial tap position.
    :param transformer_type: Native side, range and neutral position.
    :param host: Physical transformer receiving its own controller template.
    :param logger: Diagnostics for unresolved voltage or tap interfaces.
    :return: None.
    """
    measured_bus: Bus | None
    if element.i_rem != 0:
        measured_bus = next((bus for bus in circuit.buses if bus.idtag == element.p_rem), None)
    else:
        measured_bus = host.bus_to if element.iMeasLoc == 0 else host.bus_from
    if measured_bus is None or host.rms_template is None:
        logger.add_error('Integrated transformer controlled terminal/model is unresolved', device=element.loc_name)
        return
    else:
        pass
    template: RmsModelTemplate = RmsModelTemplate(name=f'DGS transformer voltage controller {element.ID}')
    template.tpe = host.device_type
    block: Block = host.rms_template.block.copy()
    template.block = block
    tap_owner: Block = next((child for child in block.get_all_blocks()
                             if ParamPowerFlowReferenceType.tap_module in child.api_obj_mapping), block)
    tap: Var | None = tap_owner.api_obj_mapping.get(ParamPowerFlowReferenceType.tap_module, None)
    positions: int = host.tap_changer.total_positions
    if tap is None or positions < 2:
        logger.add_error('Integrated transformer RMS model has no controllable tap magnitude', device=element.loc_name)
        return
    else:
        pass
    measured: Var = circuit.var_factory.add_var('Controlled voltage')
    step: Var = circuit.var_factory.add_var('Tap position index')
    lower: Var = circuit.var_factory.add_var('usp_low')
    upper: Var = circuit.var_factory.add_var('usp_up')
    # Native voltage pickup increments the HV counter and decrements the LV counter.
    orientation: float = 1.0 if transformer_type.tap_side == 0 else -1.0
    orientation *= 1.0 if transformer_type.dutap >= 0.0 else -1.0
    request: Expr = Const(orientation) * (heaviside(lower - measured) - heaviside(measured - upper))
    # Reuse the exact imported table, including LV inversion and signed taps.
    tap_expression: Expr = Const(host.tap_changer.get_tap_module_at(0))
    position: int
    for position in range(1, positions):
        increment: float = (host.tap_changer.get_tap_module_at(position)
                            - host.tap_changer.get_tap_module_at(position - 1))
        tap_expression += Const(increment) * heaviside(step - Const(position - 0.5))
    tap_owner.parameters.pop(tap, None)
    tap_owner.api_obj_mapping.pop(ParamPowerFlowReferenceType.tap_module, None)
    if transformer_type.tap_side == 1:
        # The native series impedance is referred to the tapped LV winding.
        # Moving that winding changes Z by the squared winding ratio; the
        # from-side tap representation therefore scales admittance by m².
        conductance: Var | None = tap_owner.api_obj_mapping.get(ParamPowerFlowReferenceType.g, None)
        susceptance: Var | None = tap_owner.api_obj_mapping.get(ParamPowerFlowReferenceType.b, None)
        if conductance is not None and susceptance is not None:
            substitutions: dict[Var, Expr] = dict(((conductance, conductance * tap ** 2),
                                                  (susceptance, susceptance * tap ** 2)))
            tap_owner.algebraic_eqs = list(equation.subs(substitutions) for equation in tap_owner.algebraic_eqs)
        else:
            pass
    else:
        pass
    tap_owner.algebraic_vars.append(tap)
    tap_owner.algebraic_eqs.append(tap - tap_expression)
    tap_owner.init_eqs[tap] = tap_expression
    block.in_vars.append(measured)
    block.event_dict[lower] = Const(min(element.usp_low, element.usp_up))
    block.event_dict[upper] = Const(max(element.usp_low, element.usp_up))
    block.mode_dict[step] = Const(float(host.tap_changer.tap_position))
    block.procedural_logic.append(DelayedStepControlLogic(
        output_var_name=step.name, direction_expr=request, step_delay=element.Tctrl,
        maximum_step=positions - 1, output_var_uid=step.uid, name='Native transformer voltage controller'))
    assign_import_template(host, template)
    circuit.add_rms_model(template)
    # Template assignment creates private variables; reconnect only its inputs
    # to the canonical buses after cloning, as branch preparation already did.
    target: Var | None
    incoming: Var | None
    bus: Bus
    reference: VarPowerFlowReferenceType
    bus_reference: VarPowerFlowReferenceType
    for reference, bus, bus_reference in (
            (VarPowerFlowReferenceType.Vmf, host.bus_from, VarPowerFlowReferenceType.Vm),
            (VarPowerFlowReferenceType.Vaf, host.bus_from, VarPowerFlowReferenceType.Va),
            (VarPowerFlowReferenceType.Vmt, host.bus_to, VarPowerFlowReferenceType.Vm),
            (VarPowerFlowReferenceType.Vat, host.bus_to, VarPowerFlowReferenceType.Va)):
        target = host.rms_model.external_mapping.get(reference, None)
        incoming = bus.rms_model.external_mapping.get(bus_reference, None)
        if target is not None and incoming is not None:
            host.rms_model.connect(vars_to_subs=list((target,)), incoming_vars=list((incoming,)))
        else:
            logger.add_error('Integrated transformer RMS terminal voltage is unresolved', device=element.loc_name)
    measured_instance: Var = next(variable for variable in host.rms_model.in_vars if variable.name == measured.name)
    host.rms_model.connect(vars_to_subs=list((measured_instance,)), incoming_vars=list((
        measured_bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vm],)))
