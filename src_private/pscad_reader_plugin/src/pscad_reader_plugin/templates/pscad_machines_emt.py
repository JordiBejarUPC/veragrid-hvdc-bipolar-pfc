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


class PscadSyncMachineEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``snc375`` / ``master:sync_machine``.
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD synchronous machine EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="smva", units="MVA", descr="Rated three-phase MVA.", tpe=float, value=100.0),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="h_s", units="s", descr="Inertia constant H.", tpe=float, value=3.5),
                TemplateProp(name="d_pu", units="pu", descr="Mechanical damping D.", tpe=float, value=0.05),
                TemplateProp(name="ra_pu", units="pu", descr="Armature resistance Ra.", tpe=float, value=0.003),
                TemplateProp(name="xd_pu", units="pu", descr="d-axis synchronous reactance Xd.", tpe=float, value=1.8),
                TemplateProp(name="xq_pu", units="pu", descr="q-axis synchronous reactance Xq.", tpe=float, value=1.7),
                TemplateProp(name="xdp_pu", units="pu", descr="d-axis transient reactance Xd'.", tpe=float, value=0.3),
                TemplateProp(name="td0p_s", units="s", descr="d-axis open-circuit transient time constant Td0'.", tpe=float, value=6.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_sync_machine_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD synchronous machine.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_sync_machine_emt_template(
            vf=self.vf,
            smva=float(self.get_value("smva")),
            freq_hz=float(self.get_value("freq_hz")),
            h_s=float(self.get_value("h_s")),
            d_pu=float(self.get_value("d_pu")),
            ra_pu=float(self.get_value("ra_pu")),
            xd_pu=float(self.get_value("xd_pu")),
            xq_pu=float(self.get_value("xq_pu")),
            xdp_pu=float(self.get_value("xdp_pu")),
            td0p_s=float(self.get_value("td0p_s")),
            name=str(self.get_value("name")),
        )


def get_pscad_sync_machine_emt_template(vf: VarFactory,
                                        smva: float = 100.0,
                                        freq_hz: float = 60.0,
                                        h_s: float = 3.5,
                                        d_pu: float = 0.05,
                                        ra_pu: float = 0.003,
                                        xd_pu: float = 1.8,
                                        xq_pu: float = 1.7,
                                        xdp_pu: float = 0.3,
                                        td0p_s: float = 6.0,
                                        name: str = "pscad_sync_machine_emt") -> EmtModelTemplate:
    """
    Build a Park dq0 + swing EMT synchronous machine matching PSCAD ``snc375``.

    :param vf: EMT variable factory.
    :param smva: Rated MVA.
    :param freq_hz: Nominal frequency in Hz.
    :param h_s: Inertia constant H in seconds.
    :param d_pu: Damping coefficient D in pu.
    :param ra_pu: Stator resistance Ra in pu.
    :param xd_pu: d-axis synchronous reactance Xd in pu.
    :param xq_pu: q-axis synchronous reactance Xq in pu.
    :param xdp_pu: d-axis transient reactance Xd' in pu.
    :param td0p_s: d-axis open-circuit time constant Td0' in seconds.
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

    theta: Var = vf.add_var(name="theta")
    omega: Var = vf.add_var(name="omega")
    eqp: Var = vf.add_var(name="eqp")
    id_var: Var = vf.add_var(name="i_d")
    iq_var: Var = vf.add_var(name="i_q")

    dtheta: Var = vf.add_diff_var(name="d_theta", base_var=theta)
    domega: Var = vf.add_diff_var(name="d_omega", base_var=omega)
    deqp: Var = vf.add_diff_var(name="d_eqp", base_var=eqp)

    w0_par: Var = vf.add_var(name="w0")
    two_h_par: Var = vf.add_var(name="two_H")
    d_par: Var = vf.add_var(name="D")
    ra_par: Var = vf.add_var(name="Ra")
    xd_par: Var = vf.add_var(name="Xd")
    xq_par: Var = vf.add_var(name="Xq")
    xdp_par: Var = vf.add_var(name="Xdp")
    td0p_par: Var = vf.add_var(name="Td0p")
    tm_par: Var = vf.add_var(name="Tm")
    efd_par: Var = vf.add_var(name="Efd")

    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[two_h_par] = vf.add_const(2.0 * max(float(h_s), 0.1))
    templ.block.event_dict[d_par] = vf.add_const(float(d_pu))
    templ.block.event_dict[ra_par] = vf.add_const(float(ra_pu))
    templ.block.event_dict[xd_par] = vf.add_const(float(xd_pu))
    templ.block.event_dict[xq_par] = vf.add_const(float(xq_pu))
    templ.block.event_dict[xdp_par] = vf.add_const(max(float(xdp_pu), 1e-4))
    templ.block.event_dict[td0p_par] = vf.add_const(max(float(td0p_s), 1e-3))
    templ.block.event_dict[tm_par] = vf.add_const(0.8)
    templ.block.event_dict[efd_par] = vf.add_const(1.1)

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    two_thirds: Expr = sym.Const(2.0 / 3.0)
    vd_expr: Expr = two_thirds * (
        v_a * sym.cos(theta)
        + v_b * sym.cos(theta - shift)
        + v_c * sym.cos(theta + shift)
    )
    vq_expr: Expr = -two_thirds * (
        v_a * sym.sin(theta)
        + v_b * sym.sin(theta - shift)
        + v_c * sym.sin(theta + shift)
    )
    te_expr: Expr = eqp * iq_var + (xq_par - xdp_par) * id_var * iq_var

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta, omega, eqp]
    templ.block.diff_vars = [dtheta, domega, deqp]
    templ.block.state_eqs = [
        w0_par * omega,
        (tm_par - te_expr - d_par * (omega - sym.Const(1.0))) / two_h_par,
        (efd_par - eqp - (xd_par - xdp_par) * id_var) / td0p_par,
    ]
    templ.block.algebraic_vars = [id_var, iq_var, i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        vq_expr - (eqp - ra_par * iq_var - xdp_par * id_var),
        vd_expr - (-ra_par * id_var + xq_par * iq_var),
        i_a - (id_var * sym.cos(theta) - iq_var * sym.sin(theta)),
        i_b - (id_var * sym.cos(theta - shift) - iq_var * sym.sin(theta - shift)),
        i_c - (id_var * sym.cos(theta + shift) - iq_var * sym.sin(theta + shift)),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta: sym.Const(0.0),
        omega: sym.Const(1.0),
        eqp: sym.Const(1.0),
        id_var: sym.Const(0.0),
        iq_var: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadIndMachineEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``Indmac`` (squirrel-cage induction machine).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD induction machine EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="h_s", units="s", descr="Rotor inertia constant H.", tpe=float, value=1.5),
                TemplateProp(name="rs_pu", units="pu", descr="Stator resistance Rs.", tpe=float, value=0.01),
                TemplateProp(name="xs_pu", units="pu", descr="Stator leakage reactance Xs.", tpe=float, value=0.1),
                TemplateProp(name="xm_pu", units="pu", descr="Magnetizing reactance Xm.", tpe=float, value=3.5),
                TemplateProp(name="rr_pu", units="pu", descr="Rotor resistance Rr.", tpe=float, value=0.01),
                TemplateProp(name="xr_pu", units="pu", descr="Rotor leakage reactance Xr.", tpe=float, value=0.1),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_ind_machine_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD induction machine.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_ind_machine_emt_template(
            vf=self.vf,
            freq_hz=float(self.get_value("freq_hz")),
            h_s=float(self.get_value("h_s")),
            rs_pu=float(self.get_value("rs_pu")),
            xs_pu=float(self.get_value("xs_pu")),
            xm_pu=float(self.get_value("xm_pu")),
            rr_pu=float(self.get_value("rr_pu")),
            xr_pu=float(self.get_value("xr_pu")),
            name=str(self.get_value("name")),
        )


def get_pscad_ind_machine_emt_template(vf: VarFactory,
                                       freq_hz: float = 60.0,
                                       h_s: float = 1.5,
                                       rs_pu: float = 0.01,
                                       xs_pu: float = 0.1,
                                       xm_pu: float = 3.5,
                                       rr_pu: float = 0.01,
                                       xr_pu: float = 0.1,
                                       name: str = "pscad_ind_machine_emt") -> EmtModelTemplate:
    """
    Build a dq induction machine EMT model matching PSCAD ``Indmac``.

    :param vf: EMT variable factory.
    :param freq_hz: Nominal frequency in Hz.
    :param h_s: Inertia constant H in seconds.
    :param rs_pu: Stator resistance in pu.
    :param xs_pu: Stator leakage reactance in pu.
    :param xm_pu: Magnetizing reactance in pu.
    :param rr_pu: Rotor resistance in pu.
    :param xr_pu: Rotor leakage reactance in pu.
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

    theta_s: Var = vf.add_var(name="theta_s")
    omega_r: Var = vf.add_var(name="omega_r")
    edp: Var = vf.add_var(name="edp")
    eqp: Var = vf.add_var(name="eqp")
    id_var: Var = vf.add_var(name="i_d")
    iq_var: Var = vf.add_var(name="i_q")

    dtheta_s: Var = vf.add_diff_var(name="d_theta_s", base_var=theta_s)
    domega_r: Var = vf.add_diff_var(name="d_omega_r", base_var=omega_r)
    dedp: Var = vf.add_diff_var(name="d_edp", base_var=edp)
    deqp: Var = vf.add_diff_var(name="d_eqp", base_var=eqp)

    w0_val: float = 2.0 * math.pi * float(freq_hz)
    x_open: float = float(xm_pu) + float(xr_pu)
    xp_val: float = float(xs_pu) + (float(xm_pu) * float(xr_pu)) / max(x_open, 1e-4)
    t0p_val: float = max(x_open / (w0_val * max(float(rr_pu), 1e-5)), 1e-3)

    w0_par: Var = vf.add_var(name="w0")
    two_h_par: Var = vf.add_var(name="two_H")
    rs_par: Var = vf.add_var(name="Rs")
    xp_par: Var = vf.add_var(name="Xp")
    x_diff_par: Var = vf.add_var(name="X_diff")
    t0p_par: Var = vf.add_var(name="T0p")
    tm_par: Var = vf.add_var(name="Tm")

    templ.block.event_dict[w0_par] = vf.add_const(w0_val)
    templ.block.event_dict[two_h_par] = vf.add_const(2.0 * max(float(h_s), 0.1))
    templ.block.event_dict[rs_par] = vf.add_const(float(rs_pu))
    templ.block.event_dict[xp_par] = vf.add_const(xp_val)
    templ.block.event_dict[x_diff_par] = vf.add_const((float(xm_pu) * float(xm_pu)) / max(x_open, 1e-4))
    templ.block.event_dict[t0p_par] = vf.add_const(t0p_val)
    templ.block.event_dict[tm_par] = vf.add_const(-0.5)

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    two_thirds: Expr = sym.Const(2.0 / 3.0)
    vd_expr: Expr = two_thirds * (
        v_a * sym.cos(theta_s)
        + v_b * sym.cos(theta_s - shift)
        + v_c * sym.cos(theta_s + shift)
    )
    vq_expr: Expr = -two_thirds * (
        v_a * sym.sin(theta_s)
        + v_b * sym.sin(theta_s - shift)
        + v_c * sym.sin(theta_s + shift)
    )
    slip_omega: Expr = w0_par * (sym.Const(1.0) - omega_r)
    te_expr: Expr = edp * id_var + eqp * iq_var

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta_s, omega_r, edp, eqp]
    templ.block.diff_vars = [dtheta_s, domega_r, dedp, deqp]
    templ.block.state_eqs = [
        w0_par,
        (te_expr - tm_par) / two_h_par,
        -(edp - x_diff_par * iq_var) / t0p_par + slip_omega * eqp,
        -(eqp + x_diff_par * id_var) / t0p_par - slip_omega * edp,
    ]
    templ.block.algebraic_vars = [id_var, iq_var, i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        vd_expr - (edp + rs_par * id_var - xp_par * iq_var),
        vq_expr - (eqp + rs_par * iq_var + xp_par * id_var),
        i_a - (id_var * sym.cos(theta_s) - iq_var * sym.sin(theta_s)),
        i_b - (id_var * sym.cos(theta_s - shift) - iq_var * sym.sin(theta_s - shift)),
        i_c - (id_var * sym.cos(theta_s + shift) - iq_var * sym.sin(theta_s + shift)),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta_s: sym.Const(0.0),
        omega_r: sym.Const(0.99),
        edp: sym.Const(0.0),
        eqp: sym.Const(0.9),
        id_var: sym.Const(0.0),
        iq_var: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadPmMachineEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``pm_machine`` (permanent-magnet synchronous machine).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD permanent-magnet machine EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="h_s", units="s", descr="Rotor inertia constant H.", tpe=float, value=1.5),
                TemplateProp(name="rs_pu", units="pu", descr="Stator resistance Rs.", tpe=float, value=0.01),
                TemplateProp(name="xd_pu", units="pu", descr="d-axis reactance Xd.", tpe=float, value=0.4),
                TemplateProp(name="xq_pu", units="pu", descr="q-axis reactance Xq.", tpe=float, value=0.4),
                TemplateProp(name="psi_pm_pu", units="pu", descr="Permanent-magnet flux linkage.", tpe=float, value=1.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_pm_machine_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``pm_machine``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_pm_machine_emt_template(
            vf=self.vf,
            freq_hz=float(self.get_value("freq_hz")),
            h_s=float(self.get_value("h_s")),
            rs_pu=float(self.get_value("rs_pu")),
            xd_pu=float(self.get_value("xd_pu")),
            xq_pu=float(self.get_value("xq_pu")),
            psi_pm_pu=float(self.get_value("psi_pm_pu")),
            name=str(self.get_value("name")),
        )


def get_pscad_pm_machine_emt_template(vf: VarFactory,
                                      freq_hz: float = 60.0,
                                      h_s: float = 1.5,
                                      rs_pu: float = 0.01,
                                      xd_pu: float = 0.4,
                                      xq_pu: float = 0.4,
                                      psi_pm_pu: float = 1.0,
                                      name: str = "pscad_pm_machine_emt") -> EmtModelTemplate:
    """
    Build a dq permanent-magnet synchronous machine EMT model matching PSCAD ``pm_machine``.

    :param vf: EMT variable factory.
    :param freq_hz: Nominal frequency in Hz.
    :param h_s: Inertia constant H in seconds.
    :param rs_pu: Stator resistance in pu.
    :param xd_pu: d-axis synchronous reactance in pu.
    :param xq_pu: q-axis synchronous reactance in pu.
    :param psi_pm_pu: Permanent-magnet flux in pu.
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

    theta: Var = vf.add_var(name="theta")
    omega: Var = vf.add_var(name="omega")
    id_var: Var = vf.add_var(name="i_d")
    iq_var: Var = vf.add_var(name="i_q")
    dtheta: Var = vf.add_diff_var(name="d_theta", base_var=theta)
    domega: Var = vf.add_diff_var(name="d_omega", base_var=omega)

    w0_par: Var = vf.add_var(name="w0")
    two_h_par: Var = vf.add_var(name="two_H")
    rs_par: Var = vf.add_var(name="Rs")
    xd_par: Var = vf.add_var(name="Xd")
    xq_par: Var = vf.add_var(name="Xq")
    psi_par: Var = vf.add_var(name="psi_pm")
    tm_par: Var = vf.add_var(name="Tm")

    templ.block.event_dict[w0_par] = vf.add_const(2.0 * math.pi * float(freq_hz))
    templ.block.event_dict[two_h_par] = vf.add_const(2.0 * max(float(h_s), 0.1))
    templ.block.event_dict[rs_par] = vf.add_const(float(rs_pu))
    templ.block.event_dict[xd_par] = vf.add_const(max(float(xd_pu), 1e-4))
    templ.block.event_dict[xq_par] = vf.add_const(max(float(xq_pu), 1e-4))
    templ.block.event_dict[psi_par] = vf.add_const(float(psi_pm_pu))
    templ.block.event_dict[tm_par] = vf.add_const(0.5)

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    two_thirds: Expr = sym.Const(2.0 / 3.0)
    vd_expr: Expr = two_thirds * (
        v_a * sym.cos(theta)
        + v_b * sym.cos(theta - shift)
        + v_c * sym.cos(theta + shift)
    )
    vq_expr: Expr = -two_thirds * (
        v_a * sym.sin(theta)
        + v_b * sym.sin(theta - shift)
        + v_c * sym.sin(theta + shift)
    )
    te_expr: Expr = psi_par * iq_var + (xd_par - xq_par) * id_var * iq_var

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta, omega]
    templ.block.diff_vars = [dtheta, domega]
    templ.block.state_eqs = [
        w0_par * omega,
        (tm_par - te_expr) / two_h_par,
    ]
    templ.block.algebraic_vars = [id_var, iq_var, i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        vd_expr - (-rs_par * id_var + xq_par * omega * iq_var),
        vq_expr - (psi_par * omega - rs_par * iq_var - xd_par * omega * id_var),
        i_a - (id_var * sym.cos(theta) - iq_var * sym.sin(theta)),
        i_b - (id_var * sym.cos(theta - shift) - iq_var * sym.sin(theta - shift)),
        i_c - (id_var * sym.cos(theta + shift) - iq_var * sym.sin(theta + shift)),
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta: sym.Const(0.0),
        omega: sym.Const(1.0),
        id_var: sym.Const(0.0),
        iq_var: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ
