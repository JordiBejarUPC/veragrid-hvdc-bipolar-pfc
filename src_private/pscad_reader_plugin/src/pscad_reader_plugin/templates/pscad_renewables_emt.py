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
from VeraGridEngine.Utils.Symbolic.block import Expr, Var
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class PscadBatteryEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``battery`` (``master:battery``).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD battery EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="v_nom_kv", units="kV", descr="Nominal AC line-to-line voltage.", tpe=float, value=0.69),
                TemplateProp(name="p_ref_mw", units="MW", descr="Active power reference.", tpe=float, value=1.0),
                TemplateProp(name="q_ref_mvar", units="MVAr", descr="Reactive power reference.", tpe=float, value=0.0),
                TemplateProp(name="e_cap_mwh", units="MWh", descr="Battery energy capacity.", tpe=float, value=2.0),
                TemplateProp(name="soc_init", units="pu", descr="Initial state of charge (0..1).", tpe=float, value=0.5),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal AC frequency.", tpe=float, value=60.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_battery_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD battery.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_battery_emt_template(
            vf=self.vf,
            v_nom_kv=float(self.get_value("v_nom_kv")),
            p_ref_mw=float(self.get_value("p_ref_mw")),
            q_ref_mvar=float(self.get_value("q_ref_mvar")),
            e_cap_mwh=float(self.get_value("e_cap_mwh")),
            soc_init=float(self.get_value("soc_init")),
            freq_hz=float(self.get_value("freq_hz")),
            name=str(self.get_value("name")),
        )


def get_pscad_battery_emt_template(vf: VarFactory,
                                   v_nom_kv: float = 0.69,
                                   p_ref_mw: float = 1.0,
                                   q_ref_mvar: float = 0.0,
                                   e_cap_mwh: float = 2.0,
                                   soc_init: float = 0.5,
                                   freq_hz: float = 60.0,
                                   name: str = "pscad_battery_emt") -> EmtModelTemplate:
    """
    Build an averaged-converter BESS EMT model matching PSCAD ``battery``.

    :param vf: EMT variable factory.
    :param v_nom_kv: Nominal AC line-to-line RMS voltage in kV.
    :param p_ref_mw: Active power setpoint in MW.
    :param q_ref_mvar: Reactive power setpoint in MVAr.
    :param e_cap_mwh: Energy capacity in MWh.
    :param soc_init: Initial state of charge in pu.
    :param freq_hz: Nominal AC frequency in Hz.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.BatteryDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    soc: Var = vf.add_var(name="soc")
    theta: Var = vf.add_var(name="theta")
    dsoc: Var = vf.add_diff_var(name="d_soc", base_var=soc)
    dtheta: Var = vf.add_diff_var(name="d_theta", base_var=theta)

    w0_par: Var = vf.add_var(name="w0")
    p_par: Var = vf.add_var(name="P_ref")
    q_par: Var = vf.add_var(name="Q_ref")
    e_sec_par: Var = vf.add_var(name="E_cap_MWs")
    v_pk_par: Var = vf.add_var(name="V_pk")

    v_pk: float = max(float(v_nom_kv) * math.sqrt(2.0 / 3.0), 1e-3)
    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[p_par] = vf.add_const(float(p_ref_mw))
    templ.block.event_dict[q_par] = vf.add_const(float(q_ref_mvar))
    templ.block.event_dict[e_sec_par] = vf.add_const(max(float(e_cap_mwh) * 3600.0, 1.0))
    templ.block.event_dict[v_pk_par] = vf.add_const(v_pk)

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    p_inst: Expr = v_a * i_a + v_b * i_b + v_c * i_c
    i_d_cmd: Expr = (sym.Const(2.0 / 3.0) * p_par) / v_pk_par
    i_q_cmd: Expr = -(sym.Const(2.0 / 3.0) * q_par) / v_pk_par

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [soc, theta]
    templ.block.diff_vars = [dsoc, dtheta]
    templ.block.state_eqs = [
        -p_inst / e_sec_par,
        w0_par,
    ]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a - (i_d_cmd * sym.cos(theta) - i_q_cmd * sym.sin(theta)),
        i_b - (i_d_cmd * sym.cos(theta - shift) - i_q_cmd * sym.sin(theta - shift)),
        i_c - (i_d_cmd * sym.cos(theta + shift) - i_q_cmd * sym.sin(theta + shift)),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        soc: sym.Const(float(soc_init)),
        theta: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadPvSourceEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``photovoltaic`` (``master:photovoltaic_source``).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD PV source EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="v_nom_kv", units="kV", descr="Nominal AC line-to-line voltage.", tpe=float, value=0.69),
                TemplateProp(name="p_mpp_mw", units="MW", descr="Maximum power point active power.", tpe=float, value=1.0),
                TemplateProp(name="q_ref_mvar", units="MVAr", descr="Reactive power reference.", tpe=float, value=0.0),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal AC frequency.", tpe=float, value=60.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_pv_source_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD PV source.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_pv_source_emt_template(
            vf=self.vf,
            v_nom_kv=float(self.get_value("v_nom_kv")),
            p_mpp_mw=float(self.get_value("p_mpp_mw")),
            q_ref_mvar=float(self.get_value("q_ref_mvar")),
            freq_hz=float(self.get_value("freq_hz")),
            name=str(self.get_value("name")),
        )


def get_pscad_pv_source_emt_template(vf: VarFactory,
                                     v_nom_kv: float = 0.69,
                                     p_mpp_mw: float = 1.0,
                                     q_ref_mvar: float = 0.0,
                                     freq_hz: float = 60.0,
                                     name: str = "pscad_pv_source_emt") -> EmtModelTemplate:
    """
    Build a three-phase PV inverter EMT model matching PSCAD ``photovoltaic``.

    :param vf: EMT variable factory.
    :param v_nom_kv: Nominal AC line-to-line RMS voltage in kV.
    :param p_mpp_mw: Active power output at MPP in MW.
    :param q_ref_mvar: Reactive power output in MVAr.
    :param freq_hz: Nominal frequency in Hz.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.GeneratorDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    theta: Var = vf.add_var(name="theta_pv")
    dtheta: Var = vf.add_diff_var(name="d_theta_pv", base_var=theta)
    w0_par: Var = vf.add_var(name="w0")
    p_par: Var = vf.add_var(name="P_mpp")
    q_par: Var = vf.add_var(name="Q_ref")
    v_pk_par: Var = vf.add_var(name="V_pk")

    v_pk: float = max(float(v_nom_kv) * math.sqrt(2.0 / 3.0), 1e-3)
    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[p_par] = vf.add_const(float(p_mpp_mw))
    templ.block.event_dict[q_par] = vf.add_const(float(q_ref_mvar))
    templ.block.event_dict[v_pk_par] = vf.add_const(v_pk)

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    i_d_cmd: Expr = (sym.Const(2.0 / 3.0) * p_par) / v_pk_par
    i_q_cmd: Expr = -(sym.Const(2.0 / 3.0) * q_par) / v_pk_par

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta]
    templ.block.diff_vars = [dtheta]
    templ.block.state_eqs = [w0_par]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a - (i_d_cmd * sym.cos(theta) - i_q_cmd * sym.sin(theta)),
        i_b - (i_d_cmd * sym.cos(theta - shift) - i_q_cmd * sym.sin(theta - shift)),
        i_c - (i_d_cmd * sym.cos(theta + shift) - i_q_cmd * sym.sin(theta + shift)),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadWindTurbineEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``windturb`` + ``windgov`` (wind turbine / Type-3/4).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD wind turbine EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="p_ref_pu", units="pu", descr="Active power output setpoint.", tpe=float, value=0.8),
                TemplateProp(name="q_ref_pu", units="pu", descr="Reactive power output setpoint.", tpe=float, value=0.0),
                TemplateProp(name="t_pitch_s", units="s", descr="Pitch/power ramp time constant.", tpe=float, value=0.1),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_wind_turbine_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``windturb``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_wind_turbine_emt_template(
            vf=self.vf,
            p_ref_pu=float(self.get_value("p_ref_pu")),
            q_ref_pu=float(self.get_value("q_ref_pu")),
            t_pitch_s=float(self.get_value("t_pitch_s")),
            freq_hz=float(self.get_value("freq_hz")),
            name=str(self.get_value("name")),
        )


