# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Native ElmSvs controlled-node resolution must not fall back to the local bus silently."""
from __future__ import annotations

import pytest

import VeraGridEngine.Devices as dev
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import ElmSvs
from VeraGridEngine.IO.dgs.dgs_to_veragrid import _add_elmsvs_devices


def _import_voltage_controlled_svs(control_node: str | None) ->tuple[dev.ControllableShunt, dev.Bus, Logger]:
    """Import one voltage-controlled SVC connected to a single local bus.

    :param control_node: Exported cpCtrlNode reference.
    :return: Imported shunt, its local bus and the import logger.
    """
    source: DgsCircuit = DgsCircuit()
    svs: ElmSvs = ElmSvs()
    svs.ID = 'svc_1'
    svs.loc_name = 'SVC North'
    svs.i_ctrl = 1
    svs.qmax = 50.0
    svs.qmin = -50.0
    svs.cpCtrlNode = control_node
    source.elmsvss.append(svs)
    grid: dev.MultiCircuit = dev.MultiCircuit()
    local: dev.Bus = dev.Bus(name='local', Vnom=110.0)
    grid.add_bus(local)
    logger: Logger = Logger()
    _add_elmsvs_devices(dgs_grid=source, grid=grid, stacubic_dict=dict({'svc_1': list((0,))}),
                        use_vsc_for_injections=False, use_dynamic_information=False, logger=logger,
                        cubics_by_objid=dict(), bus_by_term_id=dict({'local_term': local}))
    shunt: dev.ControllableShunt = grid.controllable_shunts[0]
    return shunt, local, logger


def test_unresolved_svs_control_node_is_warned() -> None:
    """A named but missing controlled node keeps the local fallback and is reported.

    :return: None.
    """
    shunt: dev.ControllableShunt
    local: dev.Bus
    logger: Logger
    shunt, local, logger = _import_voltage_controlled_svs('missing_term')
    assert shunt.control_bus is None or shunt.control_bus is local
    warnings: list[str] = list(f'{entry.device} {entry.msg}' for entry in logger.entries
                               if entry.device_class == 'ElmSvs' and 'missing_term' in entry.msg
                               and entry.device == 'SVC North' and entry.severity.name == 'Warning')
    assert len(warnings) == 1, warnings


@pytest.mark.parametrize('control_node', (None, '', 'local_term'))
def test_local_or_resolved_svs_control_node_is_not_warned(control_node: str | None) -> None:
    """An empty reference means local control; a resolved one needs no report.

    :param control_node: Exported cpCtrlNode reference.
    :return: None.
    """
    logger: Logger
    logger = _import_voltage_controlled_svs(control_node)[2]
    assert not any(entry.device_class == 'ElmSvs' for entry in logger.entries)
