# SPDX-License-Identifier: MPL-2.0
"""Native object values and dynamic-template bindings, beyond successful parsing."""
from pathlib import Path
import numpy as np
import pytest
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.sub_parser import parse_sub
from VeraGridEngine.IO.raw.mon_parser import parse_mon
from VeraGridEngine.IO.raw.con_parser import parse_con
from VeraGridEngine.IO.raw.seq_parser import parse_seq
from VeraGridEngine.IO.raw.rop_parser import parse_rop
from VeraGridEngine.IO.raw.gcp_parser import parse_gcp
from VeraGridEngine.IO.raw.loc_parser import parse_loc
from VeraGridEngine.IO.raw.dyr_parser import parse_dyr
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.versioned.base.rop import RopSection
from VeraGridEngine.IO.raw.versioned.base.dyr import RawDyr
from VeraGridEngine.IO.raw.versioned.v35.bus import RawBusV35
from VeraGridEngine.IO.raw.versioned.v35.branch import RawBranchV35
from VeraGridEngine.IO.raw.versioned.v35.generator import RawGeneratorV35
from VeraGridEngine.IO.raw.versioned.v35.transformer import RawTransformerV35
from VeraGridEngine.enumerations import WindingsConnection
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const
from VeraGridEngine.basic_structures import Logger


def make_raw_case() -> PsseCircuit:
    """Create a two-bus RAW case with nontrivial system/machine base ratio.

    :return: Concrete version-35 RAW objects and no auxiliary input.
    """
    case: PsseCircuit = PsseCircuit()
    case.REV = 35
    case.SBASE = 100
    case.BASFRQ = 60
    for number in (1,2):
        bus: RawBusV35 = RawBusV35()
        bus.I = number
        bus.NAME = f'BUS{number}'
        bus.BASKV = 230
        bus.IDE = 3 if number == 1 else 1
        bus.AREA = 1
        bus.ZONE = 1
        case.buses.append(bus)
    generator: RawGeneratorV35 = RawGeneratorV35()
    generator.I = 1
    generator.ID = '01'
    generator.MBASE = 50
    generator.ZR = .01
    generator.ZX = .2
    generator.PG = 20
    generator.QG = 5
    generator.QT = 30
    generator.QB = -20
    generator.PT = 80
    generator.PB = 0
    generator.STAT = 1
    case.generators.append(generator)
    branch: RawBranchV35 = RawBranchV35()
    branch.I = 1
    branch.J = 2
    branch.CKT = 'A'
    branch.R = .01
    branch.X = .1
    branch.RATE1 = 100
    branch.ST = 1
    case.branches.append(branch)
    return case


def event_values(block: Block) -> dict[str,float]:
    """Read literal event constants for exact unit-conversion assertions.

    :param block: Runtime/template block.
    :return: Named scalar event constants.
    """
    return dict((var.name, expression.value) for var, expression in block.event_dict.items() if isinstance(expression, Const))