def get_pscad_wind_turbine_emt_template(vf: VarFactory,
                                        p_ref_pu: float = 0.8,
                                        q_ref_pu: float = 0.0,
                                        t_pitch_s: float = 0.1,
                                        freq_hz: float = 60.0,
                                        name: str = "pscad_wind_turbine_emt") -> EmtModelTemplate:
    """
    Build a three-phase wind turbine generator EMT model matching PSCAD ``windturb``.

    :param vf: EMT variable factory.
    :param p_ref_pu: Active power setpoint in pu.
    :param q_ref_pu: Reactive power setpoint in pu.
    :param t_pitch_s: Power/pitch response time constant in seconds.
    :param freq_hz: Nominal frequency in Hz.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.GeneratorDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    theta: Var = vf.add_var(name="theta_wt")
    p_gen: Var = vf.add_var(name="p_gen")
    dtheta: Var = vf.add_diff_var(name="d_theta_wt", base_var=theta)
    dp_gen: Var = vf.add_diff_var(name="d_p_gen", base_var=p_gen)

    w0_par: Var = vf.add_var(name="w0")
    p_par: Var = vf.add_var(name="P_ref")
    q_par: Var = vf.add_var(name="Q_ref")
    tp_par: Var = vf.add_var(name="T_pitch")

    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[p_par] = vf.add_const(float(p_ref_pu))
    templ.block.event_dict[q_par] = vf.add_const(float(q_ref_pu))
    templ.block.event_dict[tp_par] = vf.add_const(max(float(t_pitch_s), 1e-3))

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    v_mag: Expr = sym.sqrt(sym.Const(2.0 / 3.0) * (v_a * v_a + v_b * v_b + v_c * v_c) + sym.Const(1e-9))
    id_cmd: Expr = p_gen / v_mag
    iq_cmd: Expr = -q_par / v_mag

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta, p_gen]
    templ.block.diff_vars = [dtheta, dp_gen]
    templ.block.state_eqs = [
        w0_par,
        (p_par - p_gen) / tp_par,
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
        p_gen: sym.Const(float(p_ref_pu)),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ
