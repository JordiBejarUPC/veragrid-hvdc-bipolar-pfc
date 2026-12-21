# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import math
from typing import Dict

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.template_types import TemplateDefinition, TemplateProp
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Expr, Var
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


def _abc_external_mapping(v_a: Var,
                          v_b: Var,
                          v_c: Var,
                          i_a: Var,
                          i_b: Var,
                          i_c: Var) -> Dict[VarPowerFlowReferenceType, Var | None]:
    """
    Build the standard ABC external terminal mapping for three-phase EMT models.

    :param v_a: Phase-A voltage variable.
    :param v_b: Phase-B voltage variable.
    :param v_c: Phase-C voltage variable.
    :param i_a: Phase-A current variable.
    :param i_b: Phase-B current variable.
    :param i_c: Phase-C current variable.
    :return: Mapping from ``VarPowerFlowReferenceType`` to ``Var`` or ``None``.
    """
    mapping: Dict[VarPowerFlowReferenceType, Var | None] = dict()
    mapping[VarPowerFlowReferenceType.v_N] = None
    mapping[VarPowerFlowReferenceType.v_A] = v_a
    mapping[VarPowerFlowReferenceType.v_B] = v_b
    mapping[VarPowerFlowReferenceType.v_C] = v_c
    mapping[VarPowerFlowReferenceType.i_N] = None
    mapping[VarPowerFlowReferenceType.i_A] = i_a
    mapping[VarPowerFlowReferenceType.i_B] = i_b
    mapping[VarPowerFlowReferenceType.i_C] = i_c
    return mapping


class PscadSource3EmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``sources`` (``master:source_3`` / ``master:source3``).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD three-phase source template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="v_ll_kv", units="kV", descr="Line-to-line RMS voltage magnitude.", tpe=float, value=230.0),
                TemplateProp(name="v_pu", units="pu", descr="Per-unit voltage magnitude.", tpe=float, value=1.0),
                TemplateProp(name="phase_deg", units="deg", descr="Phase-A angle in degrees.", tpe=float, value=0.0),
                TemplateProp(name="freq_hz", units="Hz", descr="Source frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="r_ohm", units="ohm", descr="Series source resistance per phase.", tpe=float, value=1.0),
                TemplateProp(name="l_h", units="H", descr="Series source inductance per phase.", tpe=float, value=0.01),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_source_3_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD source.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_source3_emt_template(
            vf=self.vf,
            v_ll_kv=float(self.get_value("v_ll_kv")),
            v_pu=float(self.get_value("v_pu")),
            phase_deg=float(self.get_value("phase_deg")),
            freq_hz=float(self.get_value("freq_hz")),
            r_ohm=float(self.get_value("r_ohm")),
            l_h=float(self.get_value("l_h")),
            name=str(self.get_value("name")),
        )


def get_pscad_source3_emt_template(vf: VarFactory,
                                   v_ll_kv: float = 230.0,
                                   v_pu: float = 1.0,
                                   phase_deg: float = 0.0,
                                   freq_hz: float = 60.0,
                                   r_ohm: float = 1.0,
                                   l_h: float = 0.01,
                                   name: str = "pscad_source_3_emt") -> EmtModelTemplate:
    """
    Build a three-phase Thevenin EMT voltage source matching PSCAD ``source_3`` / ``source3``.

    Internal EMF ``e_abc(t)`` drives the terminal via ``L * di_abc/dt = e_abc - v_abc - R * i_abc``.

    :param vf: EMT variable factory.
    :param v_ll_kv: Line-to-line RMS voltage in kV.
    :param v_pu: Per-unit voltage multiplier.
    :param phase_deg: Phase-A angle offset in degrees.
    :param freq_hz: Nominal frequency in Hz.
    :param r_ohm: Internal resistance per phase in Ohm.
    :param l_h: Internal inductance per phase in Henry.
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

    theta_var: Var = vf.add_var(name="theta_src")
    dtheta_var: Var = vf.add_diff_var(name="d_theta_src", base_var=theta_var)
    di_a: Var = vf.add_diff_var(name="d_i_A", base_var=i_a)
    di_b: Var = vf.add_diff_var(name="d_i_B", base_var=i_b)
    di_c: Var = vf.add_diff_var(name="d_i_C", base_var=i_c)

    v_peak_pu: float = float(v_pu)
    f_par: Var = vf.add_var(name="f_src")
    e_pk_par: Var = vf.add_var(name="E_pk")
    phi_par: Var = vf.add_var(name="phi_rad")
    r_par: Var = vf.add_var(name="R_src")
    l_par: Var = vf.add_var(name="L_src")

    templ.block.event_dict[f_par] = vf.add_const(float(freq_hz))
    templ.block.event_dict[e_pk_par] = vf.add_const(v_peak_pu)
    templ.block.event_dict[phi_par] = vf.add_const(math.radians(float(phase_deg)))
    z_base: float = (max(float(v_ll_kv), 1e-3) * max(float(v_ll_kv), 1e-3)) / 100.0
    templ.block.event_dict[r_par] = vf.add_const(max(float(r_ohm) / z_base, 1e-6))
    templ.block.event_dict[l_par] = vf.add_const(max(float(l_h) / z_base, 1e-6))

    shift: Expr = sym.Const(2.0 * math.pi / 3.0)
    e_a: Expr = e_pk_par * sym.sin(theta_var + phi_par)
    e_b: Expr = e_pk_par * sym.sin(theta_var + phi_par - shift)
    e_c: Expr = e_pk_par * sym.sin(theta_var + phi_par + shift)

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [theta_var, i_a, i_b, i_c]
    templ.block.diff_vars = [dtheta_var, di_a, di_b, di_c]
    templ.block.state_eqs = [
        sym.Const(2.0 * math.pi) * f_par,
        (e_a - v_a - r_par * i_a) / l_par,
        (e_b - v_b - r_par * i_b) / l_par,
        (e_c - v_c - r_par * i_c) / l_par,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]
    templ.block.external_mapping = _abc_external_mapping(v_a, v_b, v_c, i_a, i_b, i_c)
    templ.block.init_eqs = {
        theta_var: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ
