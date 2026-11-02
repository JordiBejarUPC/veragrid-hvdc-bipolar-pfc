"""Shared symbolic helpers for the Grid-for-Loads RMS device models."""

import math

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym


def connect_signal(vfactory: VarFactory, target: Var, source: Var, shared_name: str) -> None:
    """Connect two child ports and persist their semantic editor label.

    :param vfactory: Shared symbolic variable factory.
    :param target: Receiving input variable.
    :param source: Driving output variable.
    :param shared_name: Stable semantic connection label.
    :return: None.
    """
    if source.shared_ref is None or source.shared_ref.name != shared_name:
        vfactory.add_shared_ref_to_var(source, shared_name)
    else:
        pass
    if target.shared_ref is None or target.shared_ref.name != shared_name:
        vfactory.add_shared_ref_to_var(target, shared_name)
    else:
        pass
    vfactory.add_connection(var_to_subs=target, incoming_var=source)


def build_rms_pll(vfactory: VarFactory, name: str, symbol_prefix: str) -> Block:
    """Build the RMS-envelope form of the EMT SRF PLL.

    The state angle is expressed relative to the synchronous reference. Its
    derivative is therefore ``omega - omega_base``; all PLL gains, signs and
    voltage-peak scaling are identical to the EMT implementation.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: RMS PLL block.
    """
    # Keep GUI block labels descriptive without propagating those long labels
    # into every equation rendered by the dynamic model editor.
    voltage_magnitude: Var = vfactory.add_var(f"{symbol_prefix}_vm")
    voltage_angle: Var = vfactory.add_var(f"{symbol_prefix}_va")
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    xi: Var = vfactory.add_var(f"{symbol_prefix}_xi")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_vq")
    omega_base: Var = vfactory.add_var(f"{symbol_prefix}_wb")
    kp_pll: Var = vfactory.add_var(f"{symbol_prefix}_kp")
    ki_pll: Var = vfactory.add_var(f"{symbol_prefix}_ki")
    voltage_peak: Expr = vfactory.add_const(math.sqrt(2.0)) * voltage_magnitude
    # The demo uses the conventional d-axis voltage alignment: vd is the
    # in-phase component and vq is the quadrature component driven to zero.
    voltage_q_expression: Expr = voltage_peak * sym.sin(theta - voltage_angle)
    pll_error: Expr = -voltage_q
    omega_expression: Expr = omega_base + kp_pll * pll_error + xi
    return Block(
        name=name,
        state_vars=list([theta, xi]),
        state_eqs=list([omega - omega_base, ki_pll * pll_error]),
        algebraic_vars=list([voltage_q, omega]),
        algebraic_eqs=list([voltage_q - voltage_q_expression, omega - omega_expression]),
        in_vars=list([voltage_magnitude, voltage_angle]),
        out_vars=list([theta, omega]),
        init_eqs=dict({theta: voltage_angle, xi: vfactory.add_const(0.0),
                        voltage_q: vfactory.add_const(0.0), omega: omega_base}),
        event_dict=dict({
            omega_base: vfactory.add_const(2.0 * math.pi * 50.0),
            kp_pll: vfactory.add_const(4.0 * 0.707 * 0.707 / (0.01 * math.sqrt(2.0))),
            ki_pll: vfactory.add_const(4.0 * 0.707 * 0.707 / (0.01 * 0.01 * math.sqrt(2.0))),
        }),
    )
