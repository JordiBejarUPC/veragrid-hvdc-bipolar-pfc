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


class PscadFaultEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``tpflt`` / ``tfaultn`` (three-phase fault).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD three-phase fault EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="r_on_pu", units="pu", descr="Fault on-state resistance.", tpe=float, value=0.001),
                TemplateProp(name="r_off_pu", units="pu", descr="Fault off-state resistance.", tpe=float, value=1e6),
                TemplateProp(name="fault_active", units="", descr="Fault active flag (0 or 1).", tpe=float, value=0.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_tpflt_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``tpflt``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_fault_emt_template(
            vf=self.vf,
            r_on_pu=float(self.get_value("r_on_pu")),
            r_off_pu=float(self.get_value("r_off_pu")),
            fault_active=float(self.get_value("fault_active")),
            name=str(self.get_value("name")),
        )


def get_pscad_fault_emt_template(vf: VarFactory,
                                 r_on_pu: float = 0.001,
                                 r_off_pu: float = 1e6,
                                 fault_active: float = 0.0,
                                 name: str = "pscad_tpflt_emt") -> EmtModelTemplate:
    """
    Build a three-phase shunt fault EMT model matching PSCAD ``tpflt`` / ``tfaultn``.

    :param vf: EMT variable factory.
    :param r_on_pu: Fault resistance when active in pu.
    :param r_off_pu: Open-state resistance in pu.
    :param fault_active: Fault activation state (``0.0`` open, ``1.0`` faulted).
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

    flt_par: Var = vf.add_var(name="fault_on")
    g_on_par: Var = vf.add_var(name="G_on")
    g_off_par: Var = vf.add_var(name="G_off")

    templ.block.event_dict[flt_par] = vf.add_const(float(fault_active))
    templ.block.event_dict[g_on_par] = vf.add_const(1.0 / max(float(r_on_pu), 1e-6))
    templ.block.event_dict[g_off_par] = vf.add_const(1.0 / max(float(r_off_pu), 1.0))

    g_flt: Expr = g_off_par + sym.hard_sat(flt_par, 0.0, 1.0) * (g_on_par - g_off_par)

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a + g_flt * v_a,
        i_b + g_flt * v_b,
        i_c + g_flt * v_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadCFilterEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``cfilter`` (C-type damped harmonic filter).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD C-type filter EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="g_pu", units="pu", descr="Damping conductance in pu.", tpe=float, value=0.01),
                TemplateProp(name="b_pu", units="pu", descr="Fundamental capacitive susceptance in pu.", tpe=float, value=0.2),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_cfilter_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``cfilter``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_cfilter_emt_template(
            vf=self.vf,
            g_pu=float(self.get_value("g_pu")),
            b_pu=float(self.get_value("b_pu")),
            name=str(self.get_value("name")),
        )


def get_pscad_cfilter_emt_template(vf: VarFactory,
                                   g_pu: float = 0.01,
                                   b_pu: float = 0.2,
                                   name: str = "pscad_cfilter_emt") -> EmtModelTemplate:
    """
    Build a three-phase damped harmonic filter EMT shunt matching PSCAD ``cfilter``.

    :param vf: EMT variable factory.
    :param g_pu: Shunt damping conductance in pu.
    :param b_pu: Shunt capacitive susceptance in pu.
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

    g_par: Var = vf.add_var(name="G_flt")
    templ.block.event_dict[g_par] = vf.add_const(max(float(g_pu), 1e-6))

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a + g_par * v_a,
        i_b + g_par * v_b,
        i_c + g_par * v_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ


class PscadArresterEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``arrester`` (nonlinear ZnO surge arrester).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD surge arrester EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="v_ref_pu", units="pu", descr="Arrester reference clamping voltage.", tpe=float, value=1.8),
                TemplateProp(name="k_nl", units="pu", descr="Conductance scale factor.", tpe=float, value=0.001),
                TemplateProp(name="alpha_nl", units="", descr="Nonlinear exponent.", tpe=float, value=7.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_arrester_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``arrester``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_arrester_emt_template(
            vf=self.vf,
            v_ref_pu=float(self.get_value("v_ref_pu")),
            k_nl=float(self.get_value("k_nl")),
            alpha_nl=float(self.get_value("alpha_nl")),
            name=str(self.get_value("name")),
        )


def get_pscad_arrester_emt_template(vf: VarFactory,
                                    v_ref_pu: float = 1.8,
                                    k_nl: float = 0.001,
                                    alpha_nl: float = 7.0,
                                    name: str = "pscad_arrester_emt") -> EmtModelTemplate:
    """
    Build a three-phase nonlinear ZnO surge arrester EMT model matching PSCAD ``arrester``.

    :param vf: EMT variable factory.
    :param v_ref_pu: Reference voltage in pu.
    :param k_nl: Current scale factor at reference voltage.
    :param alpha_nl: Nonlinearity exponent.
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

    vref_par: Var = vf.add_var(name="V_ref")
    k_par: Var = vf.add_var(name="K_arr")
    exp_val: float = float(alpha_nl) - 1.0

    templ.block.event_dict[vref_par] = vf.add_const(max(float(v_ref_pu), 0.1))
    templ.block.event_dict[k_par] = vf.add_const(float(k_nl))

    g_a: Expr = k_par * ((sym.sqrt(v_a * v_a + sym.Const(1e-9)) / vref_par) ** exp_val)
    g_b: Expr = k_par * ((sym.sqrt(v_b * v_b + sym.Const(1e-9)) / vref_par) ** exp_val)
    g_c: Expr = k_par * ((sym.sqrt(v_c * v_c + sym.Const(1e-9)) / vref_par) ** exp_val)

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a + g_a * v_a,
        i_b + g_b * v_b,
        i_c + g_c * v_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ
