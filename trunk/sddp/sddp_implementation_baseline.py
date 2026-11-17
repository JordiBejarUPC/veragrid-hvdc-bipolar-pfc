# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Unmodified production SDDP implementation used as the benchmark baseline."""
from __future__ import annotations

from typing import Union

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.Clustering.clustering_results import ClusteringResults
from VeraGridEngine.Simulations.Sddp.sddp_driver_base import SddpDriverBase
from VeraGridEngine.Simulations.Sddp.sddp_options import SddpOptions
from VeraGridEngine.basic_structures import IntVec


def create_driver(
    grid: MultiCircuit,
    options: SddpOptions,
    time_indices: Union[IntVec, None],
) -> SddpDriverBase:
    """Create the production driver without changing its formulation or execution path.

    :param grid: Study circuit loaded afresh for one benchmark repetition.
    :param options: Immutable-equivalent options shared by benchmark implementations.
    :param time_indices: Optional time horizon supplied by the benchmark.
    :return: Production SDDP driver used as the comparison reference.
    """
    clustering_results: Union[ClusteringResults, None] = None

    # The baseline preserves the retained rebuild-on-solve comparison path.
    driver: SddpDriverBase = SddpDriverBase(
        grid=grid,
        options=options,
        time_indices=time_indices,
        clustering_results=clustering_results,
    )
    return driver
