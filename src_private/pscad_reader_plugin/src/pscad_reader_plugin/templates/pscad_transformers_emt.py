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
from VeraGridEngine.Utils.Symbolic.block import Var
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class PscadXfmr3p2wEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``umec`` / ``tsat21`` (``master:xfmr-3p2w``).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD 3-phase 2-winding transformer EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="tmva", units="MVA", descr="Three-phase MVA rating.", tpe=float, value=100.0),
                TemplateProp(name="v1_kv", units="kV", descr="Winding 1 L-L RMS voltage.", tpe=float, value=230.0),
                TemplateProp(name="v2_kv", units="kV", descr="Winding 2 L-L RMS voltage.", tpe=float, value=110.0),
                TemplateProp(name="xl_pu", units="pu", descr="Leakage reactance in pu.", tpe=float, value=0.1),
                TemplateProp(name="cul_pu", units="pu", descr="Copper losses in pu.", tpe=float, value=0.005),
                TemplateProp(name="freq_hz", units="Hz", descr="Nominal frequency in Hz.", tpe=float, value=60.0),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_xfmr_3p2w_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for this PSCAD 2-winding transformer.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_xfmr_3p2w_emt_template(
            vf=self.vf,
            tmva=float(self.get_value("tmva")),
            v1_kv=float(self.get_value("v1_kv")),
            v2_kv=float(self.get_value("v2_kv")),
            xl_pu=float(self.get_value("xl_pu")),
            cul_pu=float(self.get_value("cul_pu")),
            freq_hz=float(self.get_value("freq_hz")),
            name=str(self.get_value("name")),
        )


