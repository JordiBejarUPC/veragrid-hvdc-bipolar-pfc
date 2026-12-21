# SPDX-License-Identifier: MPL-2.0
"""GASTWD Woodward gas-turbine governor DYR parsing and RMS conversion tests."""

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


def test_gastwd_parses_and_converts_with_genrou() -> None:
    """Verify GASTWD DYR parsing and RMS assembly with GENROU.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    dyr_text: str = (
        "1 'GENROU' '01' 6.0 0.05 0.6 0.05 4.0 0.0 1.8 1.7 0.3 0.55 0.25 0.2 0.1 0.3 /\n"
        "1 'GASTWD' '01' 20.0 1.0 0.0 0.0 0.0 0.2 100.0 0.0 1.0 0.0 0.0 1.0 "
        "1.0 0.05 1.0 0.4 0.0 0.0 1.0 15.0 2.5 60.0 3.3 500.0 500.0 0.0 1.0 0.23 "
        "900.0 0.23 900.0 0.0 /\n"
    )
    parsed = parse_dyr(dyr_text, version=35)
    gastwd_rec: DyrRecord = parsed.records[1]
    assert gastwd_rec.status is RecordStatus.VALID
    assert len(gastwd_rec.constants) == 32
    assert case.add_auxiliary(parsed)
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)
