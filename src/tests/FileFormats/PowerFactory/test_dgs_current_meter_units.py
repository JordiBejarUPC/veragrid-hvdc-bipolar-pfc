"""Current-meter base selections verified against a nonzero native VSC case."""
import json
import math
from pathlib import Path

import pytest

from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_objects import StaImea
from VeraGridEngine.IO.dgs.dgs_rms_measurement_binding import _build_current_alias_expressions, _get_ac_current_meter_unit_scale
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.enumerations import VarPowerFlowReferenceType

DATA = Path(__file__).resolve().parents[4] / 'trunk/power_factory_validation/dgs_contract_variants/data/native_vsc_measurements_pf2024'


def test_native_current_output_bases_match_connected_rating_and_user_current():
    oracle = json.loads((DATA/'powerfactory_current_units_20261110.json').read_text())
    assert oracle['temporary_meter_deleted']
    physical, rated, user = oracle['cases']
    rating = oracle['converter_rating']
    nominal_current = rating['Snom']/(math.sqrt(3.)*rating['Unom'])
    assert all(case['initialization_code'] == 0 for case in oracle['cases'])
    for channel in ('s:i1r', 's:i1i'):
        assert physical['outputs'][channel]/rated['outputs'][channel] == pytest.approx(nominal_current)
        assert physical['outputs'][channel]/user['outputs'][channel] == pytest.approx(user['Inom'])


@pytest.mark.parametrize('mode', [0, 1, 2])
def test_ac_meter_uses_physical_rating_or_user_defined_current_base(mode):
    grid = MultiCircuit()
    bus = Bus(Vnom=110.)
    initialize_bus_rms(bus, grid.var_factory)
    converter = VSC(bus_to=bus, rate=450.)
    active = grid.var_factory.add_var('Pt')
    reactive = grid.var_factory.add_var('Qt')
    converter.rms_model.external_mapping.update({VarPowerFlowReferenceType.Pt: active,
                                                 VarPowerFlowReferenceType.Qt: reactive})
    meter = StaImea()
    meter.i_mode, meter.Inom = mode, 2.
    expressions = _build_current_alias_expressions(meter, ['ir_A', 'ii_A'], bus, converter, 0, 100.)
    values = {active.uid: .8, reactive.uid: .3,
              bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vm].uid: 1.,
              bus.rms_model.external_mapping[VarPowerFlowReferenceType.Va].uid: 0.}
    scale = 100./450. if mode == 1 else 100./(math.sqrt(3.)*110.)/(2. if mode == 2 else 1.)
    assert expressions['ir_A'].eval_uid(values) == pytest.approx(-.8*scale)
    assert expressions['ii_A'].eval_uid(values) == pytest.approx(.3*scale)


@pytest.mark.parametrize('nominal', [0., -1., float('nan'), float('inf')])
def test_user_current_base_requires_positive_finite_nominal(nominal):
    meter = StaImea()
    meter.i_mode, meter.Inom = 2, nominal
    with pytest.raises(ValueError, match='positive Inom'):
        _get_ac_current_meter_unit_scale(meter, Bus(Vnom=110.), 100.)
