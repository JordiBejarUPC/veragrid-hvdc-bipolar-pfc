# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from pscad_reader_plugin.templates.pscad_sources_emt import _abc_external_mapping
from VeraGridEngine.Templates.template_types import TemplateDefinition, TemplateProp
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block, Expr, Var
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class PscadPeSwitchEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``peswitch`` (power-electronic switch / valve).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD power-electronic switch EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="r_on_pu", units="pu", descr="On-state resistance.", tpe=float, value=0.001),
                TemplateProp(name="r_off_pu", units="pu", descr="Off-state resistance.", tpe=float, value=1e6),
                TemplateProp(name="gate_init", units="", descr="Initial gate command (0 or 1).", tpe=float, value=1.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_peswitch_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``peswitch``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_peswitch_emt_template(
            vf=self.vf,
            r_on_pu=float(self.get_value("r_on_pu")),
            r_off_pu=float(self.get_value("r_off_pu")),
            gate_init=float(self.get_value("gate_init")),
            name=str(self.get_value("name")),
        )


def get_pscad_peswitch_emt_template(vf: VarFactory,
                                    r_on_pu: float = 0.001,
                                    r_off_pu: float = 1e6,
                                    gate_init: float = 1.0,
                                    name: str = "pscad_peswitch_emt") -> EmtModelTemplate:
    """
    Build a smooth switched-conductance EMT valve model matching PSCAD ``peswitch``.

    :param vf: EMT variable factory.
    :param r_on_pu: On-state resistance in pu.
    :param r_off_pu: Off-state resistance in pu.
    :param gate_init: Initial gate signal in ``[0, 1]``.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.SwitchDevice
    templ.name = name
    templ.block.name = name

    vf_a: Var = vf.add_var(name="vf_A", reference=VarPowerFlowReferenceType.vf_A)
    vt_a: Var = vf.add_var(name="vt_A", reference=VarPowerFlowReferenceType.vt_A)
    if_a: Var = vf.add_var(name="if_A", reference=VarPowerFlowReferenceType.if_A)
    it_a: Var = vf.add_var(name="it_A", reference=VarPowerFlowReferenceType.it_A)

    gate_par: Var = vf.add_var(name="gate")
    g_on_par: Var = vf.add_var(name="G_on")
    g_off_par: Var = vf.add_var(name="G_off")

    templ.block.event_dict[gate_par] = vf.add_const(float(gate_init))
    templ.block.event_dict[g_on_par] = vf.add_const(1.0 / max(float(r_on_pu), 1e-6))
    templ.block.event_dict[g_off_par] = vf.add_const(1.0 / max(float(r_off_pu), 1.0))

    g_eff: Expr = g_off_par + sym.hard_sat(gate_par, 0.0, 1.0) * (g_on_par - g_off_par)
    i_branch: Expr = g_eff * (vf_a - vt_a)

    templ.block.in_vars = [vf_a, vt_a]
    templ.block.algebraic_vars = [if_a, it_a]
    templ.block.algebraic_eqs = [
        if_a - i_branch,
        it_a + i_branch,
    ]
    templ.block.out_vars = [if_a, it_a]
    templ.block.external_mapping = {
        VarPowerFlowReferenceType.vf_A: vf_a,
        VarPowerFlowReferenceType.vt_A: vt_a,
        VarPowerFlowReferenceType.if_A: if_a,
        VarPowerFlowReferenceType.it_A: it_a,
    }
    templ.block.init_eqs = {
        if_a: sym.Const(0.0),
        it_a: sym.Const(0.0),
    }
    return templ


class PscadSixPulseBridgeEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``g6p200`` (six-pulse thyristor/HVDC Graetz bridge).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD 6-pulse bridge EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="alpha_deg", units="deg", descr="Firing delay angle alpha.", tpe=float, value=15.0),
                TemplateProp(name="xc_pu", units="pu", descr="Commutating reactance Xc.", tpe=float, value=0.1),
                TemplateProp(name="p_ref_pu", units="pu", descr="DC power transfer setpoint.", tpe=float, value=0.5),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal AC frequency.", tpe=float, value=60.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_g6p200_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``g6p200``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_six_pulse_bridge_emt_template(
            vf=self.vf,
            alpha_deg=float(self.get_value("alpha_deg")),
            xc_pu=float(self.get_value("xc_pu")),
            p_ref_pu=float(self.get_value("p_ref_pu")),
            freq_hz=float(self.get_value("freq_hz")),
            name=str(self.get_value("name")),
        )


def get_pscad_six_pulse_bridge_emt_template(vf: VarFactory,
                                            alpha_deg: float = 15.0,
                                            xc_pu: float = 0.1,
                                            p_ref_pu: float = 0.5,
                                            freq_hz: float = 60.0,
                                            name: str = "pscad_g6p200_emt") -> EmtModelTemplate:
    """
    Build an averaged 6-pulse Graetz bridge EMT model matching PSCAD ``g6p200``.

    :param vf: EMT variable factory.
    :param alpha_deg: Firing angle in degrees.
    :param xc_pu: Commutating reactance in pu.
    :param p_ref_pu: Active power setpoint in pu.
    :param freq_hz: Nominal AC frequency in Hz.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.VscDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    theta: Var = vf.add_var(name="theta")
    dtheta: Var = vf.add_diff_var(name="d_theta", base_var=theta)
    v_dc: Var = vf.add_var(name="v_dc")
    i_dc: Var = vf.add_var(name="i_dc")
    di_dc: Var = vf.add_diff_var(name="d_i_dc", base_var=i_dc)

    w0_par: Var = vf.add_var(name="w0")
    alpha_par: Var = vf.add_var(name="alpha_rad")
    xc_par: Var = vf.add_var(name="Xc")
    p_par: Var = vf.add_var(name="P_ref")
    ldc_par: Var = vf.add_var(name="L_dc")

    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[alpha_par] = vf.add_const(math.radians(float(alpha_deg)))
    templ.block.event_dict[xc_par] = vf.add_const(max(float(xc_pu), 1e-4))
    templ.block.event_dict[p_par] = vf.add_const(float(p_ref_pu))
    templ.block.event_dict[ldc_par] = vf.add_const(0.05)

    v_mag: Expr = sym.sqrt(sym.Const(2.0 / 3.0) * (v_a * v_a + v_b * v_b + v_c * v_c) + sym.Const(1e-9))
    vdio: Expr = sym.Const(1.35) * v_mag
    vdc_bridge: Expr = vdio * sym.cos(alpha_par) - (sym.Const(3.0 / math.pi) * xc_par) * i_dc
    i_ac_mag: Expr = sym.Const(math.sqrt(6.0) / math.pi) * i_dc
    shift: Expr = sym.Const(2.0 * math.pi / 3.0)

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta, i_dc]
    templ.block.diff_vars = [dtheta, di_dc]
    templ.block.state_eqs = [
        w0_par,
        (vdc_bridge - v_dc) / ldc_par,
    ]
    templ.block.algebraic_vars = [v_dc, i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        v_dc * i_dc - p_par,
        i_a + i_ac_mag * sym.cos(theta - alpha_par),
        i_b + i_ac_mag * sym.cos(theta - alpha_par - shift),
        i_c + i_ac_mag * sym.cos(theta - alpha_par + shift),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta: sym.Const(0.0),
        i_dc: sym.Const(0.5),
        v_dc: sym.Const(1.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadMmcEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``mmc`` (averaged Modular Multilevel Converter).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD MMC EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="p_ref_pu", units="pu", descr="Active power reference.", tpe=float, value=0.5),
                TemplateProp(name="q_ref_pu", units="pu", descr="Reactive power reference.", tpe=float, value=0.0),
                TemplateProp(name="c_sm_pu", units="pu", descr="Equivalent submodule capacitance energy time constant.", tpe=float, value=0.04),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_mmc_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``mmc``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_mmc_emt_template(
            vf=self.vf,
            p_ref_pu=float(self.get_value("p_ref_pu")),
            q_ref_pu=float(self.get_value("q_ref_pu")),
            c_sm_pu=float(self.get_value("c_sm_pu")),
            freq_hz=float(self.get_value("freq_hz")),
            name=str(self.get_value("name")),
        )


def get_pscad_mmc_emt_template(vf: VarFactory,
                               p_ref_pu: float = 0.5,
                               q_ref_pu: float = 0.0,
                               c_sm_pu: float = 0.04,
                               freq_hz: float = 60.0,
                               name: str = "pscad_mmc_emt") -> EmtModelTemplate:
    """
    Build an averaged-arm MMC EMT model matching PSCAD ``mmc``.

    :param vf: EMT variable factory.
    :param p_ref_pu: Active power setpoint in pu.
    :param q_ref_pu: Reactive power setpoint in pu.
    :param c_sm_pu: Equivalent arm energy storage time constant in seconds.
    :param freq_hz: Nominal AC frequency in Hz.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.VscDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    theta: Var = vf.add_var(name="theta")
    v_dc: Var = vf.add_var(name="v_dc")
    dtheta: Var = vf.add_diff_var(name="d_theta", base_var=theta)
    dv_dc: Var = vf.add_diff_var(name="d_v_dc", base_var=v_dc)

    w0_par: Var = vf.add_var(name="w0")
    p_par: Var = vf.add_var(name="P_ref")
    q_par: Var = vf.add_var(name="Q_ref")
    c_par: Var = vf.add_var(name="C_eq")

    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[p_par] = vf.add_const(float(p_ref_pu))
    templ.block.event_dict[q_par] = vf.add_const(float(q_ref_pu))
    templ.block.event_dict[c_par] = vf.add_const(max(float(c_sm_pu), 1e-4))

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    v_mag: Expr = sym.sqrt(sym.Const(2.0 / 3.0) * (v_a * v_a + v_b * v_b + v_c * v_c) + sym.Const(1e-9))
    id_cmd: Expr = p_par / v_mag
    iq_cmd: Expr = -q_par / v_mag
    p_ac: Expr = v_a * i_a + v_b * i_b + v_c * i_c

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta, v_dc]
    templ.block.diff_vars = [dtheta, dv_dc]
    templ.block.state_eqs = [
        w0_par,
        (p_par - p_ac) / (c_par * sym.max(v_dc, sym.Const(0.1))),
    ]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a - (id_cmd * sym.cos(theta) - iq_cmd * sym.sin(theta)),
        i_b - (id_cmd * sym.cos(theta - shift) - iq_cmd * sym.sin(theta - shift)),
        i_c - (id_cmd * sym.cos(theta + shift) - iq_cmd * sym.sin(theta + shift)),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta: sym.Const(0.0),
        v_dc: sym.Const(1.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadSvcEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``svc400`` (Static Var Compensator).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD SVC EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="v_ref_pu", units="pu", descr="Reference bus voltage.", tpe=float, value=1.0),
                TemplateProp(name="k_gain", units="pu", descr="Voltage regulator gain.", tpe=float, value=50.0),
                TemplateProp(name="t_reg_s", units="s", descr="Regulator time constant.", tpe=float, value=0.05),
                TemplateProp(name="b_max_pu", units="pu", descr="Maximum capacitive susceptance.", tpe=float, value=1.0),
                TemplateProp(name="b_min_pu", units="pu", descr="Minimum inductive susceptance.", tpe=float, value=-1.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_svc400_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``svc400``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_svc_emt_template(
            vf=self.vf,
            v_ref_pu=float(self.get_value("v_ref_pu")),
            k_gain=float(self.get_value("k_gain")),
            t_reg_s=float(self.get_value("t_reg_s")),
            b_max_pu=float(self.get_value("b_max_pu")),
            b_min_pu=float(self.get_value("b_min_pu")),
            name=str(self.get_value("name")),
        )


def get_pscad_svc_emt_template(vf: VarFactory,
                               v_ref_pu: float = 1.0,
                               k_gain: float = 50.0,
                               t_reg_s: float = 0.05,
                               b_max_pu: float = 1.0,
                               b_min_pu: float = -1.0,
                               name: str = "pscad_svc400_emt") -> EmtModelTemplate:
    """
    Build a dynamic-susceptance SVC EMT model matching PSCAD ``svc400``.

    :param vf: EMT variable factory.
    :param v_ref_pu: Reference voltage in pu.
    :param k_gain: Proportional-integral regulator gain.
    :param t_reg_s: Regulator time constant in seconds.
    :param b_max_pu: Maximum capacitive susceptance in pu.
    :param b_min_pu: Minimum inductive susceptance in pu.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.ShuntDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    b_state: Var = vf.add_var(name="B_svc")
    db_state: Var = vf.add_diff_var(name="d_B_svc", base_var=b_state)

    vref_par: Var = vf.add_var(name="V_ref")
    k_par: Var = vf.add_var(name="K_svc")
    t_par: Var = vf.add_var(name="T_svc")

    templ.block.event_dict[vref_par] = vf.add_const(float(v_ref_pu))
    templ.block.event_dict[k_par] = vf.add_const(float(k_gain))
    templ.block.event_dict[t_par] = vf.add_const(max(float(t_reg_s), 1e-4))

    v_mag: Expr = sym.sqrt(sym.Const(2.0 / 3.0) * (v_a * v_a + v_b * v_b + v_c * v_c) + sym.Const(1e-9))
    b_sat: Expr = sym.hard_sat(b_state, float(b_min_pu), float(b_max_pu))

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [b_state]
    templ.block.diff_vars = [db_state]
    templ.block.state_eqs = [(k_par * (vref_par - v_mag) - b_state) / t_par]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a - b_sat * v_a,
        i_b - b_sat * v_b,
        i_c - b_sat * v_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        b_state: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


def build_pscad_pwm_block(vf: VarFactory,
                          m_ref: Var,
                          v_dc: Var,
                          name: str = "pscad_pwm") -> Block:
    """
    Build an averaged PWM modulator block matching PSCAD ``pwm`` / ``svm``.

    :param vf: EMT variable factory.
    :param m_ref: Modulation index reference.
    :param v_dc: DC-link voltage.
    :param name: Symbolic block name.
    :return: Configured ``Block``.
    """
    blk: Block = Block(name=name)
    v_ac_out: Var = vf.add_var(name=name + "_v_ac")
    m_sat: Expr = sym.hard_sat(m_ref, -1.0, 1.0)
    blk.in_vars = [m_ref, v_dc]
    blk.algebraic_vars = [v_ac_out]
    blk.algebraic_eqs = [v_ac_out - sym.Const(0.5) * m_sat * v_dc]
    blk.out_vars = [v_ac_out]
    blk.init_eqs = {v_ac_out: sym.Const(0.0)}
    return blk
