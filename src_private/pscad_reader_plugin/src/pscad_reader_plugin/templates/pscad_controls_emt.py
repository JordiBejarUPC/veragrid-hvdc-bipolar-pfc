# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Dict

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block, Expr, Var


def build_pscad_real_pole_block(vf: VarFactory,
                                u_var: Var,
                                gain: float = 1.0,
                                time_const: float = 0.05,
                                y_init: float = 0.0,
                                name: str = "pscad_realpole") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``rlpl11`` (``master:realpole``).

    Transfer function: ``G / (1 + s * T)``.

    :param vf: EMT variable factory.
    :param u_var: Input signal variable.
    :param gain: Steady-state gain ``G``.
    :param time_const: Time constant ``T`` in seconds.
    :param y_init: Initial output value at ``t = 0``.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    y_var: Var = vf.add_var(name=name + "_y")
    dy_var: Var = vf.add_diff_var(name="d_" + name + "_y", base_var=y_var)
    g_par: Var = vf.add_var(name=name + "_G")
    t_par: Var = vf.add_var(name=name + "_T")

    blk.event_dict[g_par] = vf.add_const(float(gain))
    blk.event_dict[t_par] = vf.add_const(max(float(time_const), 1e-6))

    blk.in_vars = [u_var]
    blk.state_vars = [y_var]
    blk.diff_vars = [dy_var]
    blk.state_eqs = [(g_par * u_var - y_var) / t_par]
    blk.out_vars = [y_var]
    blk.init_eqs = {y_var: sym.Const(float(y_init))}
    return blk


def build_pscad_lead_lag_block(vf: VarFactory,
                               u_var: Var,
                               gain: float = 1.0,
                               t_lead: float = 0.1,
                               t_lag: float = 0.02,
                               name: str = "pscad_leadlag") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``ldlg11`` (``master:leadlag``).

    Transfer function: ``G * (1 + s * T1) / (1 + s * T2)``.

    :param vf: EMT variable factory.
    :param u_var: Input signal variable.
    :param gain: Steady-state gain ``G``.
    :param t_lead: Lead time constant ``T1`` in seconds.
    :param t_lag: Lag time constant ``T2`` in seconds.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    x_var: Var = vf.add_var(name=name + "_x")
    dx_var: Var = vf.add_diff_var(name="d_" + name + "_x", base_var=x_var)
    y_var: Var = vf.add_var(name=name + "_y")
    g_par: Var = vf.add_var(name=name + "_G")
    t1_par: Var = vf.add_var(name=name + "_T1")
    t2_par: Var = vf.add_var(name=name + "_T2")

    blk.event_dict[g_par] = vf.add_const(float(gain))
    blk.event_dict[t1_par] = vf.add_const(float(t_lead))
    blk.event_dict[t2_par] = vf.add_const(max(float(t_lag), 1e-6))

    blk.in_vars = [u_var]
    blk.state_vars = [x_var]
    blk.diff_vars = [dx_var]
    blk.state_eqs = [(u_var - x_var) / t2_par]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [
        y_var - g_par * (x_var + (t1_par / t2_par) * (u_var - x_var))
    ]
    blk.out_vars = [y_var]
    blk.init_eqs = {
        x_var: u_var,
        y_var: g_par * u_var,
    }
    return blk


def build_pscad_integrator_block(vf: VarFactory,
                                 u_var: Var,
                                 time_const: float = 1.0,
                                 y_min: float = -1e6,
                                 y_max: float = 1e6,
                                 y_init: float = 0.0,
                                 name: str = "pscad_integrator") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``int9`` / ``master:integral``.

    Transfer function: ``1 / (s * T)`` with anti-windup output clamping.

    :param vf: EMT variable factory.
    :param u_var: Input signal variable.
    :param time_const: Integration time constant ``T`` in seconds.
    :param y_min: Lower output limit.
    :param y_max: Upper output limit.
    :param y_init: Initial output value.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    x_var: Var = vf.add_var(name=name + "_x")
    dx_var: Var = vf.add_diff_var(name="d_" + name + "_x", base_var=x_var)
    y_var: Var = vf.add_var(name=name + "_y")
    t_par: Var = vf.add_var(name=name + "_T")

    blk.event_dict[t_par] = vf.add_const(max(float(time_const), 1e-6))

    blk.in_vars = [u_var]
    blk.state_vars = [x_var]
    blk.diff_vars = [dx_var]
    blk.state_eqs = [u_var / t_par]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [
        y_var - sym.hard_sat(x_var, float(y_min), float(y_max))
    ]
    blk.out_vars = [y_var]
    blk.init_eqs = {
        x_var: sym.Const(float(y_init)),
        y_var: sym.Const(float(y_init)),
    }
    return blk


