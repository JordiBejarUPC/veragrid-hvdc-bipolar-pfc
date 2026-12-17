# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Verify bulk international-standard RMS templates instantiate cleanly."""
from __future__ import annotations

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Templates.Rms.common.voltage_source_template import build_thevenin_voltage_source
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_load_rms_template
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from sav_reader_plugin.dyr_models.dyr_parser import parse_dyr_plugin as parse_dyr
from sav_reader_plugin.dyr_models.dyr_to_veragrid import dynamic_binding
from sav_reader_plugin.rms_templates import PluginStandardModel
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid as _core_psse_to_veragrid
from sav_reader_plugin.dyr_models.dyr_to_veragrid import apply_plugin_dyr
from sav_reader_plugin.dyr_models.dyr_library_schemas import (
    _build_library_model_schemas,
    _build_library_user_model_schemas,
)
from sav_reader_plugin.dyr_models.dyr_to_veragrid import _build_any_standard_template as build_international_standard_template
from VeraGridEngine.enumerations import (
    InternationalStandardModel,
    RmsInitializationMethod,
    RmsProblemTypes,
)
from tests.FileFormats.PSSe.test_psse_auxiliary_conversion import make_raw_case


BULK_MODELS: tuple[InternationalStandardModel, ...] = (
    PluginStandardModel.CSVGN3,
    PluginStandardModel.CSVGN4,
    PluginStandardModel.CSVGN5,
    PluginStandardModel.CSVGN6,
    PluginStandardModel.CSTATT,
    PluginStandardModel.CSTCNT,
    PluginStandardModel.HICOFCTU,
    PluginStandardModel.SVSMO3T2,
    PluginStandardModel.ABBSVC2,
    PluginStandardModel.CHSVCT2,
    PluginStandardModel.SWSHNT2,
    PluginStandardModel.SWSAXBU1,
    PluginStandardModel.CSMEST,
    PluginStandardModel.CDSMS1,
    PluginStandardModel.GENDCO,
    PluginStandardModel.FRECHG,
    PluginStandardModel.PLBVF1,
    PluginStandardModel.MCREPWU1,
    PluginStandardModel.NRCGP3U,
    PluginStandardModel.AC8BBU2,
    PluginStandardModel.ST2CU,
    PluginStandardModel.ST3CU,
    PluginStandardModel.EX2000,
    PluginStandardModel.EXELI,
    PluginStandardModel.EXNEBB,
    PluginStandardModel.EXST3,
    PluginStandardModel.IVOEX,
    PluginStandardModel.OEX12T,
    PluginStandardModel.REXSY1,
    PluginStandardModel.REXSYS,
    PluginStandardModel.URHIDT,
    PluginStandardModel.PSS4CU,
    PluginStandardModel.PSS5CU,
    PluginStandardModel.SYNAXBU1,
    PluginStandardModel.BASOELU2,
    PluginStandardModel.OEL3CU,
    PluginStandardModel.OEL4CU,
    PluginStandardModel.OEL5CU1,
    PluginStandardModel.UEL2,
    PluginStandardModel.CRCMGV,
    PluginStandardModel.GAST2ADU,
    PluginStandardModel.GASTWDD,
    PluginStandardModel.GOVSTEAMEUU,
    PluginStandardModel.HYGOVM,
    PluginStandardModel.HYGOVT,
    PluginStandardModel.HYG3,
    PluginStandardModel.H6E1,
    PluginStandardModel.HYGOVR1HU,
    PluginStandardModel.HYGOVWU,
    PluginStandardModel.HYG3HU,
    PluginStandardModel.H6E1HU,
    PluginStandardModel.PWTBD1,
    PluginStandardModel.SGT2E1,
    PluginStandardModel.SGT8HM1,
    PluginStandardModel.SGT8HS1,
    PluginStandardModel.SITGT1,
    PluginStandardModel.TURCZT,
    PluginStandardModel.URCSCT,
    PluginStandardModel.URGS3T,
    PluginStandardModel.PVGU1,
    PluginStandardModel.PVEU1,
    PluginStandardModel.PANELU1,
    PluginStandardModel.IRRADU1,
    PluginStandardModel.REGCAU2,
    PluginStandardModel.REGCBU1,
    PluginStandardModel.REECDU1,
    PluginStandardModel.WTDTBU1,
    PluginStandardModel.WTPTBU1,
    PluginStandardModel.REPCCU,
    PluginStandardModel.PLNTBU1,
    PluginStandardModel.REAX3BU1,
    PluginStandardModel.REAX4BU1,
    PluginStandardModel.CDVAR7U1,
    PluginStandardModel.WTGWGOAU,
    PluginStandardModel.WTGIBFFRAU,
    PluginStandardModel.WT1G1,
    PluginStandardModel.WT3G2,
    PluginStandardModel.WT4G2,
    PluginStandardModel.WT4E2,
    PluginStandardModel.WT12A1U_B,
    PluginStandardModel.SMAGFWU1,
    PluginStandardModel.GEWTG,
    PluginStandardModel.GEWT2MU1,
    PluginStandardModel.GEWTARU1,
    PluginStandardModel.GEWTECU1,
    PluginStandardModel.GEWTGCU1,
    PluginStandardModel.GEWTGDU1,
    PluginStandardModel.GEWTPTU1,
    PluginStandardModel.CDC1T,
    PluginStandardModel.CDC4T,
    PluginStandardModel.CDC6T,
    PluginStandardModel.CDC6TA,
    PluginStandardModel.CDC7T,
    PluginStandardModel.CDCABT,
    PluginStandardModel.CEEL2T,
    PluginStandardModel.CEELRIT,
    PluginStandardModel.CEELT,
    PluginStandardModel.CHIGATT,
    PluginStandardModel.CHVDC2U1,
    PluginStandardModel.CMDWAST,
    PluginStandardModel.CMDWS2T,
    PluginStandardModel.CMFORDT,
    PluginStandardModel.MTDC1T,
    PluginStandardModel.MTDC2T,
    PluginStandardModel.MTDC3T,
    PluginStandardModel.HVDCPL1,
    PluginStandardModel.VSCDCT,
    PluginStandardModel.VHVDC1U,
    PluginStandardModel.HVDCLIGHT1,
    PluginStandardModel.CLOD,
    PluginStandardModel.CMLD_DG,
    PluginStandardModel.EXTL,
    PluginStandardModel.ACMTBLU1,
    PluginStandardModel.DLSH,
    PluginStandardModel.LDS3,
    PluginStandardModel.LDSH,
    PluginStandardModel.FRQDCAT,
    PluginStandardModel.VTGDCAT,
    PluginStandardModel.CIROS1,
    PluginStandardModel.DISTR1,
    PluginStandardModel.DPDTR1,
    PluginStandardModel.RXR1,
    PluginStandardModel.SCGAP2,
    PluginStandardModel.SLLP1,
    PluginStandardModel.SLNOS1,
    PluginStandardModel.SLYPN1,
    PluginStandardModel.TIOCR1,
    PluginStandardModel.LOEXR1T,
    PluginStandardModel.VPERHZU1,
    PluginStandardModel.OLPS1T,
    PluginStandardModel.OLPS3T,
    PluginStandardModel.OLTC1T,
    PluginStandardModel.OLTC3T,
    PluginStandardModel.VFT1,
    PluginStandardModel.CRANIT,
    PluginStandardModel.SAT2T,
    PluginStandardModel.SWCAPT,
)


