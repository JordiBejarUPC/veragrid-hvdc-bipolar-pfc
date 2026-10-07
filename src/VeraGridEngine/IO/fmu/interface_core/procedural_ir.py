# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Any

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.procedural_logic import procedural_logic_to_dict
from VeraGridEngine.IO.fmu.interface_core.export_ir import ExportLogicEntry


SUPPORTED_LOGIC_TYPES = {
    "fixed_sample",
    "sampled_value",
    "flipflop",
    "pickup_dropoff",
    "reset_on_rising_edge",
    "delayed_threshold_latch",
}


def build_logic_entries(block: Block) -> tuple[ExportLogicEntry, ...]:
    """Execute the `build_logic_entries` operation.

    :param block: Function input.
    :return: Function result.
    """
    serialized = procedural_logic_to_dict(block.procedural_logic)
    entries: list[ExportLogicEntry] = []
    for index, item in enumerate(serialized):
        logic_type = str(item.get("logic_type", ""))
        if logic_type not in SUPPORTED_LOGIC_TYPES:
            raise ValueError(f"Unsupported procedural logic type for FMU export: {logic_type!r}")
        entries.append(
            ExportLogicEntry(
                index=index,
                logic_type=logic_type,
                name=str(item.get("name", "")),
                data=dict(item),
            )
        )
    return tuple(entries)


def export_logic_manifest(entries: tuple[ExportLogicEntry, ...]) -> list[dict[str, Any]]:
    """Execute the `export_logic_manifest` operation.

    :param entries: Function input.
    :return: Function result.
    """
    return [dict(entry.data) for entry in entries]