def get_pscad_xfmr_3p2w_emt_template(vf: VarFactory,
                                      tmva: float = 100.0,
                                      v1_kv: float = 230.0,
                                      v2_kv: float = 110.0,
                                      xl_pu: float = 0.1,
                                      cul_pu: float = 0.005,
                                      freq_hz: float = 60.0,
                                      name: str = "pscad_xfmr_3p2w_emt") -> EmtModelTemplate:
    """
    Build a three-phase 2-winding RL-coupled transformer EMT model matching PSCAD ``xfmr-3p2w``.

    :param vf: EMT variable factory.
    :param tmva: Three-phase MVA rating.
    :param v1_kv: Winding 1 L-L voltage in kV.
    :param v2_kv: Winding 2 L-L voltage in kV.
    :param xl_pu: Positive-sequence leakage reactance in pu.
    :param cul_pu: Copper loss resistance in pu.
    :param freq_hz: Nominal frequency in Hz.
    :param name: Symbolic model name.
    :return: Configured ``EmtModelTemplate``.
    """
    templ: EmtModelTemplate = EmtModelTemplate()
    templ.tpe = DeviceType.Transformer2WDevice
    templ.name = name
    templ.block.name = name

    v_fa: Var = vf.add_var(name="vf_A", reference=VarPowerFlowReferenceType.vf_A)
    v_fb: Var = vf.add_var(name="vf_B", reference=VarPowerFlowReferenceType.vf_B)
    v_fc: Var = vf.add_var(name="vf_C", reference=VarPowerFlowReferenceType.vf_C)
    v_ta: Var = vf.add_var(name="vt_A", reference=VarPowerFlowReferenceType.vt_A)
    v_tb: Var = vf.add_var(name="vt_B", reference=VarPowerFlowReferenceType.vt_B)
    v_tc: Var = vf.add_var(name="vt_C", reference=VarPowerFlowReferenceType.vt_C)

    i_fa: Var = vf.add_var(name="if_A", reference=VarPowerFlowReferenceType.if_A)
    i_fb: Var = vf.add_var(name="if_B", reference=VarPowerFlowReferenceType.if_B)
    i_fc: Var = vf.add_var(name="if_C", reference=VarPowerFlowReferenceType.if_C)
    i_ta: Var = vf.add_var(name="it_A", reference=VarPowerFlowReferenceType.it_A)
    i_tb: Var = vf.add_var(name="it_B", reference=VarPowerFlowReferenceType.it_B)
    i_tc: Var = vf.add_var(name="it_C", reference=VarPowerFlowReferenceType.it_C)

    di_fa: Var = vf.add_diff_var(name="d_i_from_A", base_var=i_fa)
    di_fb: Var = vf.add_diff_var(name="d_i_from_B", base_var=i_fb)
    di_fc: Var = vf.add_diff_var(name="d_i_from_C", base_var=i_fc)

    omega_0: float = 2.0 * math.pi * float(freq_hz)
    z_base: float = (float(v1_kv) * float(v1_kv)) / max(float(tmva), 1e-3)
    r_ohm: float = max(float(cul_pu) * z_base, 1e-6)
    l_h: float = max((float(xl_pu) * z_base) / max(omega_0, 1.0), 1e-6)
    turns_ratio: float = max(float(v1_kv), 1e-3) / max(float(v2_kv), 1e-3)

    r_par: Var = vf.add_var(name="R_eq")
    l_par: Var = vf.add_var(name="L_eq")
    n_par: Var = vf.add_var(name="turns_ratio")

    templ.block.event_dict[r_par] = vf.add_const(r_ohm)
    templ.block.event_dict[l_par] = vf.add_const(l_h)
    templ.block.event_dict[n_par] = vf.add_const(turns_ratio)

    templ.block.in_vars = [v_fa, v_fb, v_fc, v_ta, v_tb, v_tc]
    templ.block.state_vars = [i_fa, i_fb, i_fc]
    templ.block.diff_vars = [di_fa, di_fb, di_fc]
    templ.block.state_eqs = [
        (v_fa - n_par * v_ta - r_par * i_fa) / l_par,
        (v_fb - n_par * v_tb - r_par * i_fb) / l_par,
        (v_fc - n_par * v_tc - r_par * i_fc) / l_par,
    ]
    templ.block.algebraic_vars = [i_ta, i_tb, i_tc]
    templ.block.algebraic_eqs = [
        i_ta + n_par * i_fa,
        i_tb + n_par * i_fb,
        i_tc + n_par * i_fc,
    ]
    templ.block.out_vars = [i_fa, i_fb, i_fc, i_ta, i_tb, i_tc]

    ext_map: Dict[VarPowerFlowReferenceType, Var | None] = dict()
    ext_map[VarPowerFlowReferenceType.vf_A] = v_fa
    ext_map[VarPowerFlowReferenceType.vf_B] = v_fb
    ext_map[VarPowerFlowReferenceType.vf_C] = v_fc
    ext_map[VarPowerFlowReferenceType.vt_A] = v_ta
    ext_map[VarPowerFlowReferenceType.vt_B] = v_tb
    ext_map[VarPowerFlowReferenceType.vt_C] = v_tc
    ext_map[VarPowerFlowReferenceType.if_A] = i_fa
    ext_map[VarPowerFlowReferenceType.if_B] = i_fb
    ext_map[VarPowerFlowReferenceType.if_C] = i_fc
    ext_map[VarPowerFlowReferenceType.it_A] = i_ta
    ext_map[VarPowerFlowReferenceType.it_B] = i_tb
    ext_map[VarPowerFlowReferenceType.it_C] = i_tc
    templ.block.external_mapping = ext_map
    templ.block.init_eqs = {
        i_fa: sym.Const(0.0),
        i_fb: sym.Const(0.0),
        i_fc: sym.Const(0.0),
        i_ta: sym.Const(0.0),
        i_tb: sym.Const(0.0),
        i_tc: sym.Const(0.0),
    }
    return templ


class PscadSaturableXfmrEmtTemplate(TemplateDefinition):
    """
    VeraGrid EMT template matching PSCAD ``tsat21`` / ``satreac`` (saturable transformer/reactor).
    """

    __slots__ = ()

    def __init__(self, vf: VarFactory) -> None:
        """
        Initialize PSCAD saturable transformer/reactor EMT template parameters.

        :param vf: EMT variable factory.
        """
        super().__init__(
            vf,
            params=[
                TemplateProp(name="l_unsat_pu", units="pu", descr="Unsaturated magnetizing inductance.", tpe=float, value=10.0),
                TemplateProp(name="l_sat_pu", units="pu", descr="Saturated air-core inductance.", tpe=float, value=0.2),
                TemplateProp(name="psi_knee_pu", units="pu", descr="Saturation knee flux linkage.", tpe=float, value=1.15),
                TemplateProp(name="name", units="", descr="Name of the EMT model.", tpe=str, value="pscad_tsat21_emt"),
            ],
        )

    def eval(self) -> EmtModelTemplate:
        """
        Materialize the ``EmtModelTemplate`` for PSCAD ``tsat21``.

        :return: Configured ``EmtModelTemplate``.
        """
        return get_pscad_saturable_xfmr_emt_template(
            vf=self.vf,
            l_unsat_pu=float(self.get_value("l_unsat_pu")),
            l_sat_pu=float(self.get_value("l_sat_pu")),
            psi_knee_pu=float(self.get_value("psi_knee_pu")),
            name=str(self.get_value("name")),
        )


