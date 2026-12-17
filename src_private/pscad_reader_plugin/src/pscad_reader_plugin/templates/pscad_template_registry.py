# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import math
from typing import Dict, Optional

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from pscad_reader_plugin.pscad_units import parse_pscad_float
from pscad_reader_plugin.templates.pscad_exciters_govs_pss_emt import (
    get_pscad_diesel_engine_emt_template,
    get_pscad_excac1a_emt_template,
    get_pscad_excst1a_emt_template,
    get_pscad_hydro_gov1_emt_template,
    get_pscad_pss1a_emt_template,
    get_pscad_thermal_gov1_emt_template,
)
from pscad_reader_plugin.templates.pscad_loads_emt import (
    get_pscad_fixed_load_emt_template,
    get_pscad_passive_rlc_emt_template,
)
from pscad_reader_plugin.templates.pscad_machines_emt import (
    get_pscad_ind_machine_emt_template,
    get_pscad_pm_machine_emt_template,
    get_pscad_sync_machine_emt_template,
)
from pscad_reader_plugin.templates.pscad_power_electronics_emt import (
    get_pscad_mmc_emt_template,
    get_pscad_peswitch_emt_template,
    get_pscad_six_pulse_bridge_emt_template,
    get_pscad_svc_emt_template,
)
from pscad_reader_plugin.templates.pscad_protection_faults_emt import (
    get_pscad_arrester_emt_template,
    get_pscad_cfilter_emt_template,
    get_pscad_fault_emt_template,
)
from pscad_reader_plugin.templates.pscad_renewables_emt import (
    get_pscad_battery_emt_template,
    get_pscad_pv_source_emt_template,
    get_pscad_wind_turbine_emt_template,
)
from pscad_reader_plugin.templates.pscad_sources_emt import get_pscad_source3_emt_template
from pscad_reader_plugin.templates.pscad_transformers_emt import (
    get_pscad_saturable_xfmr_emt_template,
    get_pscad_xfmr_3p2w_emt_template,
)