def psse_to_veragrid(case, logger=None):
    dyr_docs = list(case.dyr_files)
    case.dyr_files = list()
    try:
        grid = _core_psse_to_veragrid(case, logger=logger)
        if dyr_docs:
            apply_plugin_dyr(case, grid, dyr_docs, logger)
        return grid
    finally:
        case.dyr_files = dyr_docs


def test_bulk_rms_templates_build_cleanly() -> None:
    """Every newly added RMS template builds a valid template block."""
    for model in BULK_MODELS:
        vf: VarFactory = VarFactory()
        template: RmsModelTemplate = build_international_standard_template(
            model=model,
            vf=vf,
            name=model.name,
        )
        assert isinstance(template, RmsModelTemplate), model.name
        assert template.block is not None, model.name


def test_all_v35_library_schemas_bind_and_build() -> None:
    """Every v35 library standard and user schema resolves a dynamic binding and builds a template."""
    std_names: list[str] = list(_build_library_model_schemas().keys())
    usr_names: list[str] = list(_build_library_user_model_schemas().keys())
    all_names: list[str] = sorted(set(std_names + usr_names))
    assert len(all_names) == 228
    for model_name in all_names:
        binding = dynamic_binding(model_name)
        assert binding is not None, model_name
        if binding.standard is not None:
            vf: VarFactory = VarFactory()
            template: RmsModelTemplate = build_international_standard_template(
                model=binding.standard,
                vf=vf,
                name=model_name,
            )
            assert isinstance(template, RmsModelTemplate), model_name
            assert template.block is not None, model_name
        else:
            pass


