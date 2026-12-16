# SPDX-License-Identifier: MPL-2.0
"""REECB1 source layout and conservative unbound conversion."""

import pytest
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.dyr_parser import parse_dyr
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.versioned.base.dyr import DyrRecord
from VeraGridEngine.IO.raw.versioned.base.auxiliary import RecordStatus
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from tests.FileFormats.PSSe.test_psse_auxiliary_conversion import make_raw_case


@pytest.mark.parametrize('version', (33, 34, 35, 36))
def test_reecb1_retains_ordered_selector_and_parameter_fields(version: int) -> None:
    """Preserve all source fields even before their assembly is bound."""
    record: DyrRecord = parse_dyr(
        "1 'REECB1' '01' 0 0 0 0 1 .8 1.2 0 -.05 .05 0 1 -1 0 .05 "
        ".4 -.4 1.1 .9 .2 .3 .4 .5 .02 99 -99 1 0 1.2 .02 /",
        version=version).records[0]
    assert record.status is RecordStatus.VALID
    assert record.icons == (0, 0, 0, 0, 1)
    assert len(record.constants) == 25
    assert record.parameters[0].name == 'VDIP'
    assert record.parameters[-1].name == 'TPORD'


def test_reecb1_supported_local_record_creates_assembly() -> None:
    """The reviewed fixed-Q subset is attached atomically with REGCA1."""
    case: PsseCircuit = make_raw_case()
    case.REV = 33
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .5 1.22 1.2 .8 .4 -1.3 .02 .7 0 0 .8 /\n"
                 "1 'REECB1' '01' 0 0 0 0 1 .8 1.2 0 -.05 .05 0 1 -1 0 .05 "
                 ".4 -.4 1.1 .9 0 0 0 0 .02 99 -99 1 0 1.2 .02 /")
    assert case.add_auxiliary(parse_dyr(data, version=33))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


