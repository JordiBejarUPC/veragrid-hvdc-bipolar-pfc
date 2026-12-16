# SPDX-License-Identifier: MPL-2.0
"""CBEST battery energy storage DYR parsing and RMS conversion tests."""

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.dyr_parser import parse_dyr
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.versioned.base.auxiliary import RecordStatus
from VeraGridEngine.IO.raw.versioned.base.dyr import DyrRecord
from tests.FileFormats.PSSe.test_psse_auxiliary_conversion import make_raw_case


def test_cbest_parses_and_converts_to_rms_template() -> None:
    """Verify CBEST DYR parsing and standalone RMS template conversion.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    dyr_text: str = (
        "1 'CBEST' '01' 1.0 1.05 0.95 1.2 10.0 0.02 0.1 0.1 0.02 1.0 -1.0 0.05 /\n"
    )
    parsed = parse_dyr(dyr_text, version=35)
    cbest_record: DyrRecord = parsed.records[0]
    assert cbest_record.status is RecordStatus.VALID
    assert len(cbest_record.constants) == 12
    assert case.add_auxiliary(parsed)
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is not None
    assert all(entry.status is PsseConversionStatus.CONVERTED for entry in case.conversion_report.entries)


def test_cbest_rejects_invalid_efficiency() -> None:
    """Reject CBEST records with OUTEFF < 1.

    :return: None.
    """
    case: PsseCircuit = make_raw_case()
    case.REV = 35
    dyr_text: str = (
        "1 'CBEST' '01' 1.0 0.8 0.95 1.2 10.0 0.02 0.1 0.1 0.02 1.0 -1.0 0.05 /\n"
    )
    assert case.add_auxiliary(parse_dyr(dyr_text, version=35))
    grid: MultiCircuit = psse_to_veragrid(case, logger=Logger())
    assert grid.generators[0].rms_template is None
    assert any(entry.status is PsseConversionStatus.UNRESOLVED for entry in case.conversion_report.entries)
