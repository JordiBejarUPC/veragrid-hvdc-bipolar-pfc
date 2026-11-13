"""Require exact native SVC imports to retain their operating point through RMS faults."""
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode

from trunk.power_factory_validation.native_svc_parity_20261113.validate_svc import validate_export


@pytest.mark.parametrize('label', ('svc_ctrl_0', 'svc_ctrl_1', 'svc_ctrl_2', 'svc_droop',
                                   'svc_bus_target', 'svc_fixed_cap', 'svc_astable'))
def test_native_svc_fault_workflow(label: str, tmp_path: Path) -> None:
    """Check parsing, power flow, initialization and the complete fault trace.

    :param label: Native exported contract.
    :param tmp_path: Isolated local trajectory output directory.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    native_path: Path = root / 'native' / (label + '.dgs')
    manifest: dict[str, Any] = json.loads((root / 'native/manifest.json').read_text())
    reference: dict[str, Any] = next(row for row in manifest['cases'] if row['label'] == label)
    assert hashlib.sha256(native_path.read_bytes()).hexdigest() == reference['sha256']
    row: dict[str, Any] = validate_export(native_path, tmp_path, True, True)
    assert row.get('error', None) is None
    assert row['power_flow_converged'] and row['initialized'] and row['rms_converged'] and row['finite']
    assert row['final_time_s'] == pytest.approx(.4, abs=1e-10)
    native: Any = np.genfromtxt(root / 'native' / (label + '_fault_powerfactory.csv'), delimiter=',', names=True)
    local: Any = np.genfromtxt(row['trace'], delimiter=',', names=True)
    keep: np.ndarray = np.r_[np.flatnonzero(np.diff(native['time_s']) > 1e-10), len(native) - 1]
    native = native[keep]
    valid: np.ndarray = (local['time_s'] > .002)
    for instant in (.1, .2):
        valid &= np.abs(local['time_s'] - instant) > .002
    expected_q: np.ndarray = np.interp(local['time_s'], native['time_s'], -native['q_mvar'])
    expected_voltage: np.ndarray = np.interp(local['time_s'], native['time_s'], native['voltage_pu'])
    assert np.max(np.abs(local['Native_SVC_Q'][valid] - expected_q[valid])) < 1e-3
    assert np.max(np.abs(local['Native_SVC_Vm'][valid] - expected_voltage[valid])) < 1e-6


def test_native_svc_q_control_save_reload(tmp_path: Path) -> None:
    """Preserve the native Q target using the existing static-generator format.

    :param tmp_path: Temporary saved-grid directory.
    :return: None.
    """
    native: Path = Path(__file__).resolve().parent / 'native/svc_ctrl_2.dgs'
    grid: gce.MultiCircuit = dgs_to_circuit(
        str(native), use_dynamic_information=True,
        dynamic_simulation_mode=DynamicSimulationMode.RMS)
    assert len(grid.static_generators) == 1
    assert len(grid.controllable_shunts) == 0
    filename: Path = tmp_path / 'native_svc_q.veragrid'
    gce.save_file(grid, str(filename))
    loaded: gce.MultiCircuit = gce.open_file(str(filename))
    assert loaded.static_generators[0].Q == pytest.approx(5.)
    result: gce.PowerFlowResults = gce.power_flow(loaded)
    assert result.converged
    assert result.St[0].imag == pytest.approx(5., abs=1e-5)
