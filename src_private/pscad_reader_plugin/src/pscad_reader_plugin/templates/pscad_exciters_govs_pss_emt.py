# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.template_types import TemplateDefinition, TemplateProp
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Expr, Var
from VeraGridEngine.enumerations import DeviceType


class PscadExcSt1aEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT block matching PSCAD ``excst1a`` (IEEE Type ST1A static excitation system).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD ST1A exciter template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="tr_s", units="s", descr="Terminal voltage transducer time constant Tr.", tpe=float, value=0.01),
                TemplateProp(name="ka", units="pu", descr="Voltage regulator gain Ka.", tpe=float, value=200.0),
                TemplateProp(name="ta_s", units="s", descr="Voltage regulator time constant Ta.", tpe=float, value=0.02),
                TemplateProp(name="tc_s", units="s", descr="Lead time constant Tc.", tpe=float, value=1.0),
                TemplateProp(name="tb_s", units="s", descr="Lag time constant Tb.", tpe=float, value=1.0),
                TemplateProp(name="vr_max", units="pu", descr="Maximum regulator output Vrmax.", tpe=float, value=5.0),
                TemplateProp(name="vr_min", units="pu", descr="Minimum regulator output Vrmin.", tpe=float, value=-5.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_excst1a_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``excst1a``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_excst1a_emt_template(
            vf=self.vf,
            tr_s=float(self.get_value("tr_s")),
            ka=float(self.get_value("ka")),
            ta_s=float(self.get_value("ta_s")),
            tc_s=float(self.get_value("tc_s")),
            tb_s=float(self.get_value("tb_s")),
            vr_max=float(self.get_value("vr_max")),
            vr_min=float(self.get_value("vr_min")),
            name=str(self.get_value("name")),
        )


def get_pscad_excst1a_emt_template(vf: VarFactory,
                                   tr_s: float = 0.01,
                                   ka: float = 200.0,
                                   ta_s: float = 0.02,
                                   tc_s: float = 1.0,
                                   tb_s: float = 1.0,
                                   vr_max: float = 5.0,
                                   vr_min: float = -5.0,
                                   name: str = "pscad_excst1a_emt") -> EmtModelTemplate:
    """
    Build an EMT block matching PSCAD ``excst1a``.

    :param vf: EMT variable factory.
    :param tr_s: Transducer time constant Tr in seconds.
    :param ka: Regulator gain Ka.
    :param ta_s: Regulator time constant Ta in seconds.
    :param tc_s: Lead time constant Tc in seconds.
    :param tb_s: Lag time constant Tb in seconds.
    :param vr_max: Upper regulator limit.
    :param vr_min: Lower regulator limit.
    :param name: Symbolic block name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.ExciterDevice
    templ.name = name
    templ.block.name = name

    vt_in: Var = vf.add_var(name="Vt")
    vpss_in: Var = vf.add_var(name="Vpss")
    vref_par: Var = vf.add_var(name="Vref")
    tr_par: Var = vf.add_var(name="Tr")
    ka_par: Var = vf.add_var(name="Ka")
    ta_par: Var = vf.add_var(name="Ta")
    tc_par: Var = vf.add_var(name="Tc")
    tb_par: Var = vf.add_var(name="Tb")

    templ.block.event_dict[vref_par] = vf.add_const(1.0)
    templ.block.event_dict[tr_par] = vf.add_const(max(float(tr_s), 1e-4))
    templ.block.event_dict[ka_par] = vf.add_const(float(ka))
    templ.block.event_dict[ta_par] = vf.add_const(max(float(ta_s), 1e-4))
    templ.block.event_dict[tc_par] = vf.add_const(float(tc_s))
    templ.block.event_dict[tb_par] = vf.add_const(max(float(tb_s), 1e-4))

    v_meas: Var = vf.add_var(name="V_meas")
    x_ll: Var = vf.add_var(name="x_ll")
    vr_state: Var = vf.add_var(name="Vr")
    efd_out: Var = vf.add_var(name="Efd")

    dv_meas: Var = vf.add_diff_var(name="d_V_meas", base_var=v_meas)
    dx_ll: Var = vf.add_diff_var(name="d_x_ll", base_var=x_ll)
    dvr: Var = vf.add_diff_var(name="d_Vr", base_var=vr_state)

    verr: Expr = vref_par - v_meas + vpss_in
    ll_out: Expr = x_ll + (tc_par / tb_par) * (verr - x_ll)

    templ.block.in_vars = [vt_in, vpss_in]
    templ.block.state_vars = [v_meas, x_ll, vr_state]
    templ.block.diff_vars = [dv_meas, dx_ll, dvr]
    templ.block.state_eqs = [
        (vt_in - v_meas) / tr_par,
        (verr - x_ll) / tb_par,
        (ka_par * ll_out - vr_state) / ta_par,
    ]
    templ.block.algebraic_vars = [efd_out]
    templ.block.algebraic_eqs = [
        efd_out - sym.hard_sat(vr_state, float(vr_min), float(vr_max))
    ]
    templ.block.out_vars = [efd_out]
    templ.block.init_eqs = {
        v_meas: sym.Const(1.0),
        x_ll: sym.Const(0.0),
        vr_state: sym.Const(1.0),
        efd_out: sym.Const(1.0),
    }
    return templ


class PscadHydroGov1EmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT block matching PSCAD ``h_gov1_1`` + ``h_tur1_2`` (hydro governor-turbine).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD hydro governor-turbine EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="r_perm", units="pu", descr="Permanent droop Rp.", tpe=float, value=0.05),
                TemplateProp(name="r_temp", units="pu", descr="Transient droop Rt.", tpe=float, value=0.4),
                TemplateProp(name="tr_s", units="s", descr="Dashpot reset time Tr.", tpe=float, value=5.0),
                TemplateProp(name="tg_s", units="s", descr="Gate servo time constant Tg.", tpe=float, value=0.2),
                TemplateProp(name="tw_s", units="s", descr="Water starting time Tw.", tpe=float, value=1.0),
                TemplateProp(name="g_max", units="pu", descr="Maximum gate opening.", tpe=float, value=1.0),
                TemplateProp(name="g_min", units="pu", descr="Minimum gate opening.", tpe=float, value=0.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_hgov1_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``h_gov1_1``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_hydro_gov1_emt_template(
            vf=self.vf,
            r_perm=float(self.get_value("r_perm")),
            r_temp=float(self.get_value("r_temp")),
            tr_s=float(self.get_value("tr_s")),
            tg_s=float(self.get_value("tg_s")),
            tw_s=float(self.get_value("tw_s")),
            g_max=float(self.get_value("g_max")),
            g_min=float(self.get_value("g_min")),
            name=str(self.get_value("name")),
        )


def get_pscad_hydro_gov1_emt_template(vf: VarFactory,
                                      r_perm: float = 0.05,
                                      r_temp: float = 0.4,
                                      tr_s: float = 5.0,
                                      tg_s: float = 0.2,
                                      tw_s: float = 1.0,
                                      g_max: float = 1.0,
                                      g_min: float = 0.0,
                                      name: str = "pscad_hgov1_emt") -> EmtModelTemplate:
    """
    Build an EMT hydro governor-turbine block matching PSCAD ``h_gov1_1`` + ``h_tur1_2``.

    :param vf: EMT variable factory.
    :param r_perm: Permanent droop Rp.
    :param r_temp: Temporary droop Rt.
    :param tr_s: Reset time constant Tr in seconds.
    :param tg_s: Gate servo time constant Tg in seconds.
    :param tw_s: Water starting time Tw in seconds.
    :param g_max: Maximum gate opening.
    :param g_min: Minimum gate opening.
    :param name: Symbolic block name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.GovernorDevice
    templ.name = name
    templ.block.name = name

    omega_in: Var = vf.add_var(name="omega")
    pref_par: Var = vf.add_var(name="Pref")
    rp_par: Var = vf.add_var(name="Rp")
    rt_par: Var = vf.add_var(name="Rt")
    tr_par: Var = vf.add_var(name="Tr")
    tg_par: Var = vf.add_var(name="Tg")
    tw_par: Var = vf.add_var(name="Tw")

    templ.block.event_dict[pref_par] = vf.add_const(0.8)
    templ.block.event_dict[rp_par] = vf.add_const(max(float(r_perm), 1e-4))
    templ.block.event_dict[rt_par] = vf.add_const(max(float(r_temp), 1e-4))
    templ.block.event_dict[tr_par] = vf.add_const(max(float(tr_s), 1e-3))
    templ.block.event_dict[tg_par] = vf.add_const(max(float(tg_s), 1e-3))
    templ.block.event_dict[tw_par] = vf.add_const(max(float(tw_s), 1e-3))

    gate: Var = vf.add_var(name="gate")
    x_comp: Var = vf.add_var(name="x_comp")
    q_flow: Var = vf.add_var(name="q_flow")
    tm_out: Var = vf.add_var(name="Tm")

    dgate: Var = vf.add_diff_var(name="d_gate", base_var=gate)
    dx_comp: Var = vf.add_diff_var(name="d_x_comp", base_var=x_comp)
    dq_flow: Var = vf.add_diff_var(name="d_q_flow", base_var=q_flow)

    gate_cmd: Expr = pref_par - (omega_in - sym.Const(1.0)) / rp_par
    comp_out: Expr = x_comp + (tr_par / (tr_par * (rt_par / rp_par))) * (gate_cmd - x_comp)
    gate_sat: Expr = sym.hard_sat(gate, float(g_min), float(g_max))

    templ.block.in_vars = [omega_in]
    templ.block.state_vars = [x_comp, gate, q_flow]
    templ.block.diff_vars = [dx_comp, dgate, dq_flow]
    templ.block.state_eqs = [
        (gate_cmd - x_comp) / (tr_par * (rt_par / rp_par)),
        (comp_out - gate) / tg_par,
        (gate_sat - q_flow) / (sym.Const(0.5) * tw_par),
    ]
    templ.block.algebraic_vars = [tm_out]
    templ.block.algebraic_eqs = [
        tm_out - (sym.Const(3.0) * q_flow - sym.Const(2.0) * gate_sat)
    ]
    templ.block.out_vars = [tm_out]
    templ.block.init_eqs = {
        x_comp: sym.Const(0.8),
        gate: sym.Const(0.8),
        q_flow: sym.Const(0.8),
        tm_out: sym.Const(0.8),
    }
    return templ


class PscadPss1aEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT block matching PSCAD ``pss1a`` (IEEE Type PSS1A stabilizer).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD PSS1A template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="ks", units="pu", descr="Stabilizer gain Ks.", tpe=float, value=10.0),
                TemplateProp(name="tw_s", units="s", descr="Washout time constant Tw.", tpe=float, value=10.0),
                TemplateProp(name="t1_s", units="s", descr="First lead time constant T1.", tpe=float, value=0.2),
                TemplateProp(name="t2_s", units="s", descr="First lag time constant T2.", tpe=float, value=0.05),
                TemplateProp(name="vs_max", units="pu", descr="Maximum stabilizer output.", tpe=float, value=0.1),
                TemplateProp(name="vs_min", units="pu", descr="Minimum stabilizer output.", tpe=float, value=-0.1),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_pss1a_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``pss1a``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_pss1a_emt_template(
            vf=self.vf,
            ks=float(self.get_value("ks")),
            tw_s=float(self.get_value("tw_s")),
            t1_s=float(self.get_value("t1_s")),
            t2_s=float(self.get_value("t2_s")),
            vs_max=float(self.get_value("vs_max")),
            vs_min=float(self.get_value("vs_min")),
            name=str(self.get_value("name")),
        )