def test_native_static_values_and_source_report() -> None:
    """Source values reach native bus/branch/generator/contingency objects."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_sub('SYSTEM s\nAREA 1\nSKIP BUS 2\nEND',version=35))
    assert case.add_auxiliary(parse_mon('MONITOR BRANCH FROM BUS 1 TO BUS 2 CIRCUIT A',version=35))
    assert case.add_auxiliary(parse_con('CONTINGENCY outage\nOPEN BRANCH FROM BUS 2 TO BUS 1 CIRCUIT A\nEND',version=35))
    assert case.add_auxiliary(parse_seq('0,35\n0\n1,01,.01,.2,,,.02,.21,.03,.22,1,0,0\n0\n0\n1,2,A,.04,.4,.02\nQ',version=35))
    assert case.add_auxiliary(parse_gcp('0,35\n1,01,0,20,-10,40,30,-15\n0',version=35))
    assert case.add_auxiliary(parse_loc('1,-79,40',version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    generator = grid.generators[0]
    assert generator.R1 == .02 and generator.X1 == .4
    assert generator.R2 == .04 and generator.X2 == .42
    assert generator.R0 == .06 and generator.X0 == .44
    assert grid.lines[0].R0 == .04 and grid.lines[0].X0 == .4
    assert grid.lines[0].B0 == .02
    assert generator.use_reactive_power_curve
    np.testing.assert_allclose(generator.q_curve.get_data(), [[0,-10,20],[40,-15,30]])
    assert grid.buses[0].longitude == -79 and grid.buses[0].latitude == 40
    assert grid.lines[0].monitor_loading
    assert grid.lines[0].active
    assert len(grid.contingencies) == 1 and grid.contingencies[0].device is grid.lines[0]
    assert grid.contingencies[0].value == 0
    assert case.conversion_report is not None
    assert case.conversion_report.documents == case.get_auxiliary_documents()
    assert case.conversion_report.subsystems[0].bus_ids == (grid.buses[0].idtag,)


def test_opf_tables_resolve_native_limits_and_costs() -> None:
    """Dispatch/cost references resolve after the complete ROP file is indexed."""
    case: PsseCircuit = make_raw_case()
    sections: dict[RopSection,str] = dict([
        (RopSection.BUS_VOLTAGE,'1,1.05,.95'),
        (RopSection.GENERATOR_DISPATCH,'1,01,1,1'),
        (RopSection.ACTIVE_DISPATCH,'1,70,10,2,1,1,1'),
        (RopSection.POLYNOMIAL_COST,"1,'fuel',5,2,3,0,1"),
    ])
    text: str = '0\n'
    for section in RopSection:
        payload: str = sections.get(section,'')
        text += (payload+'\n' if payload else '')+'0\n'
    assert case.add_auxiliary(parse_rop(text+'Q',version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    assert grid.buses[0].Vmax == 1.05 and grid.buses[0].Vmin == .95
    assert grid.generators[0].Pmax == 70 and grid.generators[0].Pmin == 10
    assert grid.generators[0].Cost0 == 10
    assert grid.generators[0].Cost == 4
    assert grid.generators[0].Cost2 == 6


def test_contingency_group_is_atomic_when_an_event_is_unsupported() -> None:
    """An incomplete source contingency must never become a smaller native outage."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_con('CONTINGENCY bad\nOPEN BRANCH FROM BUS 1 TO BUS 2 CIRCUIT A\nINCREASE BUS 1 GENERATION BY 10 MW\nEND',version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    assert grid.contingencies == [] and grid.contingency_groups == []
    assert any(entry.status == PsseConversionStatus.UNSUPPORTED for entry in case.conversion_report.entries)
    assert grid.lines[0].active


