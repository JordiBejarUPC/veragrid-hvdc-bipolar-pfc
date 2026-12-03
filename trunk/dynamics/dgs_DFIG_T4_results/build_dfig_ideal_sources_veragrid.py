# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import the DFIG RMS v5 and give its static model the dispatch of a DFIG.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``.

In RMS the GSC and stator ElmGenstat are ideal voltage sources (``iSimModel = 2``
with ``uk = 0`` and ``Pcu = 0``): each imposes the voltage of its bus and the
network decides its power. The DGS import turns them into StaticGenerator PQ
injections (``av_mode = constq``), so the static model and the dynamic model
describe different devices.

The correction, made in memory after the import, replaces each StaticGenerator
by a Generator on the same bus and moves the RMS model of the StaticGenerator,
the very block object, to it. BUS2 stays the only slack bus. The dispatch is
the one of a DFIG, whose DC link forces the GSC to carry the rotor power,
``P_gsc = -slip * P_stator``:

- stator: voltage-controlled Generator (PV) at the DGS ``usetp = 1`` pu with the
  DGS active power ``pgini = 20`` MW. Its angle is a power-flow result, as in
  the dynamic model, where the source angle comes from internal states.
- GSC: Generator with fixed P and Q (PQ), ``P = -slip_def * 20 = 4`` MW with
  the DSL ``slip_def = -0.2``, and ``Q = 0`` (the DGS ``qgini``).

Making both sources slack buses at 1 pu and 0 deg, the previous correction,
let the network impedances decide their power (3.27 MW stator, 3.91 MW GSC),
a split no DFIG near synchronous speed can hold.

A Generator, unlike an ExternalGrid or a StaticGenerator, starts its RMS model
from the power the power flow allocates to it (``gen_p``/``gen_q``, slack share
included), so no engine change is needed for the initial power.

The initialization adjustments of ``run_dfig_rms.prepare_model`` are then
written into the models' ``init_eqs`` (34 audited algebraic signals in 47
entries, 16 LPF states and 8 ``dpos``/``qpos`` outputs seeded with the filter
input), so the saved file carries them and no script has to apply them again.

The corrected circuit is saved as a ``.veragrid`` file, reloaded and solved
again to check it.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode, GeneratorControlMode
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms import prepare_model

# DGS identifiers of the ElmGenstat that RMS models as ideal voltage sources.
DFIG_SOURCE_IDS: tuple[str, ...] = ("965", "966")  # GSC, stator

# DGS identifiers of each source.
GSC_ID: str = "965"
STATOR_ID: str = "966"

# Voltage set point of both ElmGenstat rows in the DGS: usetp (pu).
SOURCE_VM_PU: float = 1.0

# Stator active power of the DGS (pgini, MW) and slip of the DSL (slip_def).
STATOR_P_MW: float = 20.0
SLIP_DEF: float = -0.2

# GSC dispatch: the rotor power through the DC link, and the DGS qgini.
GSC_P_MW: float = -SLIP_DEF * STATOR_P_MW
GSC_Q_MVAR: float = 0.0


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


def get_dfig_generators(grid: MultiCircuit) -> List[Generator]:
    """
    Return the generators that replace the DFIG static generators.

    :param grid: Corrected circuit.
    :return: Generators whose idtag is a DFIG source.
    """
    sources: List[Generator] = list()
    device: Generator
    for device in grid.get_generators():
        if device.idtag in DFIG_SOURCE_IDS:
            sources.append(device)
        else:
            pass
    return sources


def get_reference_bus_name(grid: MultiCircuit) -> str:
    """
    Return the first slack bus, which RMS uses as its angle reference.

    :param grid: Circuit.
    :return: Name of the first slack bus, or an empty string when there is none.
    """
    name: str = ""
    bus: Bus
    for bus in grid.buses:
        if name == "" and bus.is_slack:
            name = bus.name
        else:
            pass
    return name