def build_pscad_pi_controller_block(vf: VarFactory,
                                    err_var: Var,
                                    kp: float = 1.0,
                                    ti: float = 0.05,
                                    y_min: float = -10.0,
                                    y_max: float = 10.0,
                                    name: str = "pscad_pi_ctlr") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``master:pi_ctlr``.

    Transfer function: ``Kp + 1 / (s * Ti)`` with saturated output.

    :param vf: EMT variable factory.
    :param err_var: Error input variable.
    :param kp: Proportional gain ``Kp``.
    :param ti: Integral time constant ``Ti`` in seconds.
    :param y_min: Minimum output limit.
    :param y_max: Maximum output limit.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    xi_var: Var = vf.add_var(name=name + "_xi")
    dxi_var: Var = vf.add_diff_var(name="d_" + name + "_xi", base_var=xi_var)
    y_var: Var = vf.add_var(name=name + "_y")
    kp_par: Var = vf.add_var(name=name + "_Kp")
    ti_par: Var = vf.add_var(name=name + "_Ti")

    blk.event_dict[kp_par] = vf.add_const(float(kp))
    blk.event_dict[ti_par] = vf.add_const(max(float(ti), 1e-6))

    blk.in_vars = [err_var]
    blk.state_vars = [xi_var]
    blk.diff_vars = [dxi_var]
    blk.state_eqs = [err_var / ti_par]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [
        y_var - sym.hard_sat(kp_par * err_var + xi_var, float(y_min), float(y_max))
    ]
    blk.out_vars = [y_var]
    blk.init_eqs = {
        xi_var: sym.Const(0.0),
        y_var: sym.Const(0.0),
    }
    return blk