def test_reecb1_psse35_fixed_q_ignores_voltage_flags_and_gains() -> None:
    """The WECC QFLAG-zero record imports with its unused voltage PI disabled.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .4 1.22 1.2 .9 .5 -1.3 .02 0 100 -100 .7 /\n"
                 "1 'REECB1' '01' 0 0 1 0 0 -99 99 .02 0 0 0 1.1 -1.1 0 .05 "
                 ".44 -.44 1.05 .9 0 .01 10 60 .02 99 -99 1 0 1.11 .02 /")
    assert case.add_auxiliary(parse_dyr(data, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None, [entry.message for entry in case.conversion_report.entries]
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


def test_reecb1_psse35_negative_voltage_reference_selects_initial_voltage() -> None:
    """The version-35 binary treats negative Vref0 as the automatic reference.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .4 1.22 1.2 .9 .5 -1.3 .02 0 100 -100 .7 /\n"
                 "1 'REECB1' '01' 0 0 1 0 0 .8 1.2 .02 -.05 .05 2 1.1 -1.1 -1 .05 "
                 ".44 -.44 1.05 .9 0 .01 10 60 .02 99 -99 1 0 1.11 .02 /")
    assert case.add_auxiliary(parse_dyr(data, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None, [entry.message for entry in case.conversion_report.entries]
    assert case.dyr_files[0].records[1].parameters[8].value == -1.
    parameters: list[float] = [expression.eval_uid(dict())
                               for block in grid.generators[0].rms_template.block.get_all_blocks()
                               for variable, expression in block.event_dict.items()
                               if variable.name.startswith('vref0_REECB1_')]
    assert parameters == [0.]


def test_reecb1_psse35_local_repca1_active_reference() -> None:
    """The WECC zero-droop plant PI feeds the electrical active-power reference.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .4 1.22 1.2 .9 .5 -1.3 .02 0 100 -100 .7 /\n"
                 "1 'REECB1' '01' 0 0 1 0 0 -99 99 .02 0 0 0 1.1 -1.1 0 .05 "
                 ".44 -.44 1.05 .9 0 .01 10 60 .02 99 -99 1 0 1.11 .02 /\n"
                 "1 'REPCA1' '01' 0 0 0 '0' 0 0 1 .02 18 5 0 .05 0 0 0 .02 .1 -.1 -1 1 .43 -.43 "
                 "1 .05 .25 -1 1 99 -99 1 0 .1 0 0 /")
    assert case.add_auxiliary(parse_dyr(data, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None, [entry.message for entry in case.conversion_report.entries]
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)
    blocks: list[Block] = grid.generators[0].rms_template.block.get_all_blocks()
    plant_pref: Var = next(state for block in blocks for state in block.state_vars
                           if state.name.startswith('PlantPrefPu_'))
    controller: Block = next(block for block in blocks if any(
        state.name.startswith('PordState_') for state in block.state_vars))
    pord: Var = next(state for state in controller.state_vars if state.name.startswith('PordState_'))
    assert plant_pref in controller.state_eqs[controller.state_vars.index(pord)].get_vars()


@pytest.mark.parametrize('reactive_ki, active_ki, ddn', ((5., .05, .1), (-1., .05, 0.), (5., 0., 0.)))
def test_reecb1_repca1_unreviewed_active_options_remain_unresolved(
        reactive_ki: float, active_ki: float, ddn: float) -> None:
    """Do not silently substitute unavailable frequency or source integral fallbacks.

    :param reactive_ki: Reactive integral gain.
    :param active_ki: Active integral gain.
    :param ddn: Over-frequency droop gain.
    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .4 1.22 1.2 .9 .5 -1.3 .02 0 100 -100 .7 /\n"
                 "1 'REECB1' '01' 0 0 1 0 0 -99 99 .02 0 0 0 1.1 -1.1 0 .05 "
                 ".44 -.44 1.05 .9 0 .01 10 60 .02 99 -99 1 0 1.11 .02 /\n"
                 f"1 'REPCA1' '01' 0 0 0 '0' 0 0 1 .02 18 {reactive_ki} 0 .05 0 0 0 .02 .1 -.1 -1 1 .43 -.43 "
                 f"1 {active_ki} .25 -1 1 99 -99 1 0 .1 {ddn} 0 /")
    assert case.add_auxiliary(parse_dyr(data, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is None
    assert any(entry.status is not PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('frequency_flag', (0, 1))
def test_repca1_zero_reactive_integral_gain_uses_psse35_fallback(frequency_flag: int) -> None:
    """The binary substitutes 0.01 for a zero reactive PI integral gain.

    :param frequency_flag: Plant active controller enable selector.
    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .4 1.22 1.2 .9 .5 -1.3 .02 0 100 -100 .7 /\n"
                 "1 'REECB1' '01' 0 0 1 0 0 -99 99 .02 0 0 0 1.1 -1.1 0 .05 "
                 ".44 -.44 1.05 .9 0 .01 10 60 .02 99 -99 1 0 1.11 .02 /\n"
                 f"1 'REPCA1' '01' 0 0 0 '0' 0 0 {frequency_flag} .02 18 0 0 .05 0 0 0 .02 .1 -.1 -1 1 .43 -.43 "
                 "1 .05 .25 -1 1 99 -99 1 0 .1 0 0 /")
    assert case.add_auxiliary(parse_dyr(data, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None, [entry.message for entry in case.conversion_report.entries]
    assert case.dyr_files[0].records[2].parameters[2].value == 0.
    gains: list[float] = [expression.eval_uid(dict())
                          for block in grid.generators[0].rms_template.block.get_all_blocks()
                          for variable, expression in block.event_dict.items()
                          if variable.name.startswith('KI_')]
    assert gains == [.01]


def test_reecb1_reactive_priority_voltage_integral_imports_with_bound() -> None:
    """The reviewed voltage PI uses a nonwindup state limit on the local current base.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 33
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .5 1.22 1.2 .8 .4 -1.3 .02 .7 0 0 .8 /\n"
                 "1 'REECB1' '01' 0 0 1 1 0 .8 1.2 0 -.05 .05 0 1 -1 0 .05 "
                 ".4 -.4 1.1 .9 0 0 .2 1 .02 99 -99 1 0 1.2 .02 /")
    assert case.add_auxiliary(parse_dyr(data, version=33))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)
    limits = [state for block in grid.generators[0].rms_template.block.get_all_blocks()
              for state in block.state_limits if state.name.startswith('Xv_REECB1_')]
    assert len(limits) == 1


@pytest.mark.parametrize('header,constants,version', (
    ('0 0 0 1 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 0 0 0 0 .02 99 -99 1 0 1.2 .02', 33),
    ('0 0 1 1 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 -1 0 .2 0 .02 99 -99 1 0 1.2 .02', 33),
    ('0 0 1 1 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 0 0 .2 -1 .02 99 -99 1 0 1.2 .02', 33),
    ('0 0 0 0 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 .2 -1 .2 1 .02 99 -99 1 0 1.2 .02', 33),
    ('0 0 0 0 1', '.8 1.2 .02 -.05 .05 1 1 -1 1 .05 .4 -.4 1.1 .9 0 0 0 0 .02 99 -99 1 0 1.2 .02', 33),
    ('0 0 0 0 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 0 0 0 -1 .02 99 -99 1 0 1.2 .02', 33),
    ('0 0 0 0 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 0 0 0 0 0 99 -99 1 0 1.2 .02', 33),
    ('0 0 0 0 1', '.8 1.2 0 -.05 .05 0 1 -1 0 .05 .4 -.4 1.1 .9 0 0 0 0 .02 99 1 1 0 1.2 .02', 33),
))
def test_reecb1_unreviewed_settings_block_whole_assembly(header: str, constants: str, version: int) -> None:
    """Reject non-reviewed controls and profiles without installing a partial model."""
    case: PsseCircuit = make_raw_case()
    case.REV = version
    data: str = ("1 'REGCA1' '01' 1 .02 10 .9 .5 1.22 1.2 .8 .4 -1.3 .02 .7 0 0 .8 /\n"
                 f"1 'REECB1' '01' {header} {constants} /")
    assert case.add_auxiliary(parse_dyr(data, version=version))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is None
    assert any(entry.status is not PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


@pytest.mark.parametrize('icons,reactive_ki,active_kp,controller_flags', (
    ("0 0 0 '1' 0 0 1", 0., 0., '0 0 0 0 1'),
    ("0 0 0 '1' 0 1 0", 0., 0., '0 0 0 0 1'),
    ("0 0 0 '1' 0 0 0", .1, 0., '0 0 0 0 1'),
    ("0 0 0 '1' 0 0 0", 0., .1, '0 0 0 0 1'),
    ("0 0 0 '1' 0 0 0", 0., 0., '0 1 0 0 1'),
))
def test_reecb1_unreviewed_plant_settings_are_atomic(icons: str, reactive_ki: float,
                                                     active_kp: float, controller_flags: str) -> None:
    """Reject unresolved plant paths without installing any part of the assembly."""
    case: PsseCircuit = make_raw_case()
    case.REV = 33
    source: str = ("1 'REGCA1' '01' 1 .02 10 .9 .5 1.22 1.2 .8 .4 -1.3 .02 .7 0 0 .8 /\n"
                   f"1 'REECB1' '01' {controller_flags} .8 1.2 0 -.05 .05 0 1 -1 0 .05 "
                   ".4 -.4 1.1 .9 0 0 0 0 .02 99 -99 1 0 1.2 .02 /\n"
                   f"1 'USRMDL' '01' 'REPCAU1' 107 0 7 27 7 9 {icons} "
                   f".02 .5 {reactive_ki} 0 .1 .7 0 0 0 1 -1 -.01 .01 .5 -.5 {active_kp} 0 "
                   ".02 -.01 .01 1 -1 1 0 .02 0 0 /")
    assert case.add_auxiliary(parse_dyr(source, version=33))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is None
    assert any(entry.status is not PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)