def replace_with_generator(grid: MultiCircuit, source: StaticGenerator, p_mw: float, q_mvar: float,
                           control_mode: GeneratorControlMode) -> Generator:
    """
    Replace one static generator by a generator with the DFIG dispatch.

    The generator takes the bus, the name, the idtag and the RMS model of the
    static generator, the very block object, so the signals it shares with the
    other DFIG model stay connected; the static generator is removed first, so
    the bus keeps a single device with a single RMS model.

    :param grid: Circuit to correct in memory.
    :param source: Static generator that is a voltage source in RMS.
    :param p_mw: Active power set point (MW).
    :param q_mvar: Reactive power set point (Mvar), used when the control mode is Q.
    :param control_mode: V for the stator (PV), Q for the GSC (PQ).
    :return: The generator now on the bus.
    """
    bus: Bus = source.bus
    grid.delete_static_generator(source)
    generator: Generator = Generator(name=source.name, idtag=source.idtag, P=p_mw, Q=q_mvar, vset=SOURCE_VM_PU,
                                     control_mode=control_mode, Pmin=-9999.0)
    grid.add_generator(bus=bus, api_obj=generator)
    # The template is kept as the model's reference when the file is saved; its
    # assignment builds a fresh copy, which the original block then replaces.
    generator.rms_template = source.rms_template
    generator.rms_model = source.rms_model
    print(f"  {source.name}: StaticGenerator ({source.P} MW, {source.Q} Mvar) -> Generator {control_mode} "
          f"P={p_mw} MW, Q={q_mvar} Mvar, V={SOURCE_VM_PU} pu on bus {bus.name}", flush=True)
    return generator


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
    audit_output: Path = Path(__file__).resolve().parent / "DFIG_RMS_v5_ideal_sources"
    audit_output.mkdir(parents=True, exist_ok=True)

    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(dgs_path), use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    print_power_flow(grid, gce.power_flow(grid), "IMPORTED POWER FLOW (PQ sources)")

    # Adapt the static model to the dynamic one: stator PV, GSC PQ with the rotor power.
    sources: List[StaticGenerator] = get_dfig_static_generators(grid)
    assert len(sources) == len(DFIG_SOURCE_IDS)
    print("CORRECTION", flush=True)
    source: StaticGenerator
    for source in sources:
        if source.idtag == STATOR_ID:
            replace_with_generator(grid, source, STATOR_P_MW, 0.0, GeneratorControlMode.V)
        elif source.idtag == GSC_ID:
            replace_with_generator(grid, source, GSC_P_MW, GSC_Q_MVAR, GeneratorControlMode.Q)
        else:
            raise ValueError(f"Unexpected DFIG source {source.idtag}")

    # RMS takes the first slack bus as angle reference; it must still be BUS2.
    reference: str = get_reference_bus_name(grid)
    print(f"RMS ANGLE REFERENCE {reference}", flush=True)
    assert reference == "BUS2"

    # Store the audited initialization adjustments in the models' init_eqs.
    prepare_model(grid, repository / "trunk/dynamics/DFIG_RMS_v5_initialization_audit.md", audit_output)

    corrected: gce.PowerFlowResults = gce.power_flow(grid)
    print_power_flow(grid, corrected, "CORRECTED POWER FLOW (DFIG dispatch)")
    assert corrected.converged

    # Save, reload and solve again.
    gce.save_file(grid, str(output_path))
    reloaded: MultiCircuit = gce.open_file(str(output_path))
    generators: List[Generator] = get_dfig_generators(reloaded)
    with_model: int = sum(1 for generator in generators if not generator.rms_model.empty())
    print(f"SAVED {output_path}", flush=True)
    print(f"RELOADED DFIG ideal sources {len(generators)}, with RMS model {with_model}, "
          f"angle reference {get_reference_bus_name(reloaded)}, "
          f"DFIG static generators left {len(get_dfig_static_generators(reloaded))}", flush=True)
    print_power_flow(reloaded, gce.power_flow(reloaded), "RELOADED POWER FLOW")


if __name__ == "__main__":
    main()
