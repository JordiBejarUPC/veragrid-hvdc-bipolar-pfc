# SPDX-License-Identifier: MPL-2.0
"""TGOV4 thermal turbine-governor DYR parsing and RMS conversion tests."""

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


def test_tgov4_parses_and_converts_with_genrou() -> None:
    """Verify TGOV4 DYR parsing and RMS assembly with GENROU.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    con_vals: str = " ".join([
        "25.0 0.02 0.0 0.1 1.0 -10.0 1.0 0.3 0.2 5.0 0.3 0.5",
        "1.2 1.0 0.2 1.0 0.5 0.5 0.01 10.0 0.1 1.0 -10.0 0.05 0.6",
        "0.8 0.0 0.0 0.0 0.8 0.0 0.8 1.0",
        "0.0 10.0 0.0 0.0 0.0 0.0 0.0 10.0 0.0 0.0",
        "1.0 0.1 0.1 0.1 1.0 0.1 0.1 0.1 0.01",
    ])
    dyr_text: str = (
        "1 'GENROU' '01' 6.0 0.05 0.6 0.05 4.0 0.0 1.8 1.7 0.3 0.55 0.25 0.2 0.1 0.3 /\n"
        f"1 'TGOV4' '01' 1 1 3 {con_vals} /\n"
    )
    parsed = parse_dyr(dyr_text, version=35)
    tgov4_rec: DyrRecord = parsed.records[1]
    assert tgov4_rec.status is RecordStatus.VALID
    assert tgov4_rec.icons == (1, 1, 3)
    assert len(tgov4_rec.constants) == 52
    assert case.add_auxiliary(parsed)
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)