def build_pscad_emt_template(defn_ref: str,
                             vf: VarFactory,
                             params: Dict[str, str],
                             freq_hz: float = 60.0,
                             substitutions: Optional[Dict[str, str]] = None,
                             name: str = "") -> Optional[EmtModelTemplate]:
    """
    Create the VeraGrid ``EmtModelTemplate`` matching a PSCAD component definition and parameters.

    :param defn_ref: PSCAD definition reference (e.g. ``"master:source_3"``).
    :param vf: EMT variable factory.
    :param params: PSCAD component parameter dictionary.
    :param freq_hz: System nominal frequency in Hz.
    :param substitutions: Optional global substitutions dictionary.
    :param name: Optional model instance name.
    :return: Configured ``EmtModelTemplate`` or ``None`` if unsupported.
    """
    short: str = defn_ref.split(":", 1)[1] if ":" in defn_ref else defn_ref
    key: str = short.lower().replace("-", "_")
    model_name: str = name if len(name) > 0 else "pscad_" + key

    if key in ("source_3", "source3", "source3r", "source_1", "source1"):
        v_ll: float = parse_pscad_float(params.get("Vm", params.get("Vbase", "230.0")), default=230.0, target_unit="kV", default_unit="kV", substitutions=substitutions)
        v_pu: float = parse_pscad_float(params.get("Vpu", "1.0"), default=1.0, substitutions=substitutions)
        ph_deg: float = parse_pscad_float(params.get("Ph", params.get("PhT", "0.0")), default=0.0, target_unit="deg", default_unit="deg", substitutions=substitutions)
        f_val: float = parse_pscad_float(params.get("f", params.get("F", str(freq_hz))), default=freq_hz, target_unit="Hz", default_unit="Hz", substitutions=substitutions)
        r_val: float = parse_pscad_float(params.get("R", params.get("R1p", params.get("R1s", "1.0"))), default=1.0, target_unit="ohm", default_unit="ohm", substitutions=substitutions)
        l_val: float = parse_pscad_float(params.get("L1p", "0.01"), default=0.01, target_unit="H", default_unit="H", substitutions=substitutions)
        return get_pscad_source3_emt_template(
            vf=vf,
            v_ll_kv=v_ll,
            v_pu=v_pu,
            phase_deg=ph_deg,
            freq_hz=f_val,
            r_ohm=r_val,
            l_h=l_val,
            name=model_name,
        )
    elif key in ("fixed_load", "fixed_load1"):
        mult: float = 3.0 if key == "fixed_load" else 1.0
        p_mw: float = mult * parse_pscad_float(params.get("PO", "10.0"), default=10.0, target_unit="W", default_unit="MW", substitutions=substitutions) / 1e6
        q_mvar: float = mult * parse_pscad_float(params.get("QO", "2.5"), default=2.5, target_unit="var", default_unit="Mvar", substitutions=substitutions) / 1e6
        vbo: float = parse_pscad_float(params.get("VBO", "132.79"), default=132.79, target_unit="kV", default_unit="kV", substitutions=substitutions)
        v_ll = vbo * math.sqrt(3.0) if key == "fixed_load" else vbo
        np_val: float = parse_pscad_float(params.get("NP", "2.0"), default=2.0, substitutions=substitutions)
        nq_val: float = parse_pscad_float(params.get("NQ", "2.0"), default=2.0, substitutions=substitutions)
        return get_pscad_fixed_load_emt_template(
            vf=vf,
            p_3ph_mw=p_mw,
            q_3ph_mvar=q_mvar,
            v_ll_kv=v_ll,
            np_exp=np_val,
            nq_exp=nq_val,
            name=model_name,
        )
    elif key in ("resistor", "inductor", "capacitor", "varrlc", "yload", "dload"):
        r_ohm: float = parse_pscad_float(params.get("R", params.get("Ra", "1e6")), default=1e6, target_unit="ohm", default_unit="ohm", substitutions=substitutions)
        l_h: float = parse_pscad_float(params.get("L", params.get("La", "1e6")), default=1e6, target_unit="H", default_unit="H", substitutions=substitutions)
        c_f: float = parse_pscad_float(params.get("C", params.get("Ca", "1e-9")), default=1e-9, target_unit="F", default_unit="uF", substitutions=substitutions)
        return get_pscad_passive_rlc_emt_template(
            vf=vf,
            r_ohm=r_ohm,
            l_h=l_h,
            c_f=c_f,
            name=model_name,
        )
    elif key == "sync_machine":
        smva: float = parse_pscad_float(params.get("Smva", params.get("MVA", "100.0")), default=100.0, target_unit="MVA", default_unit="MVA", substitutions=substitutions)
        h_s: float = parse_pscad_float(params.get("H", "3.5"), default=3.5, substitutions=substitutions)
        d_pu: float = parse_pscad_float(params.get("D", "0.05"), default=0.05, substitutions=substitutions)
        ra_pu: float = parse_pscad_float(params.get("Ra", "0.003"), default=0.003, substitutions=substitutions)
        xd_pu: float = parse_pscad_float(params.get("Xd", "1.8"), default=1.8, substitutions=substitutions)
        xq_pu: float = parse_pscad_float(params.get("Xq", "1.7"), default=1.7, substitutions=substitutions)
        xdp_pu: float = parse_pscad_float(params.get("Xdp", "0.3"), default=0.3, substitutions=substitutions)
        td0p_s: float = parse_pscad_float(params.get("Td0p", "6.0"), default=6.0, substitutions=substitutions)
        return get_pscad_sync_machine_emt_template(
            vf=vf,
            smva=smva,
            freq_hz=freq_hz,
            h_s=h_s,
            d_pu=d_pu,
            ra_pu=ra_pu,
            xd_pu=xd_pu,
            xq_pu=xq_pu,
            xdp_pu=xdp_pu,
            td0p_s=td0p_s,
            name=model_name,
        )
    elif key in ("ind_machine", "wound_rotor_im"):
        return get_pscad_ind_machine_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key == "pm_machine":
        return get_pscad_pm_machine_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key in ("xfmr_3p2w", "xfmr_2w", "umec_xfmr_2w"):
        tmva: float = parse_pscad_float(params.get("Tmva", "100.0"), default=100.0, target_unit="MVA", default_unit="MVA", substitutions=substitutions)
        v1_kv: float = parse_pscad_float(params.get("V1", "230.0"), default=230.0, target_unit="kV", default_unit="kV", substitutions=substitutions)
        v2_kv: float = parse_pscad_float(params.get("V2", "110.0"), default=110.0, target_unit="kV", default_unit="kV", substitutions=substitutions)
        xl_pu: float = parse_pscad_float(params.get("Xl", "0.1"), default=0.1, substitutions=substitutions)
        cul_pu: float = parse_pscad_float(params.get("CuL", "0.005"), default=0.005, substitutions=substitutions)
        return get_pscad_xfmr_3p2w_emt_template(
            vf=vf,
            tmva=tmva,
            v1_kv=v1_kv,
            v2_kv=v2_kv,
            xl_pu=xl_pu,
            cul_pu=cul_pu,
            freq_hz=freq_hz,
            name=model_name,
        )
    elif key in ("tsat21", "satreac"):
        return get_pscad_saturable_xfmr_emt_template(vf=vf, name=model_name)
    elif key == "battery":
        return get_pscad_battery_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key == "photovoltaic_source":
        return get_pscad_pv_source_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key in ("wind_turbine", "windturb"):
        return get_pscad_wind_turbine_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key in ("peswitch", "diode", "thyristor", "igbt"):
        return get_pscad_peswitch_emt_template(vf=vf, name=model_name)
    elif key in ("g6p200", "g6p200_2"):
        return get_pscad_six_pulse_bridge_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key == "mmc":
        return get_pscad_mmc_emt_template(vf=vf, freq_hz=freq_hz, name=model_name)
    elif key == "svc400":
        return get_pscad_svc_emt_template(vf=vf, name=model_name)
    elif key in ("tpflt", "tfaultn"):
        return get_pscad_fault_emt_template(vf=vf, name=model_name)
    elif key == "cfilter":
        return get_pscad_cfilter_emt_template(vf=vf, name=model_name)
    elif key == "arrester":
        return get_pscad_arrester_emt_template(vf=vf, name=model_name)
    elif key in ("excst1a", "excst2a", "excst3a", "excst4b", "excst5b", "excst6b", "excst7b", "excst8c", "excst9c", "excst10c", "scrx19"):
        return get_pscad_excst1a_emt_template(vf=vf, name=model_name)
    elif key in ("excac1a", "excac2a", "excac3a", "excac4a", "excac5a", "excac6a", "excac7b", "excac8b", "excac9c", "excac10c", "excac11c"):
        return get_pscad_excac1a_emt_template(vf=vf, name=model_name)
    elif key in ("h_gov1_1", "h_gov2_1", "h_gov3_1", "hgov18", "hgov90"):
        return get_pscad_hydro_gov1_emt_template(vf=vf, name=model_name)
    elif key in ("t_gov1_1", "t_gov2_1", "t_gov3_1", "t_gov4_1", "t_gov5_1"):
        return get_pscad_thermal_gov1_emt_template(vf=vf, name=model_name)
    elif key == "dieseleng":
        return get_pscad_diesel_engine_emt_template(vf=vf, name=model_name)
    elif key in ("pss1a", "pss2b", "pss3b", "pss4b"):
        return get_pscad_pss1a_emt_template(vf=vf, name=model_name)
    else:
        return None