def get_pscad_pss1a_emt_template(vf: VarFactory,
                                 ks: float = 10.0,
                                 tw_s: float = 10.0,
                                 t1_s: float = 0.2,
                                 t2_s: float = 0.05,
                                 vs_max: float = 0.1,
                                 vs_min: float = -0.1,
                                 name: str = "pscad_pss1a_emt") -> EmtModelTemplate:
    """
    Build an EMT stabilizer block matching PSCAD ``pss1a``.

    :param vf: EMT variable factory.
    :param ks: Stabilizer gain Ks.
    :param tw_s: Washout time constant Tw in seconds.
    :param t1_s: Lead time constant T1 in seconds.
    :param t2_s: Lag time constant T2 in seconds.
    :param vs_max: Upper output limit.
    :param vs_min: Lower output limit.
    :param name: Symbolic block name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.StabilizerDevice
    templ.name = name
    templ.block.name = name

    omega_in: Var = vf.add_var(name="omega")
    ks_par: Var = vf.add_var(name="Ks")
    tw_par: Var = vf.add_var(name="Tw")
    t1_par: Var = vf.add_var(name="T1")
    t2_par: Var = vf.add_var(name="T2")

    templ.block.event_dict[ks_par] = vf.add_const(float(ks))
    templ.block.event_dict[tw_par] = vf.add_const(max(float(tw_s), 1e-3))
    templ.block.event_dict[t1_par] = vf.add_const(float(t1_s))
    templ.block.event_dict[t2_par] = vf.add_const(max(float(t2_s), 1e-4))

    x_wo: Var = vf.add_var(name="x_wo")
    x_ll: Var = vf.add_var(name="x_ll")
    vpss_out: Var = vf.add_var(name="Vpss")

    dx_wo: Var = vf.add_diff_var(name="d_x_wo", base_var=x_wo)
    dx_ll: Var = vf.add_diff_var(name="d_x_ll", base_var=x_ll)

    u_in: Expr = omega_in - sym.Const(1.0)
    wo_out: Expr = ks_par * (u_in - x_wo)
    ll_out: Expr = x_ll + (t1_par / t2_par) * (wo_out - x_ll)

    templ.block.in_vars = [omega_in]
    templ.block.state_vars = [x_wo, x_ll]
    templ.block.diff_vars = [dx_wo, dx_ll]
    templ.block.state_eqs = [
        (u_in - x_wo) / tw_par,
        (wo_out - x_ll) / t2_par,
    ]
    templ.block.algebraic_vars = [vpss_out]
    templ.block.algebraic_eqs = [
        vpss_out - sym.hard_sat(ll_out, float(vs_min), float(vs_max))
    ]
    templ.block.out_vars = [vpss_out]
    templ.block.init_eqs = {
        x_wo: sym.Const(0.0),
        x_ll: sym.Const(0.0),
        vpss_out: sym.Const(0.0),
    }
    return templ


class PscadExcAc1aEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT block matching PSCAD ``excac1a`` (IEEE Type AC1A brushless excitation system).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD AC1A exciter template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="ka", units="pu", descr="Regulator gain Ka.", tpe=float, value=400.0),
                TemplateProp(name="ta_s", units="s", descr="Regulator time constant Ta.", tpe=float, value=0.02),
                TemplateProp(name="te_s", units="s", descr="Exciter time constant Te.", tpe=float, value=0.8),
                TemplateProp(name="ke", units="pu", descr="Exciter field constant Ke.", tpe=float, value=1.0),
                TemplateProp(name="kf", units="pu", descr="Stabilizer feedback gain Kf.", tpe=float, value=0.03),
                TemplateProp(name="tf_s", units="s", descr="Stabilizer feedback time constant Tf.", tpe=float, value=1.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_excac1a_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``excac1a``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_excac1a_emt_template(
            vf=self.vf,
            ka=float(self.get_value("ka")),
            ta_s=float(self.get_value("ta_s")),
            te_s=float(self.get_value("te_s")),
            ke=float(self.get_value("ke")),
            kf=float(self.get_value("kf")),
            tf_s=float(self.get_value("tf_s")),
            name=str(self.get_value("name")),
        )


def get_pscad_excac1a_emt_template(vf: VarFactory,
                                   ka: float = 400.0,
                                   ta_s: float = 0.02,
                                   te_s: float = 0.8,
                                   ke: float = 1.0,
                                   kf: float = 0.03,
                                   tf_s: float = 1.0,
                                   name: str = "pscad_excac1a_emt") -> EmtModelTemplate:
    """
    Build an EMT block matching PSCAD ``excac1a``.

    :param vf: EMT variable factory.
    :param ka: Regulator gain Ka.
    :param ta_s: Regulator time constant Ta in seconds.
    :param te_s: Exciter time constant Te in seconds.
    :param ke: Exciter constant Ke.
    :param kf: Rate feedback gain Kf.
    :param tf_s: Rate feedback time constant Tf in seconds.
    :param name: Symbolic block name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.ExciterDevice
    templ.name = name
    templ.block.name = name

    vt_in: Var = vf.add_var(name="Vt")
    vref_par: Var = vf.add_var(name="Vref")
    ka_par: Var = vf.add_var(name="Ka")
    ta_par: Var = vf.add_var(name="Ta")
    te_par: Var = vf.add_var(name="Te")
    ke_par: Var = vf.add_var(name="Ke")
    kf_par: Var = vf.add_var(name="Kf")
    tf_par: Var = vf.add_var(name="Tf")

    templ.block.event_dict[vref_par] = vf.add_const(1.0)
    templ.block.event_dict[ka_par] = vf.add_const(float(ka))
    templ.block.event_dict[ta_par] = vf.add_const(max(float(ta_s), 1e-4))
    templ.block.event_dict[te_par] = vf.add_const(max(float(te_s), 1e-3))
    templ.block.event_dict[ke_par] = vf.add_const(float(ke))
    templ.block.event_dict[kf_par] = vf.add_const(float(kf))
    templ.block.event_dict[tf_par] = vf.add_const(max(float(tf_s), 1e-3))

    vr: Var = vf.add_var(name="Vr")
    ve: Var = vf.add_var(name="Ve")
    xf: Var = vf.add_var(name="xf")
    efd_out: Var = vf.add_var(name="Efd")
    dvr: Var = vf.add_diff_var(name="d_Vr", base_var=vr)
    dve: Var = vf.add_diff_var(name="d_Ve", base_var=ve)
    dxf: Var = vf.add_diff_var(name="d_xf", base_var=xf)

    vf_fb: Expr = (kf_par / tf_par) * (ve - xf)
    vr_sat: Expr = sym.hard_sat(vr, -5.0, 5.0)

    templ.block.in_vars = [vt_in]
    templ.block.state_vars = [vr, ve, xf]
    templ.block.diff_vars = [dvr, dve, dxf]
    templ.block.state_eqs = [
        (ka_par * (vref_par - vt_in - vf_fb) - vr) / ta_par,
        (vr_sat - ke_par * ve) / te_par,
        (ve - xf) / tf_par,
    ]
    templ.block.algebraic_vars = [efd_out]
    templ.block.algebraic_eqs = [efd_out - ve]
    templ.block.out_vars = [efd_out]
    templ.block.init_eqs = {
        vr: sym.Const(1.0),
        ve: sym.Const(1.0),
        xf: sym.Const(1.0),
        efd_out: sym.Const(1.0),
    }
    return templ


