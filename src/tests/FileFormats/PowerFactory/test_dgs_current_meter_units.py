"""Current-meter base selections verified against a nonzero native VSC case."""
import json
import math
from pathlib import Path

import pytest

from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.IO.dgs.dgs_objects import StaImea
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import DynamicModelImport, _DgsRmsMeasurementSpec
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.dgs.dgs_rms_measurement_binding import _build_current_alias_expressions, _get_ac_current_meter_unit_scale
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.enumerations import VarPowerFlowReferenceType, DynamicSimulationMode, RmsPhysicalMeterKind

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


@pytest.mark.parametrize("voltage_controlled", (False, True))
def test_generator_current_meter_keeps_current_controller_at_equilibrium(voltage_controlled: bool) -> None:
    """Use the same equipment base for a current reference and its feedback.

    :param voltage_controlled: Select a Generator or a fixed-P/Q StaticGenerator host.
    :return: None.
    """
    grid: MultiCircuit = MultiCircuit(Sbase=100.0)
    bus: Bus = Bus(Vnom=110.0)
    initialize_bus_rms(bus, grid.var_factory)
    source: Generator | StaticGenerator
    if voltage_controlled:
        source = Generator(Snom=335.0)
    else:
        source = StaticGenerator(Snom=335.0)
    active: Var = grid.var_factory.add_var("P")
    reactive: Var = grid.var_factory.add_var("Q")
    source.rms_model.external_mapping.update(dict(((VarPowerFlowReferenceType.P, active),
                                                  (VarPowerFlowReferenceType.Q, reactive))))
    meter: StaImea = StaImea()
    meter.i_mode = 1
    expressions: dict[str, Expr] = _build_current_alias_expressions(
        meter, list(("ir", "ii")), bus, source, 0, grid.Sbase)
    voltage: float = 0.9924310480094948
    angle: float = -1.0835601795245393
    values: dict[int, float] = dict(((active.uid, 0.7), (reactive.uid, 0.0),
        (bus.rms_model.E(VarPowerFlowReferenceType.Vm).uid, voltage),
        (bus.rms_model.E(VarPowerFlowReferenceType.Va).uid, angle)))
    measured_direct: float = (math.cos(angle) * expressions["ir"].eval_uid(values)
                              + math.sin(angle) * expressions["ii"].eval_uid(values))
    reference_direct: float = 0.7 * grid.Sbase / (source.Snom * voltage)
    # The REGC current-loop integrator must see zero input at the solved point.
    state_derivative: float = 70.0 * (reference_direct - measured_direct)
    assert abs(state_derivative) < 1.0e-6


@pytest.mark.parametrize('mode', [0, 1, 2])
def test_early_native_vsc_meter_applies_same_output_units(mode):
    path = Path(__file__).resolve().parents[4]/'trunk/native_options_pf2024/bess_coupled_converter.dgs'
    source = DgsCircuit()
    source.parse_dgs(str(path))
    meter = next(meter for meter in source.staimeas if meter.loc_name == 'VSC Current')
    meter.i_mode, meter.Inom = mode, 2.
    grid = dgs_to_circuit(str(path), use_dynamic_information=False)
    importer = DynamicModelImport(source, grid, DynamicSimulationMode.RMS, Logger())
    references = [VarPowerFlowReferenceType.Vmt, VarPowerFlowReferenceType.Vat,
                  VarPowerFlowReferenceType.Pt, VarPowerFlowReferenceType.Qt]
    physical = {reference: Var(reference.value) for reference in references}
    spec = _DgsRmsMeasurementSpec(meter.ID, meter.loc_name, RmsPhysicalMeterKind.CURRENT,
                                  meter, [], False, physical_references=references)
    expression = importer._build_native_dgs_measurement_expression(spec, 'ir_A', physical, Block())
    assert expression is not None
    values = {physical[reference].uid: value for reference, value in zip(references, [1., 0., .8, .3])}
    converter = grid.vsc_devices[0]
    scale = (grid.Sbase/converter.rate if mode == 1
             else grid.Sbase/(math.sqrt(3.)*converter.bus_to.Vnom)/(2. if mode == 2 else 1.))
    assert expression.eval_uid(values) == pytest.approx(-.8*scale)
