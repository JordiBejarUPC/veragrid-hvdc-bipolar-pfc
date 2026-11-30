"""Native VSC phase-control reference check kept in the lab: its oracle carries IP-restricted project data."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit

import VeraGridEngine.IO.dgs.devices as dgs_dev
import hashlib
import json
from pathlib import Path



DATA = Path(__file__).resolve().parent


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

