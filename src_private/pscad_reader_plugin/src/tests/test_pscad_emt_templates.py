# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from pathlib import Path

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from pscad_reader_plugin.pscad_to_veragrid import pscad_to_veragrid
from VeraGridEngine.Simulations.EMT.emt_driver import EmtSimulationDriver
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.api import power_flow
from VeraGridEngine.enumerations import EmtInitializationMethod
from pscad_reader_plugin.templates import (
    PscadArresterEmtTemplate,
    PscadBatteryEmtTemplate,
    PscadCFilterEmtTemplate,
    PscadDieselEngineEmtTemplate,
    PscadExcAc1aEmtTemplate,
    PscadExcSt1aEmtTemplate,
    PscadFaultEmtTemplate,
    PscadFixedLoadEmtTemplate,
    PscadHydroGov1EmtTemplate,
    PscadIndMachineEmtTemplate,
    PscadMmcEmtTemplate,
    PscadPassiveRlcEmtTemplate,
    PscadPeSwitchEmtTemplate,
    PscadPmMachineEmtTemplate,
    PscadPss1aEmtTemplate,
    PscadPvSourceEmtTemplate,
    PscadSaturableXfmrEmtTemplate,
    PscadSixPulseBridgeEmtTemplate,
    PscadSource3EmtTemplate,
    PscadSvcEmtTemplate,
    PscadSyncMachineEmtTemplate,
    PscadThermalGov1EmtTemplate,
    PscadWindTurbineEmtTemplate,
    PscadXfmr3p2wEmtTemplate,
    build_pscad_diff_pole_block,
    build_pscad_gain_block,
    build_pscad_hard_limit_block,
    build_pscad_integrator_block,
    build_pscad_lead_lag_block,
    build_pscad_pi_controller_block,
    build_pscad_pll_block,
    build_pscad_pwm_block,
    build_pscad_real_pole_block,
    build_pscad_sumjct_block,
)


def test_pscad_emt_template_definitions_eval() -> None:
    """
    Verify that all PSCAD EMT TemplateDefinition classes evaluate to valid EmtModelTemplate instances.
    """
    vf = VarFactory()
    template_classes = [
        PscadSource3EmtTemplate,
        PscadFixedLoadEmtTemplate,
        PscadPassiveRlcEmtTemplate,
        PscadSyncMachineEmtTemplate,
        PscadIndMachineEmtTemplate,
        PscadPmMachineEmtTemplate,
        PscadXfmr3p2wEmtTemplate,
        PscadSaturableXfmrEmtTemplate,
        PscadExcSt1aEmtTemplate,
        PscadExcAc1aEmtTemplate,
        PscadHydroGov1EmtTemplate,
        PscadThermalGov1EmtTemplate,
        PscadDieselEngineEmtTemplate,
        PscadPss1aEmtTemplate,
        PscadBatteryEmtTemplate,
        PscadPvSourceEmtTemplate,
        PscadWindTurbineEmtTemplate,
        PscadPeSwitchEmtTemplate,
        PscadSixPulseBridgeEmtTemplate,
        PscadMmcEmtTemplate,
        PscadSvcEmtTemplate,
        PscadFaultEmtTemplate,
        PscadCFilterEmtTemplate,
        PscadArresterEmtTemplate,
    ]
    for cls in template_classes:
        tdef = cls(vf)
        emt = tdef.eval()
        assert emt is not None
        assert len(emt.block.state_vars) == len(emt.block.state_eqs)
        assert len(emt.block.state_vars) == len(emt.block.diff_vars)
        assert len(emt.block.algebraic_vars) == len(emt.block.algebraic_eqs)
        assert len(emt.block.out_vars) > 0


def test_pscad_csmf_control_blocks() -> None:
    """
    Verify that PSCAD CSMF control blocks build valid symbolic equations.
    """
    vf = VarFactory()
    u = vf.add_var(name="u_ctrl")
    va = vf.add_var(name="va_pll")
    vb = vf.add_var(name="vb_pll")
    vc = vf.add_var(name="vc_pll")

    blocks = [
        build_pscad_real_pole_block(vf, u),
        build_pscad_lead_lag_block(vf, u),
        build_pscad_diff_pole_block(vf, u),
        build_pscad_integrator_block(vf, u),
        build_pscad_pi_controller_block(vf, u),
        build_pscad_gain_block(vf, u),
        build_pscad_sumjct_block(vf, u, va),
        build_pscad_hard_limit_block(vf, u),
        build_pscad_pwm_block(vf, u, va),
        build_pscad_pll_block(vf, va, vb, vc),
    ]
    for blk in blocks:
        assert len(blk.state_vars) == len(blk.state_eqs)
        assert len(blk.algebraic_vars) == len(blk.algebraic_eqs)
        assert len(blk.out_vars) > 0


def test_pscad_import_attaches_emt_models(tmp_path: Path) -> None:
    """
    Verify that importing a PSCAD .pscx case attaches matching EMT models to devices.
    """
    pscx_xml = """<project name="emt_attach_test" Target="EMTDC" version="5.0.2" schema="">
  <definitions>
    <Definition classid="UserCmpDefn" name="Main">
      <schematic classid="UserCanvas">
        <User classid="UserCmp" name="Src" defn="master:source_3" id="1" x="108" y="180" orient="0">
          <paramlist>
            <param name="Name" value="S1" />
            <param name="View" value="1" />
            <param name="Vm" value="110.0 [kV]" />
          </paramlist>
        </User>
        <Wire classid="WireOrthogonal" id="2" x="144" y="180">
          <vertex x="0" y="0" />
          <vertex x="36" y="0" />
        </Wire>
        <User classid="UserCmp" name="Ld" defn="master:fixed_load" id="3" x="180" y="198" orient="0">
          <paramlist>
            <param name="Name" value="L1" />
            <param name="PO" value="5.0 [MW]" />
            <param name="QO" value="1.0 [MVAR]" />
          </paramlist>
        </User>
      </schematic>
    </Definition>
  </definitions>
</project>
"""
    pscx_path = tmp_path / "emt_attach_test.pscx"
    pscx_path.write_text(pscx_xml, encoding="utf-8")

    grid = pscad_to_veragrid(str(pscx_path))
    assert grid is not None
    assert len(grid.generators) == 1
    assert len(grid.loads) == 1
    assert grid.generators[0].emt_model is not None
    assert grid.loads[0].emt_model is not None
    assert grid.buses[0].emt_model is not None

    pf_res = power_flow(grid)
    assert pf_res.converged
    opts = EmtOptions(
        time_step=1e-4,
        simulation_time=0.002,
        initialization_method=EmtInitializationMethod.ConsistentNewton,
    )
    drv = EmtSimulationDriver(grid=grid, options=opts, pf_results=pf_res)
    drv.run()
    assert drv.results is not None
    assert drv.results.values.shape[0] == 21
    assert len(drv.logger.entries) == 0