def test_end_to_end_dyr_conversion_across_categories() -> None:
    """Representative DYR records across all categories convert end-to-end to CONVERTED."""
    samples: tuple[str, ...] = (
        # Machine + newly wired exciter & governor
        (
            "1 'GENROU' '01' 6.0 0.05 0.5 0.05 3.5 0.5 1.8 1.7 0.3 0.5 0.2 0.1 0.1 0.3 /\n"
            "1 'EXELI' '01' 0.02 0.02 0.05 100.0 10.0 1.0 1.0 -5.0 5.0 0.05 5.0 0.0 0.0 0.1 0.1 0.1 /\n"
            "1 'SITGT1' '01' 0.05 0.1 -0.1 0.1 -0.1 1.0 0.0 0.1 0.2 2.0 1.0 0.3 1.0 0.0 1.0 0.0 /\n"
        ),
        # Standalone compensator (CSVGN5)
        "1 'CSVGN5' '01' 0 0 0.02 1.0 0.0 0.02 0.0 0.0 100.0 0.03 1.0 100.0 -100.0 -1.0 0.02 0.0 /\n",
        # Standalone storage (CSMEST: 1 ICON, 20 CONs)
        "1 'CSMEST' '01' 0 " + ' '.join('1.0' for _ in range(20)) + " /\n",
        # Renewable converter + electrical control (WT4G2 + WT4E2)
        (
            "1 'WT4G2' '01' 0.02 0.02 0.9 0.4 0.5 1.2 1.2 0.5 0.02 /\n"
            "1 'WT4E2' '01' 0 0 0 0 " + ' '.join('0.1' for _ in range(34)) + " /\n"
        ),
        # Load model (EXTLBL)
        "1 'EXTLBL' '01' 1.0 1.2 0.8 1.0 0.5 -0.5 /\n",
        # Relay (DLSHBL)
        "1 'DLSHBL' '01' 59.3 0.1 0.1 59.0 0.1 0.1 58.7 0.1 0.1 0.05 0.0 0.0 0.0 /\n",
    )
    for dyr_text in samples:
        case: PsseCircuit = make_raw_case()
        case.REV = 35
        parsed = parse_dyr(dyr_text, version=35)
        assert case.add_auxiliary(parsed)
        grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
        assert grid is not None
        assert len(case.conversion_report.entries) > 0
        assert all(
            entry.status is PsseConversionStatus.CONVERTED
            for entry in case.conversion_report.entries
        ), [(e.status, e.message) for e in case.conversion_report.entries]


def test_rms_simulation_runs_after_dyr_conversion() -> None:
    """Verify power flow + RMS time-domain simulation initializes and converges on converted DYR."""
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    dyr_text: str = (
        "1 'GENROU' '01' 6.0 0.05 0.5 0.05 3.5 0.5 1.8 1.7 0.3 0.5 0.2 0.1 0.1 0.3 /\n"
        "1 'EXELI' '01' 0.02 0.02 0.05 100.0 10.0 1.0 1.0 -5.0 5.0 0.05 5.0 0.0 0.0 0.1 0.1 0.1 /\n"
        "1 'SITGT1' '01' 0.05 0.1 -0.1 0.1 -0.1 1.0 0.0 0.1 0.2 2.0 1.0 0.3 1.0 0.0 1.0 0.0 /\n"
    )
    assert case.add_auxiliary(parse_dyr(dyr_text, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert all(e.status is PsseConversionStatus.CONVERTED for e in case.conversion_report.entries)
    grid.add_load(grid.buses[1], gce.Load(name='load', P=20.0, Q=5.0))
    reference: gce.Generator = gce.Generator(name='reference', P=0.0, r1=0.01, x1=0.1)
    grid.add_generator(grid.buses[0], reference)
    for bus in grid.buses:
        if bus.rms_model.empty():
            initialize_bus_rms(bus, vf=grid.var_factory)
        else:
            pass
    set_rms_model(reference, build_thevenin_voltage_source(grid.var_factory, 0.01, 0.1).block, grid.var_factory)
    set_rms_model(grid.lines[0], get_line_rms_template(grid.var_factory).block, grid.var_factory)
    set_rms_model(grid.loads[0], get_load_rms_template(grid.var_factory).block, grid.var_factory)
    pf_res = gce.power_flow(grid, gce.PowerFlowOptions(), scn_idx=0)
    assert pf_res.converged
    group: gce.RmsEventsGroup = gce.RmsEventsGroup(name="steady state")
    grid.add_rms_events_group(group)
    driver: RmsSimulationDriver = RmsSimulationDriver(
        grid,
        gce.RmsOptions(
            time_step=0.005,
            simulation_time=0.05,
            initialization_method=RmsInitializationMethod.Explicit,
            problem_type=RmsProblemTypes.PowerBalanceVectorized,
            verbose=0,
        ),
        pf_results=pf_res,
    )
    driver.run()
    assert driver.logger.error_count() == 0, str(driver.logger)
    assert driver.results.well_initialized[0] and driver.results.converged[0]