def get_pscad_saturable_xfmr_emt_template(vf: VarFactory,
                                          l_unsat_pu: float = 10.0,
                                          l_sat_pu: float = 0.2,
                                          psi_knee_pu: float = 1.15,
                                          name: str = "pscad_tsat21_emt") -> EmtModelTemplate:
    """
    Build a three-phase nonlinear saturable magnetizing branch matching PSCAD ``tsat21``.

    :param vf: EMT variable factory.
    :param l_unsat_pu: Unsaturated inductance in pu.
    :param l_sat_pu: Saturated inductance in pu.
    :param psi_knee_pu: Knee flux linkage in pu.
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

    psi_a: Var = vf.add_var(name="psi_A")
    psi_b: Var = vf.add_var(name="psi_B")
    psi_c: Var = vf.add_var(name="psi_C")
    dpsi_a: Var = vf.add_diff_var(name="d_psi_A", base_var=psi_a)
    dpsi_b: Var = vf.add_diff_var(name="d_psi_B", base_var=psi_b)
    dpsi_c: Var = vf.add_diff_var(name="d_psi_C", base_var=psi_c)

    inv_lu: Var = vf.add_var(name="inv_Lu")
    inv_ls: Var = vf.add_var(name="inv_Ls")
    psi_k: Var = vf.add_var(name="psi_knee")

    templ.block.event_dict[inv_lu] = vf.add_const(1.0 / max(float(l_unsat_pu), 1e-4))
    templ.block.event_dict[inv_ls] = vf.add_const(1.0 / max(float(l_sat_pu), 1e-4))
    templ.block.event_dict[psi_k] = vf.add_const(max(float(psi_knee_pu), 0.1))

    # Smooth saturation excess current: inv_Lu * psi + inv_Ls * (psi - sat(psi, -psi_k, psi_k)).
    i_sat_a = inv_lu * psi_a + inv_ls * (psi_a - sym.hard_sat(psi_a, -psi_k, psi_k))
    i_sat_b = inv_lu * psi_b + inv_ls * (psi_b - sym.hard_sat(psi_b, -psi_k, psi_k))
    i_sat_c = inv_lu * psi_c + inv_ls * (psi_c - sym.hard_sat(psi_c, -psi_k, psi_k))

    templ.block.in_vars = [v_a, v_b, v_c]
    templ.block.state_vars = [psi_a, psi_b, psi_c]
    templ.block.diff_vars = [dpsi_a, dpsi_b, dpsi_c]
    templ.block.state_eqs = [v_a, v_b, v_c]
    templ.block.algebraic_vars = [i_a, i_b, i_c]
    templ.block.algebraic_eqs = [
        i_a + i_sat_a,
        i_b + i_sat_b,
        i_c + i_sat_c,
    ]
    templ.block.out_vars = [i_a, i_b, i_c]

    ext_map: Dict[VarPowerFlowReferenceType, Var | None] = dict()
    ext_map[VarPowerFlowReferenceType.v_A] = v_a
    ext_map[VarPowerFlowReferenceType.v_B] = v_b
    ext_map[VarPowerFlowReferenceType.v_C] = v_c
    ext_map[VarPowerFlowReferenceType.i_A] = i_a
    ext_map[VarPowerFlowReferenceType.i_B] = i_b
    ext_map[VarPowerFlowReferenceType.i_C] = i_c
    templ.block.external_mapping = ext_map
    templ.block.init_eqs = {
        psi_a: sym.Const(0.0),
        psi_b: sym.Const(0.0),
        psi_c: sym.Const(0.0),
        i_a: sym.Const(0.0),
        i_b: sym.Const(0.0),
        i_c: sym.Const(0.0),
    }
    return templ
