"""Run Microsoft's GridSFM-Open AC-OPF surrogate from a VeraGrid circuit.

Install VeraGrid and Microsoft's ``GridSFM/model`` package in the same Python
environment, then pass a compiled ``NumericalCircuit`` with at least 500 buses.
GridSFM-Open was trained on 500+ bus grids; smaller cases are out of
distribution. This bridge intentionally rejects DC/HVDC/VSC and three-phase
models because they are not represented by the released AC-OPF input schema.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
import VeraGridEngine.api as gce
from gridsfm import load_model, predict as gridsfm_predict

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.enumerations import BusMode


def numerical_circuit_to_gridsfm(nc: NumericalCircuit) -> dict[str, Any]:
    """Convert VeraGrid's compiled AC network to the GridSFM PyG-JSON schema.

    :param nc: Compiled numerical circuit from ``compile_numerical_circuit_at``.
    :return: A GridSFM ``.pyg.json`` compatible object.
    """
    if nc.nbus < 500:
        raise ValueError("GridSFM-Open is trained for 500+ buses; this circuit is OOD.")
    if nc.nhvdc or nc.nvsc:
        raise ValueError("This example does not convert HVDC/VSC devices to GridSFM.")

    bus = nc.bus_data
    gen = nc.generator_data
    load = nc.load_data
    branch = nc.passive_branch_data
    if np.any(bus.bus_types == BusMode.PQV_tpe.value):
        raise ValueError("Remote-voltage-control buses need an explicit GridSFM mapping.")

    bus_rows: list[list[float]] = []
    for i in range(nc.nbus):
        mode = int(bus.bus_types[i])
        matpower_type = 3 if mode == BusMode.Slack_tpe.value else 2 if mode == BusMode.PV_tpe.value else 1
        bus_rows.append([float(bus.Vnom[i]), float(matpower_type), 0.9, 1.1])

    gen_indices = np.flatnonzero(gen.active)
    gen_rows: list[list[float]] = []
    gen_buses: list[int] = []
    for i in gen_indices:
        gen_buses.append(int(gen.bus_idx[i]))
        gen_rows.append([
            float(gen.snom[i] if gen.snom[i] > 0.0 else nc.Sbase), 0.0,
            float(gen.pmin[i] / nc.Sbase), float(gen.pmax[i] / nc.Sbase), 0.0,
            float(gen.qmin[i] / nc.Sbase), float(gen.qmax[i] / nc.Sbase),
            float(gen.v[i]), float(gen.cost_2[i] * nc.Sbase ** 2),
            float(gen.cost_1[i] * nc.Sbase), float(gen.cost_0[i]),
        ])

    load_indices = np.flatnonzero(load.active)
    load_rows: list[list[float]] = []
    load_buses: list[int] = []
    for i in load_indices:
        load_buses.append(int(load.bus_idx[i]))
        load_rows.append([float(load.S[i].real / nc.Sbase), float(load.S[i].imag / nc.Sbase)])

    shunt_rows: list[list[float]] = []
    shunt_buses: list[int] = []
    shunt = nc.shunt_data
    for i in np.flatnonzero(shunt.active):
        shunt_buses.append(int(shunt.bus_idx[i]))
        shunt_rows.append([float(shunt.Y[i].imag / nc.Sbase), float(shunt.Y[i].real / nc.Sbase)])

    edges: dict[str, Any] = {}
    for family, selector in (("ac_line", ~branch.is_transformer), ("transformer", branch.is_transformer)):
        indices = np.flatnonzero(branch.active & selector)
        rows: list[list[float]] = []
        senders: list[int] = []
        receivers: list[int] = []
        for i in indices:
            senders.append(int(branch.F[i]))
            receivers.append(int(branch.T[i]))
            tap = float(branch.m_taps[i])
            shift = float(branch.tau_taps[i])
            rating_pu = float(branch.rates[i] / nc.Sbase)
            if family == "ac_line":
                rows.append([-3.141592653589793, 3.141592653589793,
                             float(branch.B[i] / 2.0), float(branch.B[i] / 2.0),
                             float(branch.R[i]), float(branch.X[i]),
                             rating_pu, 0.0, 0.0])
            else:
                rows.append([-3.141592653589793, 3.141592653589793,
                             float(branch.R[i]), float(branch.X[i]),
                             rating_pu, 0.0, 0.0,
                             tap, shift, float(branch.B[i] / 2.0), float(branch.B[i] / 2.0)])
        if indices.size:
            edges[family] = {"senders": senders, "receivers": receivers, "features": rows}

    edges["generator_link"] = {"senders": list(range(len(gen_buses))), "receivers": gen_buses}
    edges["load_link"] = {"senders": list(range(len(load_buses))), "receivers": load_buses}
    if shunt_buses:
        edges["shunt_link"] = {"senders": list(range(len(shunt_buses))), "receivers": shunt_buses}

    return {"grid": {"nodes": {"bus": bus_rows, "generator": gen_rows,
                                  "load": load_rows, "shunt": shunt_rows}, "edges": edges}}


def predict(nc: NumericalCircuit, checkpoint: Path) -> dict[str, Any]:
    """Run GridSFM-Open and return per-unit bus, generator, and branch outputs.

    :param nc: Compiled VeraGrid numerical circuit.
    :param checkpoint: Local GridSFM checkpoint (for example v1.1).
    :return: Model output with MW flow arrays added as ``Pij_mw`` etc.
    """
    # GridSFM's maintained single-graph loader is used to preserve its own
    # topology positional encodings, graph transforms, and output conventions.
    scenario = numerical_circuit_to_gridsfm(nc)
    temporary = Path("gridsfm_veragrid_input.pyg.json")
    temporary.write_text(json.dumps(scenario))
    try:
        model = load_model(str(checkpoint), device="cuda:0" if torch.cuda.is_available() else "cpu")
        out = gridsfm_predict(model, str(temporary))
    finally:
        temporary.unlink(missing_ok=True)
    for key in ("Pij", "Qij", "Pji", "Qji"):
        out[f"{key}_mw"] = out[key] * nc.Sbase
    out["Pg_mw"] = out["Pg"] * nc.Sbase
    out["Qg_mvar"] = out["Qg"] * nc.Sbase
    return out


def main() -> None:
    """Load a VeraGrid file, compile it, run GridSFM, and print summaries."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path, help="VeraGrid .gridcal/.veragrid input file")
    parser.add_argument("checkpoint", type=Path, help="GridSFM-Open checkpoint .pt")
    args = parser.parse_args()

    circuit = gce.open_file(str(args.grid))
    nc = gce.compile_numerical_circuit_at(circuit)
    result = predict(nc, args.checkpoint)
    print(f"Feasibility probability: {result['feas']:.4f}")
    print(f"Generator dispatch [MW]: {result['Pg_mw']}")
    print(f"From-end branch active power [MW]: {result['Pij_mw']}")
    print(f"To-end branch active power [MW]: {result['Pji_mw']}")


if __name__ == "__main__":
    main()