def build_pscad_pll_block(vf: VarFactory,
                          v_a: Var,
                          v_b: Var,
                          v_c: Var,
                          kp: float = 50.0,
                          ki: float = 900.0,
                          f_nom: float = 60.0,
                          name: str = "pscad_pll") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``plldbl`` (three-phase SRF-PLL).

    :param vf: EMT variable factory.
    :param v_a: Phase-A voltage.
    :param v_b: Phase-B voltage.
    :param v_c: Phase-C voltage.
    :param kp: PLL proportional gain.
    :param ki: PLL integral gain.
    :param f_nom: Nominal frequency in Hz.
    :param name: Symbolic block name.
    :return: Configured ``Block`` whose ``out_vars`` are ``[theta_pll, omega_pll]``.
    """
    blk: Block = Block(name=name)
    theta_var: Var = vf.add_var(name=name + "_theta")
    dtheta_var: Var = vf.add_diff_var(name="d_" + name + "_theta", base_var=theta_var)
    xi_var: Var = vf.add_var(name=name + "_xi")
    dxi_var: Var = vf.add_diff_var(name="d_" + name + "_xi", base_var=xi_var)
    omega_var: Var = vf.add_var(name=name + "_omega")

    kp_par: Var = vf.add_var(name=name + "_Kp")
    ki_par: Var = vf.add_var(name=name + "_Ki")
    w0_par: Var = vf.add_var(name=name + "_w0")

    omega_0: float = 2.0 * 3.141592653589793 * float(f_nom)
    blk.event_dict[kp_par] = vf.add_const(float(kp))
    blk.event_dict[ki_par] = vf.add_const(float(ki))
    blk.event_dict[w0_par] = vf.add_const(omega_0)

    two_thirds: Expr = sym.Const(2.0 / 3.0)
    shift: Expr = sym.Const(2.0 * 3.141592653589793 / 3.0)
    vq_expr: Expr = -two_thirds * (
        v_a * sym.sin(theta_var)
        + v_b * sym.sin(theta_var - shift)
        + v_c * sym.sin(theta_var + shift)
    )

    blk.in_vars = [v_a, v_b, v_c]
    blk.state_vars = [theta_var, xi_var]
    blk.diff_vars = [dtheta_var, dxi_var]
    blk.state_eqs = [
        omega_var,
        ki_par * vq_expr,
    ]
    blk.algebraic_vars = [omega_var]
    blk.algebraic_eqs = [
        omega_var - (w0_par + kp_par * vq_expr + xi_var)
    ]
    blk.out_vars = [theta_var, omega_var]
    blk.init_eqs = {
        theta_var: sym.Const(0.0),
        xi_var: sym.Const(0.0),
        omega_var: w0_par,
    }
    return blk


def build_pscad_gain_block(vf: VarFactory,
                           u_var: Var,
                           gain: float = 1.0,
                           name: str = "pscad_gain") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``master:gain``.

    :param vf: EMT variable factory.
    :param u_var: Input signal variable.
    :param gain: Constant gain multiplier.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    y_var: Var = vf.add_var(name=name + "_y")
    g_par: Var = vf.add_var(name=name + "_G")
    blk.event_dict[g_par] = vf.add_const(float(gain))
    blk.in_vars = [u_var]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [y_var - g_par * u_var]
    blk.out_vars = [y_var]
    blk.init_eqs = {y_var: g_par * u_var}
    return blk


def build_pscad_sumjct_block(vf: VarFactory,
                             u1_var: Var,
                             u2_var: Var,
                             sign1: float = 1.0,
                             sign2: float = 1.0,
                             name: str = "pscad_sumjct") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``master:sumjct``.

    :param vf: EMT variable factory.
    :param u1_var: First input signal.
    :param u2_var: Second input signal.
    :param sign1: Sign/gain for first input (+1 or -1).
    :param sign2: Sign/gain for second input (+1 or -1).
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    y_var: Var = vf.add_var(name=name + "_y")
    blk.in_vars = [u1_var, u2_var]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [y_var - (sym.Const(float(sign1)) * u1_var + sym.Const(float(sign2)) * u2_var)]
    blk.out_vars = [y_var]
    blk.init_eqs = {y_var: sym.Const(0.0)}
    return blk


def build_pscad_hard_limit_block(vf: VarFactory,
                                 u_var: Var,
                                 y_min: float = -1.0,
                                 y_max: float = 1.0,
                                 name: str = "pscad_hardlimit") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``master:hardlimit``.

    :param vf: EMT variable factory.
    :param u_var: Input signal.
    :param y_min: Lower clamp limit.
    :param y_max: Upper clamp limit.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    y_var: Var = vf.add_var(name=name + "_y")
    blk.in_vars = [u_var]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [y_var - sym.hard_sat(u_var, float(y_min), float(y_max))]
    blk.out_vars = [y_var]
    blk.init_eqs = {y_var: sym.Const(0.0)}
    return blk


def build_pscad_diff_pole_block(vf: VarFactory,
                                u_var: Var,
                                gain: float = 1.0,
                                time_const: float = 0.05,
                                name: str = "pscad_diffpole") -> Block:
    """
    Build a VeraGrid symbolic block matching PSCAD ``dfpl11`` (washout / differential pole).

    Transfer function: ``s * G * T / (1 + s * T)``.

    :param vf: EMT variable factory.
    :param u_var: Input signal.
    :param gain: Gain ``G``.
    :param time_const: Washout time constant ``T`` in seconds.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    x_var: Var = vf.add_var(name=name + "_x")
    dx_var: Var = vf.add_diff_var(name="d_" + name + "_x", base_var=x_var)
    y_var: Var = vf.add_var(name=name + "_y")
    g_par: Var = vf.add_var(name=name + "_G")
    t_par: Var = vf.add_var(name=name + "_T")

    blk.event_dict[g_par] = vf.add_const(float(gain))
    blk.event_dict[t_par] = vf.add_const(max(float(time_const), 1e-6))

    blk.in_vars = [u_var]
    blk.state_vars = [x_var]
    blk.diff_vars = [dx_var]
    blk.state_eqs = [(u_var - x_var) / t_par]
    blk.algebraic_vars = [y_var]
    blk.algebraic_eqs = [y_var - g_par * (u_var - x_var)]
    blk.out_vars = [y_var]
    blk.init_eqs = {
        x_var: u_var,
        y_var: sym.Const(0.0),
    }
    return blk