class PscadThermalGov1EmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT block matching PSCAD ``t_gov1_1`` (steam/thermal governor-turbine).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD thermal governor template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="r_droop", units="pu", descr="Speed droop R.", tpe=float, value=0.05),
                TemplateProp(name="t1_s", units="s", descr="Governor valve time constant T1.", tpe=float, value=0.2),
                TemplateProp(name="t2_s", units="s", descr="Reheat lead time constant T2.", tpe=float, value=1.0),
                TemplateProp(name="t3_s", units="s", descr="Reheat lag time constant T3.", tpe=float, value=5.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_tgov1_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``t_gov1_1``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_thermal_gov1_emt_template(
            vf=self.vf,
            r_droop=float(self.get_value("r_droop")),
            t1_s=float(self.get_value("t1_s")),
            t2_s=float(self.get_value("t2_s")),
            t3_s=float(self.get_value("t3_s")),
            name=str(self.get_value("name")),
        )


def get_pscad_thermal_gov1_emt_template(vf: VarFactory,
                                        r_droop: float = 0.05,
                                        t1_s: float = 0.2,
                                        t2_s: float = 1.0,
                                        t3_s: float = 5.0,
                                        name: str = "pscad_tgov1_emt") -> EmtModelTemplate:
    """
    Build an EMT thermal governor-turbine block matching PSCAD ``t_gov1_1``.

    :param vf: EMT variable factory.
    :param r_droop: Speed droop R in pu.
    :param t1_s: Valve servo time constant T1 in seconds.
    :param t2_s: Reheat lead time constant T2 in seconds.
    :param t3_s: Reheat lag time constant T3 in seconds.
    :param name: Symbolic block name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.GovernorDevice
    templ.name = name
    templ.block.name = name

    omega_in: Var = vf.add_var(name="omega")
    pref_par: Var = vf.add_var(name="Pref")
    r_par: Var = vf.add_var(name="R")
    t1_par: Var = vf.add_var(name="T1")
    t2_par: Var = vf.add_var(name="T2")
    t3_par: Var = vf.add_var(name="T3")

    templ.block.event_dict[pref_par] = vf.add_const(0.8)
    templ.block.event_dict[r_par] = vf.add_const(max(float(r_droop), 1e-4))
    templ.block.event_dict[t1_par] = vf.add_const(max(float(t1_s), 1e-3))
    templ.block.event_dict[t2_par] = vf.add_const(float(t2_s))
    templ.block.event_dict[t3_par] = vf.add_const(max(float(t3_s), 1e-3))

    p_valve: Var = vf.add_var(name="p_valve")
    x_rh: Var = vf.add_var(name="x_rh")
    tm_out: Var = vf.add_var(name="Tm")
    dp_valve: Var = vf.add_diff_var(name="d_p_valve", base_var=p_valve)
    dx_rh: Var = vf.add_diff_var(name="d_x_rh", base_var=x_rh)

    p_cmd: Expr = sym.hard_sat(pref_par - (omega_in - sym.Const(1.0)) / r_par, 0.0, 1.2)

    templ.block.in_vars = [omega_in]
    templ.block.state_vars = [p_valve, x_rh]
    templ.block.diff_vars = [dp_valve, dx_rh]
    templ.block.state_eqs = [
        (p_cmd - p_valve) / t1_par,
        (p_valve - x_rh) / t3_par,
    ]
    templ.block.algebraic_vars = [tm_out]
    templ.block.algebraic_eqs = [
        tm_out - (x_rh + (t2_par / t3_par) * (p_valve - x_rh))
    ]
    templ.block.out_vars = [tm_out]
    templ.block.init_eqs = {
        p_valve: sym.Const(0.8),
        x_rh: sym.Const(0.8),
        tm_out: sym.Const(0.8),
    }
    return templ


class PscadDieselEngineEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT block matching PSCAD ``dieseleng`` (diesel engine + speed governor).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD diesel engine EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="kp", units="pu", descr="Governor proportional gain.", tpe=float, value=10.0),
                TemplateProp(name="t_act_s", units="s", descr="Fuel actuator time constant.", tpe=float, value=0.05),
                TemplateProp(name="t_eng_s", units="s", descr="Engine combustion delay time constant.", tpe=float, value=0.2),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_dieseleng_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``dieseleng``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_diesel_engine_emt_template(
            vf=self.vf,
            kp=float(self.get_value("kp")),
            t_act_s=float(self.get_value("t_act_s")),
            t_eng_s=float(self.get_value("t_eng_s")),
            name=str(self.get_value("name")),
        )


def get_pscad_diesel_engine_emt_template(vf: VarFactory,
                                         kp: float = 10.0,
                                         t_act_s: float = 0.05,
                                         t_eng_s: float = 0.2,
                                         name: str = "pscad_dieseleng_emt") -> EmtModelTemplate:
    """
    Build an EMT diesel engine governor block matching PSCAD ``dieseleng``.

    :param vf: EMT variable factory.
    :param kp: Speed governor gain.
    :param t_act_s: Actuator time constant in seconds.
    :param t_eng_s: Engine delay time constant in seconds.
    :param name: Symbolic block name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.GovernorDevice
    templ.name = name
    templ.block.name = name

    omega_in: Var = vf.add_var(name="omega")
    wref_par: Var = vf.add_var(name="w_ref")
    kp_par: Var = vf.add_var(name="Kp")
    tact_par: Var = vf.add_var(name="T_act")
    teng_par: Var = vf.add_var(name="T_eng")

    templ.block.event_dict[wref_par] = vf.add_const(1.0)
    templ.block.event_dict[kp_par] = vf.add_const(float(kp))
    templ.block.event_dict[tact_par] = vf.add_const(max(float(t_act_s), 1e-3))
    templ.block.event_dict[teng_par] = vf.add_const(max(float(t_eng_s), 1e-3))

    fuel: Var = vf.add_var(name="fuel")
    tm_out: Var = vf.add_var(name="Tm")
    dfuel: Var = vf.add_diff_var(name="d_fuel", base_var=fuel)
    dtm: Var = vf.add_diff_var(name="d_Tm", base_var=tm_out)

    u_fuel: Expr = sym.hard_sat(sym.Const(0.5) + kp_par * (wref_par - omega_in), 0.0, 1.1)

    templ.block.in_vars = [omega_in]
    templ.block.state_vars = [fuel, tm_out]
    templ.block.diff_vars = [dfuel, dtm]
    templ.block.state_eqs = [
        (u_fuel - fuel) / tact_par,
        (fuel - tm_out) / teng_par,
    ]
    templ.block.out_vars = [tm_out]
    templ.block.init_eqs = {
        fuel: sym.Const(0.5),
        tm_out: sym.Const(0.5),
    }
    return templ
