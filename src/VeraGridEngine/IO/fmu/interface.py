# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Public FMI model-to-FMU interface."""

from __future__ import annotations

from pathlib import Path

from VeraGridEngine.IO.fmu.compiler import FmuCompilerSession
from VeraGridEngine.IO.fmu.interface_core.api import export_fmu as export_co_simulation_fmu
from VeraGridEngine.IO.fmu.config import ExportConfig, InterfaceType
from VeraGridEngine.IO.fmu.interface_model_exchange.api import export_fmu_me


def export_model_as_fmu(
    model: object,
    config: ExportConfig,
    compiler_session: FmuCompilerSession | None = None,
) -> Path:
    """Export one VeraGrid model through its selected FMI interface.

    :param model: VeraGrid symbolic model to export.
    :param config: Shared FMI export configuration.
    :param compiler_session: Optional caller-owned compiler session.
    :return: Path to the packaged FMU archive.
    """

    if config.interface_type == InterfaceType.CO_SIMULATION:
        return export_co_simulation_fmu(model, config, compiler_session)
    if config.interface_type == InterfaceType.MODEL_EXCHANGE:
        return export_fmu_me(model, config, compiler_session)
    raise ValueError("Unsupported FMI interface type")
