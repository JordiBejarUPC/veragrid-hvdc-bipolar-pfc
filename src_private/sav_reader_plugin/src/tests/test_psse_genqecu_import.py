# SPDX-License-Identifier: MPL-2.0
"""GENQECU synchronous machine DYR parsing and RMS conversion tests."""

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from sav_reader_plugin.dyr_models.dyr_parser import parse_dyr_plugin as parse_dyr
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid as _core_psse_to_veragrid
from sav_reader_plugin.dyr_models.dyr_to_veragrid import apply_plugin_dyr
from VeraGridEngine.IO.raw.versioned.base.auxiliary import RecordStatus
from VeraGridEngine.IO.raw.versioned.base.dyr import DyrRecord
from tests.FileFormats.PSSe.test_psse_auxiliary_conversion import make_raw_case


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


def test_genqecu_parses_and_converts_with_exciter_and_governor() -> None:
    """Verify GENQECU USRMDL parsing and RMS conversion with SEXS and TGOV1.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    dyr_text: str = (
        "1 'USRMDL' '01' 'GENQECU' 1 1 1 16 6 1 1 "
        "6.0 0.05 0.6 0.05 4.0 0.0 1.8 1.7 0.3 0.55 0.25 0.2 0.1 0.1 0.3 0.05 /\n"
        "1 'SEXS' '01' 0.1 1.0 100.0 0.02 -5.0 5.0 /\n"
        "1 'TGOV1' '01' 0.05 0.5 1.1 0.1 1.0 5.0 0.0 /\n"
    )
    parsed = parse_dyr(dyr_text, version=35)
    gen_record: DyrRecord = parsed.records[0]
    assert gen_record.status is RecordStatus.VALID
    assert gen_record.icons == (1,)
    assert len(gen_record.constants) == 16
    assert case.add_auxiliary(parsed)
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)
