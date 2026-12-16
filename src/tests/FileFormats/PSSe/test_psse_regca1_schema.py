# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
# SPDX-License-Identifier: MPL-2.0
"""Release-specific REGCA1 source record layout checks."""

from VeraGridEngine.IO.raw.dyr_parser import parse_dyr
from VeraGridEngine.IO.raw.versioned.base.auxiliary import RecordStatus
from VeraGridEngine.IO.raw.versioned.base.dyr import DyrRecord
from VeraGridEngine.IO.raw.versioned.v33.dyr import RawDyrV33
from VeraGridEngine.IO.raw.versioned.v34.dyr import RawDyrV34


def test_regca1_direct_35_layout_preserves_every_source_field() -> None:
    """Parse the direct 35.2 converter assignment and retain every field.

    :return: None.
    """
    source: str = "1 'REGCA1' '01' 1 .02 10 .9 .4 1.2 1.3 .8 .4 -1 .02 .7 .5 -.5 .6 /"
    record: DyrRecord = parse_dyr(source, version=35).records[0]
    assert record.status is RecordStatus.VALID
    assert record.icons == (1,)
    assert len(record.parameters) == 14
    assert record.parameters[0].name == 'TG' and record.parameters[0].value == 0.02
    assert record.parameters[13].name == 'ACCEL' and record.parameters[13].value == 0.6
    assert RawDyrV33().get_model_schema('REGCA1') is not None
    assert RawDyrV34().get_model_schema('REGCA1') is not None


def test_version34_direct_renewable_record_layouts() -> None:
    """Version 34 retains the documented direct converter and plant fields.

    :return: None.
    """
    source: str = (
        "1 'REGCA1' '01' 1 .02 10 .9 .4 1.2 1.3 .8 .4 -1 .02 .7 .5 -.5 .6 /\n"
        "1 'REPCA1' '01' 0 0 0 '0' 0 0 1 .02 18 5 0 .05 0 0 0 .02 .1 -.1 -1 1 .43 -.43 "
        "1 .05 .25 -1 1 99 -99 1 0 .1 0 0 /\n"
    )
    records: list[DyrRecord] = parse_dyr(source, version=34).records
    assert all(record.status is RecordStatus.VALID for record in records)
    assert records[0].icons == (1,)
    assert len(records[0].parameters) == 14
    assert records[1].icons == (0, 0, 0, '0', 0, 0, 1)
    assert len(records[1].parameters) == 27
    assert records[1].parameters[0].name == 'TFLTR'
    assert records[1].parameters[-1].name == 'DUP'
    assert records[1].parameters[12].name == 'DBD2' and records[1].parameters[12].value == 1.0
    assert records[1].parameters[19].name == 'FDBD2' and records[1].parameters[19].value == 1.0
    version35: list[DyrRecord] = parse_dyr(source, version=35).records
    for record34, record35 in zip(records, version35):
        assert [(parameter.name, parameter.value) for parameter in record34.parameters] == [
            (parameter.name, parameter.value) for parameter in record35.parameters]


def test_version34_reecb1_parameter_positions() -> None:
    """Check every REECB1 constant against the published model table.

    :return: None.
    """
    source: str = "1 'REECB1' '01' 0 0 1 0 0 " + ' '.join(str(number) for number in range(25)) + ' /'
    record: DyrRecord = parse_dyr(source, version=34).records[0]
    assert record.status is RecordStatus.VALID
    assert record.icons == (0, 0, 1, 0, 0)
    assert [(parameter.name, parameter.value) for parameter in record.parameters] == list(zip(
        ('VDIP', 'VUP', 'TRV', 'DBD1', 'DBD2', 'KQV', 'IQH1', 'IQL1', 'VREF0', 'TP',
         'QMAX', 'QMIN', 'VMAX', 'VMIN', 'KQP', 'KQI', 'KVP', 'KVI', 'TIQ', 'DPMAX',
         'DPMIN', 'PMAX', 'PMIN', 'IMAX', 'TPORD'), range(25)))


def test_version33_direct_renewable_records_preserve_source_layouts() -> None:
    """Recognize direct renewable records found in version-33 ACTIVS cases.

    :return: None.
    """
    source: str = (
        "14199 'REGCA1' 1 1 .02 10 .9 .5 1.22 1.2 .8 .4 -1.3 .02 .7 0 0 .8 /\n"
        "14199 'REECA1' 1 0 0 0 0 0 0 .85 1.15 .033333 0 0 5 1.1 -1.1 0 0 0 .5 "
        "0 .436 -.436 1.1 .9 0 .1 18 5 0 .033333 99 -99 1 0 1.3 "
        "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 /\n"
    )
    records: list[DyrRecord] = list(parse_dyr(source, version=33).records)
    assert len(records) == 2
    assert all(record.status is RecordStatus.VALID for record in records)
    assert records[0].icons == (1,)
    assert len(records[0].parameters) == 14
    assert records[1].icons == (0, 0, 0, 0, 0, 0)
    assert len(records[1].parameters) == 45


def test_regca1_rejects_truncated_direct_record() -> None:
    """Retain an incomplete direct assignment as an invalid source record.

    :return: None.
    """
    source: str = "1 'REGCA1' '01' 1 .02 10 .9 .4 1.2 1.3 .8 .4 -1 .02 .7 .5 -.5 /"
    record: DyrRecord = parse_dyr(source, version=35).records[0]
    assert record.status is RecordStatus.INVALID
