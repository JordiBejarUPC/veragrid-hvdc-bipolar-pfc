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


class PscadFixedLoadEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``master:fixed_load``.
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD Fixed Load EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="p_3ph_mw", units="MW", descr="Total three-phase active power.", tpe=float, value=30.0),
                TemplateProp(name="q_3ph_mvar", units="MVAr", descr="Total three-phase reactive power.", tpe=float, value=9.0),
                TemplateProp(name="v_ll_kv", units="kV", descr="Rated line-to-line RMS voltage.", tpe=float, value=230.0),
                TemplateProp(name="np_exp", units="", descr="Voltage exponent NP for active power.", tpe=float, value=2.0),
                TemplateProp(name="nq_exp", units="", descr="Voltage exponent NQ for reactive power.", tpe=float, value=2.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_fixed_load_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD fixed load.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_fixed_load_emt_template(
            vf=self.vf,
            p_3ph_mw=float(self.get_value("p_3ph_mw")),
            q_3ph_mvar=float(self.get_value("q_3ph_mvar")),
            v_ll_kv=float(self.get_value("v_ll_kv")),
            np_exp=float(self.get_value("np_exp")),
            nq_exp=float(self.get_value("nq_exp")),
            name=str(self.get_value("name")),
        )


def get_pscad_fixed_load_emt_template(vf: VarFactory,
                                      p_3ph_mw: float = 30.0,
                                      q_3ph_mvar: float = 9.0,
                                      v_ll_kv: float = 230.0,
                                      np_exp: float = 2.0,
                                      nq_exp: float = 2.0,
                                      name: str = "pscad_fixed_load_emt") -> EmtModelTemplate:
    """
    Build a three-phase exponential voltage-dependent EMT load matching PSCAD ``fixed_load``.

    :param vf: EMT variable factory.
    :param p_3ph_mw: Rated three-phase active power in MW.
    :param q_3ph_mvar: Rated three-phase reactive power in MVAr.
    :param v_ll_kv: Rated line-to-line RMS voltage in kV.
    :param np_exp: Voltage exponent for active power (default ``2.0`` constant impedance).
    :param nq_exp: Voltage exponent for reactive power (default ``2.0`` constant impedance).
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.LoadDevice
    templ.name = name
    templ.block.name = name

    v_a: Var = vf.add_var(name="v_A", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name="v_B", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name="v_C", reference=VarPowerFlowReferenceType.v_C)
    i_a: Var = vf.add_var(name="i_A", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name="i_B", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name="i_C", reference=VarPowerFlowReferenceType.i_C)

    p_par: Var = vf.add_var(name="P0_1ph")
    q_par: Var = vf.add_var(name="Q0_1ph")
    v0_par: Var = vf.add_var(name="V0_pk")
    np_par: Var = vf.add_var(name="NP")
    nq_par: Var = vf.add_var(name="NQ")

    v0_pu: float = 1.0
    templ.block.event_dict[p_par] = vf.add_const(float(p_3ph_mw) / 300.0)
    templ.block.event_dict[q_par] = vf.add_const(float(q_3ph_mvar) / 300.0)
    templ.block.event_dict[v0_par] = vf.add_const(v0_pu)
    templ.block.event_dict[np_par] = vf.add_const(float(np_exp))
    templ.block.event_dict[nq_par] = vf.add_const(float(nq_exp))

    # Instantaneous three-phase voltage magnitude squared estimate.
    v_sq: Expr = sym.Const(2.0 / 3.0) * (v_a * v_a + v_b * v_b + v_c * v_c) + sym.Const(1e-9)
    v_mag: Expr = sym.sqrt(v_sq)
    v_ratio: Expr = v_mag / v0_par
    g_eff: Expr = (p_par * (v_ratio ** np_par)) / v_sq

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a + g_eff * v_a,
        i_b + g_eff * v_b,
        i_c + g_eff * v_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadPassiveRlcEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD passive shunt ``resistor`` / ``inductor`` / ``capacitor``.
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD passive shunt RLC template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="r_ohm", units="ohm", descr="Shunt resistance per phase.", tpe=float, value=1e6),
                TemplateProp(name="l_h", units="H", descr="Shunt inductance per phase.", tpe=float, value=1e6),
                TemplateProp(name="c_f", units="F", descr="Shunt capacitance per phase.", tpe=float, value=1e-9),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_passive_rlc_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD passive RLC shunt.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_passive_rlc_emt_template(
            vf=self.vf,
            r_ohm=float(self.get_value("r_ohm")),
            l_h=float(self.get_value("l_h")),
            c_f=float(self.get_value("c_f")),
            name=str(self.get_value("name")),
        )


def get_pscad_passive_rlc_emt_template(vf: VarFactory,
                                       r_ohm: float = 1e6,
                                       l_h: float = 1e6,
                                       c_f: float = 1e-9,
                                       name: str = "pscad_passive_rlc_emt") -> EmtModelTemplate:
    """
    Build a three-phase parallel RLC shunt EMT block matching PSCAD passive elements.

    :param vf: EMT variable factory.
    :param r_ohm: Shunt resistance per phase in Ohm.
    :param l_h: Shunt inductance per phase in Henry.
    :param c_f: Shunt capacitance per phase in Farad.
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

    il_a: Var = vf.add_var(name="iL_A")
    il_b: Var = vf.add_var(name="iL_B")
    il_c: Var = vf.add_var(name="iL_C")
    dil_a: Var = vf.add_diff_var(name="d_iL_A", base_var=il_a)
    dil_b: Var = vf.add_diff_var(name="d_iL_B", base_var=il_b)
    dil_c: Var = vf.add_diff_var(name="d_iL_C", base_var=il_c)

    g_par: Var = vf.add_var(name="G_shunt")
    inv_l_par: Var = vf.add_var(name="inv_L_shunt")

    templ.block.event_dict[g_par] = vf.add_const(1.0 / max(float(r_ohm), 1e-6))
    templ.block.event_dict[inv_l_par] = vf.add_const(1.0 / max(float(l_h), 1e-6))

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [il_a, il_b, il_c]
    templ.block.diff_vars = [dil_a, dil_b, dil_c]
    templ.block.state_eqs = [
        inv_l_par * v_a,
        inv_l_par * v_b,
        inv_l_par * v_c,
    ]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a + g_par * v_a + il_a,
        i_b + g_par * v_b + il_b,
        i_c + g_par * v_c + il_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        il_a: sym.Const(0.0),
        il_b: sym.Const(0.0),
        il_c: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ
