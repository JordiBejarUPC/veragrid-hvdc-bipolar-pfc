# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Exercise representative OpenDSS benchmark cases end to end."""
from pathlib import Path
import shutil

import pytest

from benchmarks.protection_opendss.run import (BenchmarkCase, Comparison, ComparisonStatus, DssObservation,
                                                Family, calculate_case, make_cases, run_dss)


@pytest.mark.parametrize('case_name, expected', [
    ('fault_line_line_0.01', ComparisonStatus.PASS),
    ('end_to_end_ground_1000_0.001', ComparisonStatus.PASS),
    ('phase_curve_boundary_0.999', ComparisonStatus.PASS),
    ('ground_instant_5000_breaker_0.05', ComparisonStatus.DIFFERENT),
    ('directional_ground_45', ComparisonStatus.PASS),
    ('distance_ground_0.7', ComparisonStatus.PASS),
    ('negative_voltage_ground_0.001', ComparisonStatus.PASS),
    ('reverse_power_ground_terminal_2_1', ComparisonStatus.PASS),
    ('fuse_sequence_ground_1000_0.01', ComparisonStatus.PASS),
    ('fuse_recloser_ground_0.3', ComparisonStatus.PASS),
    ('fuse_recloser_three_phase_0.05', ComparisonStatus.PASS),
    ('recloser_end_to_end_3_shots', ComparisonStatus.PASS),
])
def test_opendss_benchmark_case(case_name: str, expected: ComparisonStatus) -> None:
    """Run the actual OpenDSS executable and compare a representative case.

    :param case_name: Stable case identifier.
    :param expected: Expected comparison outcome, including known model differences.
    :return: None.
    """
    found: str | None = shutil.which('OpenDSSC')
    if found is None:
        pytest.skip('The optional local OpenDSS-C executable is unavailable')
    else:
        pass
    executable: Path = Path(found)
    case: BenchmarkCase = next(item for item in make_cases() if item.name == case_name)
    observation: DssObservation = run_dss(executable, case)
    comparisons: list[Comparison] = calculate_case(case, observation)
    assert comparisons
    assert all(result.status == expected for result in comparisons)


def test_opendss_coordination_pair_benchmark() -> None:
    """Compare a primary and backup on separately solved unchanged faults.

    :return: None.
    """
    found: str | None = shutil.which('OpenDSSC')
    if found is None:
        pytest.skip('The optional local OpenDSS-C executable is unavailable')
    else:
        pass
    executable: Path = Path(found)
    case: BenchmarkCase = next(item for item in make_cases() if item.name == 'coordination_ground_1000_10000')
    primary: BenchmarkCase = BenchmarkCase('primary', Family.PHASE_INVERSE, case.fault,
                                            case.resistance, pickup=case.pickup,
                                            breaker=case.breaker, multiplier=case.multiplier)
    backup: BenchmarkCase = BenchmarkCase('backup', Family.PHASE_INVERSE, case.fault,
                                           case.resistance, pickup=case.backup_pickup,
                                           breaker=case.breaker, multiplier=1.5)
    observation: DssObservation = run_dss(executable, primary)
    observation.secondary = run_dss(executable, backup)
    comparisons: list[Comparison] = calculate_case(case, observation)
    assert len(comparisons) == 2
    assert all(result.status == ComparisonStatus.PASS for result in comparisons)
