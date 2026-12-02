# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import the DFIG RMS v5 and make its static model an ideal voltage source.

Run this file with ``src`` configured as a Python source root.

In RMS the GSC and stator ElmGenstat are ideal voltage sources (``iSimModel = 2``
with ``uk = 0`` and ``Pcu = 0``): each imposes the voltage of its bus and the
network decides its power. The DGS import turns them into StaticGenerator PQ
injections (``av_mode = constq``), so the static model and the dynamic model
describe different devices.

The correction, made in memory after the import, adapts the static model to the
dynamic one: each StaticGenerator is replaced by an ExternalGrid in VD mode with
``r = 0`` and ``x = 0`` (an ideal voltage source) on the same bus, and the RMS
model of the StaticGenerator is moved to that ExternalGrid. The voltage
set point is the ElmGenstat's own one in the DGS (``usetp = 1`` pu,
``phiini = 0``), not a power-flow result. The power of each source is then an
output of the power flow, as in the dynamic model.

The corrected circuit is saved as a ``.veragrid`` file, reloaded and solved
again to check it.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Injections.external_grid import ExternalGrid
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode, ExternalGridMode

# DGS identifiers of the ElmGenstat that RMS models as ideal voltage sources.
DFIG_SOURCE_IDS: tuple[str, ...] = ("965", "966")

# Voltage set point of both ElmGenstat rows in the DGS: usetp (pu) and phiini (deg).
SOURCE_VM_PU: float = 1.0
SOURCE_VA_DEG: float = 0.0


def get_dfig_static_generators(grid: MultiCircuit) -> List[StaticGenerator]:
    """
    Return the DFIG static generators that act as voltage sources in RMS.

    :param grid: Imported circuit.
    :return: GSC and stator static generators.
    """
    sources: List[StaticGenerator] = list()
    device: StaticGenerator
    for device in grid.get_static_generators():
        if device.idtag in DFIG_SOURCE_IDS:
            sources.append(device)
        else:
            pass
    return sources


def get_dfig_external_grids(grid: MultiCircuit) -> List[ExternalGrid]:
    """
    Return the ideal-source external grids of the DFIG static generators.

    :param grid: Corrected circuit.
    :return: External grids whose substituted device is a DFIG source.
    """
    sources: List[ExternalGrid] = list()
    device: ExternalGrid
    for device in grid.get_external_grids():
        if device.substituted_device_id in DFIG_SOURCE_IDS:
            sources.append(device)
        else:
            pass
    return sources


def replace_with_ideal_voltage_source(grid: MultiCircuit, source: StaticGenerator) -> ExternalGrid:
    """
    Replace one static generator by an ideal-voltage-source external grid.

    The external grid takes the bus, the name and the RMS model of the static
    generator, the very block object, so the signals it shares with the other
    DFIG model stay connected; the static generator is then removed, so the bus
    keeps a single device with a single RMS model.

    :param grid: Circuit to correct in memory.
    :param source: Static generator that is an ideal voltage source in RMS.
    :return: The external grid now on the bus.
    """
    bus: Bus = source.bus
    # VD with r = x = 0 is VeraGrid's ideal slack source: it fixes Vm and Va.
    external: ExternalGrid = ExternalGrid(name=source.name, substituted_device_id=source.idtag,
                                          Vm=SOURCE_VM_PU, Va=float(np.radians(SOURCE_VA_DEG)),
                                          P=0.0, Q=0.0, r=0.0, x=0.0, mode=ExternalGridMode.VD)
    grid.add_external_grid(bus=bus, api_obj=external)
    # The template is kept as the model's reference when the file is saved; its
    # assignment builds a fresh copy, which the original block then replaces.
    external.rms_template = source.rms_template
    external.rms_model = source.rms_model
    grid.delete_static_generator(source)
    print(f"  {source.name}: StaticGenerator ({source.P} MW, {source.Q} Mvar) -> ExternalGrid VD "
          f"{SOURCE_VM_PU} pu, {SOURCE_VA_DEG} deg, r = x = 0, on bus {bus.name}", flush=True)
    return external


def print_power_flow(grid: MultiCircuit, pf: gce.PowerFlowResults, label: str) -> None:
    """
    Print the convergence and the DFIG bus voltages and powers of a power flow.

    :param grid: Solved circuit.
    :param pf: Power flow results.
    :param label: Heading of the printout.
    :return: None.
    """
    print(f"{label}: converged={bool(pf.converged)}", flush=True)
    index: int
    bus: Bus
    for index, bus in enumerate(grid.buses):
        if bus.name in ("BUS2", "DFIG_GSC_Bus", "DFIG_Stator__Bus"):
            voltage: complex = complex(pf.voltage[index])
            power: complex = complex(pf.Sbus[index])
            print(f"  {bus.name}: {abs(voltage):.6f} pu, {np.degrees(np.angle(voltage)):.4f} deg, "
                  f"injection {power.real:.4f} MW, {power.imag:.4f} Mvar", flush=True)
        else:
            pass


def main() -> None:
    """
    Import the DFIG, correct its static sources and save the circuit.

    :return: None.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    dgs_path: Path = repository / "trunk/dynamics/DFIG_RMS_v5_powerfactory_reference/DFIG_RMS_v5_Export_complete.dgs"
    output_path: Path = Path(__file__).resolve().parent / "DFIG_RMS_v5_ideal_sources.veragrid"

    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(dgs_path), use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    print_power_flow(grid, gce.power_flow(grid), "IMPORTED POWER FLOW (PQ sources)")

    # Adapt the static model to the dynamic one: ideal voltage sources.
    sources: List[StaticGenerator] = get_dfig_static_generators(grid)
    assert len(sources) == len(DFIG_SOURCE_IDS)
    print("CORRECTION", flush=True)
    source: StaticGenerator
    for source in sources:
        replace_with_ideal_voltage_source(grid, source)

    corrected: gce.PowerFlowResults = gce.power_flow(grid)
    print_power_flow(grid, corrected, "CORRECTED POWER FLOW (ideal sources)")
    assert corrected.converged

    # Save, reload and solve again.
    gce.save_file(grid, str(output_path))
    reloaded: MultiCircuit = gce.open_file(str(output_path))
    externals: List[ExternalGrid] = get_dfig_external_grids(reloaded)
    with_model: int = sum(1 for external in externals if not external.rms_model.empty())
    print(f"SAVED {output_path}", flush=True)
    print(f"RELOADED DFIG ideal sources {len(externals)}, with RMS model {with_model}, "
          f"DFIG static generators left {len(get_dfig_static_generators(reloaded))}", flush=True)
    print_power_flow(reloaded, gce.power_flow(reloaded), "RELOADED POWER FLOW")


if __name__ == "__main__":
    main()
