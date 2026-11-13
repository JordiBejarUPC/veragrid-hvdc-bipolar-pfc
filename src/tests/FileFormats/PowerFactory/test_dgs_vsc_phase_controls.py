"""Native Vac-phi/Vdc-phi selectors and physical bipolar DC voltage bases."""
import hashlib
import json
import math
from pathlib import Path

import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import ElmVsc, ElmVscmono, StaPqmea
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import (
    DynamicModelImport, _DgsRmsMeasurementSpec, _DgsRmsMeasurementConnection,
)
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var, Const
from VeraGridEngine.IO.dgs.dgs_to_veragrid import _get_native_vsc_controls, dgs_to_circuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ConverterControlType, DynamicSimulationMode, RmsPhysicalMeterKind, VarPowerFlowReferenceType

DATA = Path(__file__).resolve().parents[4]/'trunk/power_factory_validation/dgs_contract_variants/data/native_vsc_phase_controls_pf2024'


@pytest.mark.parametrize('kind', [ElmVsc, ElmVscmono])
@pytest.mark.parametrize('mode,voltage_control', [(0,ConverterControlType.Vm_ac),(1,ConverterControlType.Vm_dc)])
def test_native_terminal_phase_contract_uses_configured_degrees(kind,mode,voltage_control):
    source = kind()
    source.i_acdc, source.usetp, source.usetpdc, source.phisetp = mode, 1.02, .974, -30.
    controls = _get_native_vsc_controls(source,Logger())
    assert controls == (voltage_control,1.02 if mode==0 else .974,
                        ConverterControlType.Va_ac,pytest.approx(-math.pi/6),True)


@pytest.mark.parametrize('kind', [ElmVsc, ElmVscmono])
def test_missing_phase_setpoint_does_not_silently_assume_zero(kind):
    source = kind.parse_line('1;0',{'FID':0,'i_acdc':1})
    assert source.phisetp is None
    logger = Logger()
    assert not _get_native_vsc_controls(source,logger)[-1]
    assert any('not represented exactly' in entry.msg for entry in logger.entries)


def test_native_phase_fixture_keeps_original_bytes_and_selector_evidence():
    manifest = json.loads((DATA/'manifest.json').read_text())
    record = manifest['files'][0]
    assert hashlib.sha256((DATA/record['file']).read_bytes()).hexdigest() == record['sha256']
    source = DgsCircuit()
    source.parse_dgs(str(DATA/record['file']))
    offshore = next(row for row in source.elmvscs if row.loc_name=='Conv_Offshore')
    assert offshore.i_acdc == 0 and offshore.phisetp == 0.
    oracle = json.loads((DATA/'native_control_reference.json').read_text())
    project = next(item for item in oracle['projects'] if 'Offshore' in item['project'])
    native = next(item for item in project['converters'] if item['name']=='Conv_Offshore')
    assert native['attributes']['i_acdc']['description'].startswith('Control mode:Vac-phi:Vdc-phi:PWM-phi:')
    assert native['attributes']['phisetp']['unit'] == 'deg'