def test_cartesian_locations_copy_without_source_specific_metadata() -> None:
    """Drawing units stay separate from GIS, including in copied circuits."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_loc('CARTESIAN\n1,2,3,90,1', version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert len(grid.diagrams) == 1
    point = grid.diagrams[0].query_point(grid.buses[0])
    assert point is not None
    assert (point.x, point.y, point.r, point.w) == (192,288,90,96)
    copied: MultiCircuit = grid.copy()
    assert case.conversion_report is not None
    assert case.conversion_report.entries[0].target_ids == (copied.buses[0].idtag,)
    assert all("psse" not in name.lower() for name in MultiCircuit.__slots__)
    assert copied.diagrams[0].query_point(copied.buses[0]) is not point


def test_neutral_sequence_update_does_not_add_grounding_twice() -> None:
    """UPDATE retains machine-base neutral data but replaces supplied series fields."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_seq('0,35\n0\n1,01,.01,.2,,,.02,.21,.03,.22,1,.04,.05\nQ', version=35))
    assert case.add_auxiliary(parse_seq('1,35\n0\n1,01,,,,,,,.06\nQ', version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].R0 == pytest.approx(.06*2+3*.04*2)
    assert grid.generators[0].X0 == pytest.approx(.22*2+3*.05*2)


@pytest.mark.parametrize('code,connection', ((1,WindingsConnection.GG),(2,WindingsConnection.GD),
                                           (14,WindingsConnection.DD)))
def test_simple_transformer_sequence_topology_and_base(code: int, connection: WindingsConnection) -> None:
    """Each supported zero-sequence topology keeps its grounded winding orientation."""
    case: PsseCircuit = make_raw_case()
    transformer: RawTransformerV35 = RawTransformerV35()
    transformer.I = 1
    transformer.J = 2
    transformer.K = 0
    transformer.CKT = 'T'
    transformer.windings = 2
    transformer.R1_2 = .01
    transformer.X1_2 = .1
    transformer.SBASE1_2 = 50
    transformer.NOMV1 = 230
    transformer.NOMV2 = 230
    case.transformers.append(transformer)
    text: str = '0,35\n'+'0\n'*5+f'1,2,0,T,2,1,{code},0,0,.03,.2,0,0,0,0,0,0\nQ'
    assert case.add_auxiliary(parse_seq(text, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.transformers2w[0].conn == connection
    assert grid.transformers2w[0].R0 == pytest.approx(.06)
    assert grid.transformers2w[0].X0 == pytest.approx(.4)


@pytest.mark.parametrize('constants', ('-1 0', '4 0'))
def test_invalid_or_unsupported_machine_domains_do_not_activate(constants: str) -> None:
    """Invalid inertia and unsupported controller structures do not activate a host."""
    case: PsseCircuit = make_raw_case()
    text: str = "1 'GENCLS' '01' "+constants+' /'
    if constants == '4 0':
        text += "\n1 'ESST3A' '01' .02 .2 -.2 10 1 5 20 .1 5 -5 1 1 1 5 .1 .1 5 0 .1 5 0 /"
    else:
        pass
    assert case.add_auxiliary(parse_dyr(text, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is None
    assert grid.rms_models == []
    assert any(entry.status != PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('controller', ('', "1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /"))
def test_gencls_uses_native_template_with_system_base_parameters(controller: str) -> None:
    """GENCLS H/D and source impedance convert from machine to system base."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr("1 'GENCLS' '01' 4 2 /\n"+controller,version=35))
    logger: Logger = Logger()
    grid: MultiCircuit = psse_to_veragrid(case,logger=logger)
    assert grid.generators[0].rms_template is not None, str(logger)
    template = grid.generators[0].rms_template
    assert len(grid.rms_models) == 1
    values: dict[str,float] = event_values(template.block.children[0])
    assert values['M'] == 4
    assert values['D'] == 1
    assert values['Ra'] == .02
    assert values['Xd_prime'] == .4
    if controller:
        governor_values: dict[str,float] = event_values(template.block.children[1])
        assert governor_values['R'] == .1
        assert governor_values['VMAX'] == .6
    else:
        assert len(template.block.children) == 1
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('model,constants,state_count', (
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',6),
    ('GENROE','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 .09 .38',6),
    ('GENSAL','8 .03 .05 4 2 1.8 1.7 .3 .25 .2 0 0',5),
    ('GENTRA','8 4 2 1.8 1.7 .3 0 0 .3',3),
))
def test_rotor_models_reuse_native_equations_with_real_state_counts(model: str, constants: str, state_count: int) -> None:
    """GENSAL keeps its five-state equations and is never replaced by GENROU."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr(f"1 '{model}' '01' {constants} /",version=35))
    logger: Logger = Logger()
    grid: MultiCircuit = psse_to_veragrid(case,logger=logger)
    assert grid.generators[0].rms_template is not None, str(logger)
    machine: Block = grid.generators[0].rms_template.block.children[0]
    if model == 'GENSAL':
        machine = machine.children[0]
    else:
        pass
    assert len(machine.state_vars) == state_count
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('controller', (
    "1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /",
    "1 'HYGOV' '01' .05 .3 5 .05 .5 .2 1 0 1 1 0 .08 /",
    "1 'GAST' '01' .05 .1 .4 3 1 2 1.2 0 .1 /",
    "1 'IEESGO' '01' .2 .07 .2 .3 5 .5 20 .6 .5 1.2 0 /",
    "1 'IEEEG2' '01' 20 .2 .07 .3 1.2 0 1 /",
    "1 'SEXS' '01' .1 .1 100 .5 0 5 /",
    "1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /",
    "1 'EXST1' '01' 0 .2 -.2 0 0 20 0 5 -5 .01 0 0 /",
    "1 'ESST3A' '01' .02 .2 -.2 10 1 5 20 0 5 -5 1 1 1 5 .1 .1 5 0 .1 5 0 /",
    "1 'EXAC1' '01' .02 1 1 200 .02 5 -5 .5 .05 1 .1 .1 1 2 .1 3 .3 /",
))
def test_genrou_controller_assembly_uses_existing_standard_components(controller: str) -> None:
    """Controllers become connected generator children, not disconnected host templates."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr("1 'GENROU' '01' 8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0 /\n"+controller,version=35))
    logger: Logger = Logger()
    grid: MultiCircuit = psse_to_veragrid(case,logger=logger)
    assert grid.generators[0].rms_template is not None, str(logger)
    assert len(grid.generators[0].rms_template.block.children) == 2
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


def test_unknown_controller_blocks_unsafe_partial_generator_activation() -> None:
    """Unknown neighboring records cannot silently turn a controlled plant into constant-input dynamics."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr("1 'GENCLS' '01' 4 0 /\n1 'UNREVIEWED' '01' 1 2 /",version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    assert grid.generators[0].rms_template is None
    assert grid.rms_models == []
    assert len(case.conversion_report.documents[0].records) == 2


def test_zero_inertia_classical_machine_imports_as_fixed_rotor() -> None:
    """A prescribed source keeps network equations and never divides by zero inertia."""
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr("1 'GENCLS' '01' 0 0 /",version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    assert grid.generators[0].rms_template is not None
    block: Block = grid.generators[0].rms_template.block.children[0]
    assert all(isinstance(equation,Const) and equation.value == 0 for equation in block.state_eqs)
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


def test_source_circuit_and_templates_are_not_mutated_by_conversion() -> None:
    """Repeated conversion creates distinct native graphs with identical source constants."""
    case: PsseCircuit = make_raw_case()
    document = parse_dyr("1 'GENCLS' '01' 4 2 /",version=35)
    assert case.add_auxiliary(document)
    first: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    second: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    assert first.generators[0].rms_template is not second.generators[0].rms_template
    assert first.generators[0].rms_template.block is not second.generators[0].rms_template.block
    assert document.records[0].constants == (4,2)
    assert case.generators[0].ZR == .01 and case.generators[0].MBASE == 50


def test_remote_voltage_sensing_runtime_connection_survives_native_copy() -> None:
    """Runtime duplication must retain the actual remote bus, including circuit copies."""
    from VeraGridEngine.enumerations import VarPowerFlowReferenceType
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr("1 'GENROU' '01' 8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0 /\n"
        "1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'REMCMP' '01' 2 /",version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    copied: MultiCircuit = grid.copy()
    for native in (grid,copied):
        blocks: list[Block] = [child for child in native.generators[0].rms_model.children if 'REMCMP' in child.name]
        assert len(blocks) == 1
        assert blocks[0].in_vars[0].uid == native.buses[1].rms_model.external_mapping[VarPowerFlowReferenceType.Vm].uid


@pytest.mark.parametrize('filter_time',(0,.2))
@pytest.mark.parametrize('frequency',(.01,.3,2.0))
def test_hydro_binding_retains_speed_response_and_water_starting_zero(filter_time: float,frequency: float) -> None:
    """Actual mapped equations must retain droop gain and the inverse turbine response."""
    from VeraGridEngine.IO.raw.dyr_to_veragrid import build_controller, dynamic_binding
    from tests.RMS.test_native_turbine_governors import initialized_values, linearized_response
    document = parse_dyr(f"1 'IEEEG2' '01' 20 {filter_time} .07 .3 1.2 0 1 /",version=35)
    record = document.records[0]
    binding = dynamic_binding(record.model)
    assert binding is not None
    block: Block = build_controller(record,binding,VarFactory(),'hydro',.5).block
    values: dict[int,float] = initialized_values(block)
    response: complex = linearized_response(block,values,1.0,frequency)
    s: complex = 2j*np.pi*frequency
    expected: complex = -20*(1+.07*s)/((1+filter_time*s)*(1+.3*s))*(1-s)/(1+.5*s)
    assert response == pytest.approx(expected,rel=1e-6,abs=1e-8)


@pytest.mark.parametrize('revision', (33,34,35,36))
@pytest.mark.parametrize('acceleration',(.15,.7))
def test_transient_machine_uses_common_layout_without_source_solver_parameters(revision: int,
                                                                               acceleration: float) -> None:
    """The three-state machine maps the common schema but retains AF only at source.

    :param revision: Explicit source revision selecting the document class.
    :param acceleration: Source network-iteration relaxation factor.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = revision
    document: RawDyr = parse_dyr(f"1 'GENTRA' '01' 8 4 2 1.8 1.7 .3 .09 .38 {acceleration} /",version=revision)
    assert document.records[0].parameters[-1].name == 'AF'
    assert document.records[0].parameters[-1].value == acceleration
    assert case.add_auxiliary(document)
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    assert grid.generators[0].rms_template is not None
    block: Block = grid.generators[0].rms_template.block.children[0]
    parameters: dict[str,float] = event_values(block)
    assert len(block.state_vars) == 3
    assert parameters['H_PSSE_1_01_GENTRA'] == 2
    assert parameters['XdPu_PSSE_1_01_GENTRA'] == 3.6
    assert not any(name.startswith('AF') for name in parameters)
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('revision', (33,34,35,36))
def test_common_dynamic_binding_accepts_versioned_source_documents(revision: int) -> None:
    """Reviewed common CON orders work through each revision's document schema."""
    case: PsseCircuit = make_raw_case()
    case.REV = revision
    assert case.add_auxiliary(parse_dyr("1 'GENCLS' '01' 4 2 /\n1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /", version=revision))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert event_values(grid.generators[0].rms_template.block.children[0])['M'] == 4
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('revision',(33,34,35))
@pytest.mark.parametrize('model,constants',(
    ('IEEET1','.02 100 .05 5 -5 1 .5 .05 1 0 3 .1 4 .3'),
    ('IEEEX1','.02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3'),
    ('ESDC1A','.02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3'),
    ('ESDC2A','.02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3'),
    ('EXDC2','.02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3'),
    ('IEEET2','.02 100 .05 5 -5 1 .5 .05 1 .3 3 .1 4 .3'),
    ('IEEEX2','.02 100 .05 .2 .1 5 -5 1 .5 .05 1 .3 3 .1 4 .3'),
    ('IEEX2A','.02 100 .05 .2 .1 5 -5 1 .5 .05 1 3 .1 4 .3'),
    ('GENROE','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 .09 .38'),
))
def test_new_dynamic_families_use_versioned_documents(revision: int, model: str, constants: str) -> None:
    """Reviewed constant orders activate through each requested version's document class.

    :param revision: Explicit source major version.
    :param model: Reviewed machine or excitation-system identifier.
    :param constants: Numeric constants in documented source order.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = revision
    machine: str = '' if model == 'GENROE' else "1 'GENTRA' '01' 8 4 2 1.8 1.7 .3 .09 .38 .3 /\n"
    document: RawDyr = parse_dyr(machine+f"1 '{model}' '01' {constants} /",version=revision)
    assert all(record.parameters for record in document.records)
    assert case.add_auxiliary(document)
    logger: Logger = Logger()
    grid: MultiCircuit = psse_to_veragrid(case,logger=logger)
    assert grid.generators[0].rms_template is not None, str(logger)
    assert all(entry.status == PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('use_runtime',(False,True))
@pytest.mark.parametrize('model,constants,controller', (
    ('GENSAL','8 .03 .05 4 2 1.8 1.7 .3 .25 .2 0 0',''),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',''),
    ('GENROE','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 .09 .38',"1 'IEEEX1' '01' .02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3 /"),
    ('GENROE','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'HYGOV' '01' .05 .3 5 .05 .5 .2 1 0 1 1 0 .08 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'GAST' '01' .05 .1 .4 3 1 2 1.2 0 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEESGO' '01' .2 .07 .2 .3 5 .5 20 .6 .5 1.2 0 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEESGO' '01' 0 0 .2 0 0 0 20 .6 .5 1.2 0 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEEG2' '01' 20 .2 .07 .3 1.2 0 1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEEG2' '01' 20 0 .07 .3 1.2 0 1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'SEXS' '01' .1 .1 100 .5 0 5 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEET1' '01' .02 100 .05 5 -5 1 .5 .05 1 0 3 .1 4 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEET1' '01' 0 100 0 0 0 0 .5 .05 1 0 3 .1 4 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEEX1' '01' .02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3 /\n1 'STAB1' '01' 2 10 3 .1 3 .1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'ESDC1A' '01' 0 100 0 0 0 0 0 0 .5 .05 1 0 3 .1 4 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'ESDC2A' '01' 0 100 0 0 0 0 0 0 .5 .05 1 0 3 .1 4 .3 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXDC2' '01' .02 100 .05 .2 .1 5 -5 1 .5 .05 1 0 3 .1 4 .3 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEET2' '01' .02 100 .05 5 -5 1 .5 .05 1 .3 3 .1 4 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEEX2' '01' 0 100 0 0 0 0 0 0 .5 .05 1 .3 3 .1 4 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'IEEX2A' '01' .02 100 .05 .2 .1 5 -5 1 .5 .05 1 3 .1 4 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXAC1' '01' .02 1 1 200 .02 5 -5 .5 .05 1 .1 .1 1 2 .1 3 .3 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' 0 .2 -.2 0 0 20 0 5 -5 .01 0 0 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'ESST3A' '01' .02 .2 -.2 10 1 5 20 0 5 -5 1 1 1 5 .1 .1 5 0 .1 5 0 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'STAB1' '01' 2 10 3 .1 3 .1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'COMP' '01' .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'IEEEVC' '01' .01 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'REMCMP' '01' 2 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'STAB2A' '01' 1 1 1 .1 1 1 .1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'STAB3' '01' .02 .1 1 1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'STAB4' '01' 1 .02 .1 1 .2 .2 .1 .05 .05 -.1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'STABNI' '01' 1 .2 .1 1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'MNLEX1' '01' .1 1 1 .1 .2 1 /"),
    ('GENTRA','8 4 2 1.8 1.7 .3 0 0 .3',"1 'EXST2' '01' .02 20 .05 5 -5 1 .5 .05 1 1 .1 .1 5 /"),
    ('GENTRA','8 4 2 1.8 1.7 .3 .09 .38 .3',"1 'SCRX' '01' .2 .1 100 .5 -5 5 0 0 /"),
    ('GENTRA','8 4 2 1.8 1.7 .3 .09 .38 .3',"1 'SCRX' '01' .2 .1 100 0 -5 5 0 0 /"),
    ('GENSAL','8 .03 .05 4 2 1.8 1.7 .3 .25 .2 0 0',"1 'SCRX' '01' .2 .1 100 .5 -5 5 1 10 /\n1 'STAB1' '01' 2 10 3 .1 3 .1 .1 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 .1 /"),
    ('GENTRA','8 4 2 1.8 1.7 .3 .09 .38 .3',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /\n1 'STAB1' '01' 2 10 3 .1 3 .1 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST2' '01' .02 20 .05 5 -5 1 .5 .05 1 1 .1 .1 5 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST2' '01' 0 20 0 5 -5 1 .5 .05 1 0 0 .1 5 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'MNLEX3' '01' .1 1 1 .1 .2 -.2 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'MNLEX2' '01' .1 1 1 0 .2 0 .1 /"),
    ('GENSAL','8 .03 .05 4 2 1.8 1.7 .3 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'MNLEX1' '01' .1 1 1 .1 .2 1 /"),
    ('GENSAL','8 .03 .05 4 2 1.8 1.7 .3 .25 .2 0 0',"1 'EXST1' '01' .02 .2 -.2 1 5 20 .02 5 -5 .01 .1 1 /\n1 'MNLEX3' '01' .1 1 1 .1 .2 -.2 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'SEXS' '01' .1 .1 100 .5 0 5 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'ESST3A' '01' .02 .2 -.2 10 1 5 20 0 5 -5 1 1 1 5 .1 .1 5 0 .1 5 0 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXAC1' '01' .02 1 1 200 .02 5 -5 .5 .05 1 .1 .1 1 2 .1 3 .3 /\n1 'STAB1' '01' 2 10 3 .1 3 .1 .1 /\n1 'MNLEX2' '01' .1 1 1 .1 .2 0 .1 /"),
    ('GENROU','8 .03 .4 .05 4 2 1.8 1.7 .3 .55 .25 .2 0 0',"1 'EXAC1' '01' .02 1 1 200 .02 5 -5 .5 .05 1 .1 .1 1 2 .1 3 .3 /\n1 'TGOV1' '01' .05 .1 1.2 0 .2 10 0 /\n1 'STAB4' '01' 1 .02 .1 1 .2 .2 .1 .05 .05 -.1 .1 /"),
))
def test_adapter_initializes_at_a_real_power_flow_equilibrium(model: str, constants: str,
                                                            controller: str, use_runtime: bool) -> None:
    """The new stator bridge must satisfy both network and five-state equations."""
    from VeraGridEngine.Utils.Symbolic.block import flatten_block
    from VeraGridEngine.enumerations import VarPowerFlowReferenceType
    from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
    from VeraGridEngine.Utils.Symbolic.explicit_initialization_symbolic import collect_direct_algebraic_initializers
    case: PsseCircuit = make_raw_case()
    assert case.add_auxiliary(parse_dyr(f"1 '{model}' '01' {constants} /\n"+controller,version=35))
    grid: MultiCircuit = psse_to_veragrid(case,logger=Logger())
    template = grid.generators[0].rms_template
    assert template is not None
    actual_block: Block = grid.generators[0].rms_model if use_runtime else template.block
    flat: Block = flatten_block(actual_block)
    bindings: dict[int,float] = dict()
    for reference, value in ((VarPowerFlowReferenceType.Vm,1.03),(VarPowerFlowReferenceType.Va,.11),(VarPowerFlowReferenceType.P,.2),(VarPowerFlowReferenceType.Q,.05)):
        bindings[actual_block.external_mapping[reference].uid] = value
    # A remote measurement is an independent network input, not a local bus alias.
    for bus in grid.buses:
        remote_voltage: Var | None = bus.rms_model.external_mapping.get(VarPowerFlowReferenceType.Vm,None)
        if remote_voltage is not None and remote_voltage.uid not in bindings:
            bindings[remote_voltage.uid] = .97
        else:
            pass
    expressions: dict[Var,Expr] = dict()
    collect_direct_algebraic_initializers(flat, expressions)
    expressions.update(flat.parameters)
    expressions.update(flat.event_dict)
    expressions.update(flat.init_eqs)
    for _ in range(len(expressions)+1):
        for variable, expression in expressions.items():
            if variable.uid not in bindings:
                try:
                    value = expression.eval_uid(bindings)
                except ValueError:
                    value = None
                if value is not None:
                    bindings[variable.uid] = value
                else:
                    pass
            else:
                pass
    missing: list[str] = [variable.name + ' = ' + str(expression) for variable, expression in expressions.items() if variable.uid not in bindings]
    assert not missing, missing
    residual: np.ndarray = np.asarray([equation.eval_uid(bindings) for equation in flat.algebraic_eqs],dtype=float)
    derivative: np.ndarray = np.asarray([equation.eval_uid(bindings) for equation in flat.state_eqs],dtype=float)
    np.testing.assert_allclose(residual,0,atol=1e-10,
        err_msg='\n'.join(str(flat.algebraic_eqs[index]) for index,value in enumerate(residual) if abs(value)>1e-10))
    np.testing.assert_allclose(derivative,0,atol=1e-10)
    assert len(flat.state_vars) >= (3 if model == 'GENTRA' else (5 if model == 'GENSAL' else 6))
    assert len(flat.algebraic_vars) == len(flat.algebraic_eqs)
