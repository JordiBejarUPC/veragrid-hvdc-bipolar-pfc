"""Check native ElmVscmono mode evidence and safe RMS model selection."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit

import VeraGridEngine.IO.dgs.devices as dgs_dev

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode

from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from trunk.power_factory_validation.dgs_contract_variants.compare_exports import read_rows_by_path


def test_native_mode_exports_are_isolated_and_traces_are_reproducible() -> None:
    """Verify the downloaded native data before using it as an RMS oracle.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parents[3] / 'trunk/dynamics/dgs/native_elmvscmono_pf2024_20261120'
    manifest: dict[str, Any] = json.loads((folder / 'manifest.json').read_text())
    independent: dict[Any, dict[str, str]] = read_rows_by_path(folder / 'base_independent.dgs')
    coupled: dict[Any, dict[str, str]] = read_rows_by_path(folder / 'coupled.dgs')
    record: dict[str, Any]
    for record in manifest['cases']:
        label: str = record['label']
        dgs_path: Path = folder / (label + '.dgs')
        assert hashlib.sha256(dgs_path.read_bytes()).hexdigest() == record['dgs_sha256']
        assert record['load_flow_code'] == 0
        assert record['initialization_code'] == 0
        assert record['export_code'] == 0
        rows: dict[Any, dict[str, str]] = read_rows_by_path(dgs_path)
        if record['values']['iVIsource'] == 0:
            baseline: dict[Any, dict[str, str]] = coupled
        else:
            baseline = independent
        changes: list[tuple[str, str]] = list((key[0], field)
            for key, baseline_row in baseline.items() if key in rows
            for field, value in baseline_row.items() if rows[key].get(field) != value)
        if label in ('base_independent', 'coupled'):
            assert changes == list()
        else:
            assert changes == [('ElmVscmono', record['selector'])]
        if record['simulation_code'] == 0:
            csv_path: Path = folder / (label + '_powerfactory.csv')
            assert hashlib.sha256(csv_path.read_bytes()).hexdigest() == record['csv_sha256']
            with csv_path.open(newline='') as stream:
                trace: list[dict[str, str]] = list(csv.DictReader(stream))
            assert len(trace) == record['samples']
            assert float(trace[0]['time_s']) == 0.
            assert float(trace[-1]['time_s']) == pytest.approx(.2)
        else:
            assert label == 'coupled_internal_current_control'
            assert record['simulation_code'] == 1
            assert not (folder / (label + '_powerfactory.csv')).exists()


@pytest.mark.parametrize('label,active', (
    ('base_independent', True),
    ('coupled', True),
    ('coupled_modulation_one', True),
    ('internal_current_control', True),
    ('modulation_two', True),
    ('half_bridge', True),
    ('full_bridge', True),
    ('modulation_limit', False),
    ('coupled_half_bridge', False),
    ('coupled_full_bridge', False),
))
def test_native_mode_import_selects_only_implemented_equipment(label: str, active: bool) -> None:
    """Avoid applying coupled two-level equations to other converter modes.

    :param label: Native PowerFactory option case.
    :param active: Whether VeraGrid has the matching RMS equipment contract.
    :return: None.
    """
    folder: Path = Path(__file__).resolve().parents[3] / 'trunk/dynamics/dgs/native_elmvscmono_pf2024_20261120'
    path: Path = folder / (label + '.dgs')
    source: DgsCircuit = DgsCircuit()
    source.parse_dgs(str(path))
    native: Any = source.elmvscmonos[0]
    assert native.Rdc == pytest.approx(.004)
    assert native.Ldc == pytest.approx(40.)
    logger: Logger = Logger()
    circuit: Any = dgs_to_circuit(str(path), use_dynamic_information=True,
                                  dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    converter: Any = circuit.vsc_devices[0]
    assert converter.active is active
    if active:
        assert converter.rms_template.name == 'Grid Forming Converter'
    else:
        assert any('unsupported RMS equipment model' in entry.msg for entry in logger.entries)