def test_native_bipolar_dc_target_is_converted_to_pole_bus_base():
    grid = dgs_to_circuit(str(DATA/'vsc_complete_measurements.dgs'),use_dynamic_information=False)
    offshore,onshore = (next(device for device in grid.vsc_devices if device.name==name)
                        for name in ('Conv_Offshore','Conv_Onshore'))
    assert offshore.active and onshore.active
    assert offshore.control1 == ConverterControlType.Vm_ac
    assert offshore.control2 == ConverterControlType.Va_ac
    assert onshore.control1_val == pytest.approx(.974*300./150.)
    # The full offshore export also contains unsupported wind-machine data.
    # Validate the load-flow target on a separately exported native MMC case.
    isolated = DATA.parent/'native_mmc_isolated_pf2024/mmc_isolated_load.dgs'
    grid = dgs_to_circuit(str(isolated),use_dynamic_information=False)
    offshore,onshore = (next(device for device in grid.vsc_devices if device.name==name)
                        for name in ('Conv_Offshore','Conv_Onshore'))
    pf = gce.power_flow(grid)
    assert pf.converged
    positive,negative = (pf.voltage[grid.buses.index(bus)].real*bus.Vnom
                         for bus in (onshore.bus_from,onshore.bus_dc_n))
    assert positive-negative == pytest.approx(.974*300.,abs=1e-5)
    ac = pf.voltage[grid.buses.index(offshore.bus_to)]
    assert abs(ac) == pytest.approx(1.,abs=1e-7)
    assert math.atan2(ac.imag,ac.real) == pytest.approx(0.,abs=1e-7)
    # The combined native transformer-clock import must remain effective in
    # the bipolar power-flow formulation, including fixed (uncontrolled) taps.
    onshore_ac = pf.voltage[grid.buses.index(onshore.bus_to)]
    relative_angle = math.atan2(onshore_ac.imag,onshore_ac.real) + math.radians(150.)
    assert abs(math.atan2(math.sin(relative_angle),math.cos(relative_angle))) < math.radians(5.)


def test_native_power_measurement_seeds_downstream_startup_from_physical_power():
    grid = MultiCircuit()
    meter = StaPqmea()
    meter.Snom = 450.
    target = Var('Qin')
    root = Block(in_vars=[target],init_eqs={target:Const(1.)})
    spec = _DgsRmsMeasurementSpec('meter','Native power meter',RmsPhysicalMeterKind.POWER,
                                  meter,[_DgsRmsMeasurementConnection('Qin',target)],False,
                                  physical_references=[VarPowerFlowReferenceType.Pt,VarPowerFlowReferenceType.Qt])
    importer = DynamicModelImport(DgsCircuit(),grid,DynamicSimulationMode.RMS,Logger())
    physical = {}
    importer._materialize_native_dgs_rms_measurements(root,[spec],physical,grid.var_factory)
    measured = root.children[0]
    assert target not in root.init_eqs
    values = {physical[VarPowerFlowReferenceType.Qt].uid:.45,target.uid:.1}
    assert measured.init_eqs[target].eval_uid(values) == pytest.approx(.1)
    assert measured.post_init_seed_eqs[target].eval_uid(values) == pytest.approx(.1)
    assert measured.algebraic_eqs[0].eval_uid(values) == pytest.approx(0.)


def test_isolated_native_mmc_ignores_disabled_wind_roots():
    path = DATA.parent/'native_mmc_isolated_pf2024/mmc_isolated_load.dgs'
    source = DgsCircuit()
    source.parse_dgs(str(path))
    disabled = {row.ID for row in source.elmcomps if row.outserv != 0}
    assert len(disabled) == 14
    logger = Logger()
    grid = dgs_to_circuit(str(path),use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS,logger_=logger)
    assert all(device.active for device in grid.vsc_devices)
    assert not any('could not be materialized' in entry.msg for entry in logger.entries)


def test_native_graphical_current_reference_initializes_its_exact_pid_output():
    fixture = DATA.parent/'native_mmc_isolated_pf2024/mmc_isolated_load.dgs'
    grid = dgs_to_circuit(str(fixture), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    converter = next(device for device in grid.vsc_devices if device.name == 'Conv_Onshore')
    controller = next(block for block in converter.rms_model.get_all_blocks()
                      if block.name == 'OnshoreControl')
    pid = next(block for block in controller.get_all_blocks()
               if block.name == '{Kp+sKd+Ki/s}')
    current_reference = next(variable for variable in controller.out_vars
                             if variable.name == 'iq_ref')
    output = pid.out_vars[0]
    assert output in controller.init_eqs
    assert controller.init_eqs[output].get_vars() == [current_reference]
    assert output not in controller.event_dict
    state = next(variable for variable in pid.state_vars if variable.name.endswith('__x1'))
    assert pid.init_eqs[state].get_vars() == [output]
