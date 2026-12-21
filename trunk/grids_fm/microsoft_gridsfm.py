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
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch
import VeraGridEngine.api as gce
from gridsfm import GridTransformerBackbone, load_from_hf, load_model, predict as gridsfm_predict

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.enumerations import BusMode


def numerical_circuit_to_gridsfm(nc: NumericalCircuit) -> dict[str, Any]:
    """Convert VeraGrid's compiled AC network to the GridSFM PyG-JSON schema.

    :param nc: Compiled numerical circuit from ``compile_numerical_circuit_at``.
    :return: A GridSFM ``.pyg.json`` compatible object.
    """
    if nc.nbus < 500:
        raise ValueError("GridSFM-Open is trained for 500+ buses; this circuit is OOD.")
    if nc.nhvdc or nc.nconv:
        raise ValueError("This example does not convert HVDC/VSC devices to GridSFM.")

    bus = nc.bus_data
    gen = nc.generator_data
    load = nc.load_data
    branch = nc.passive_branch_data
    if np.any(bus.is_dc) or np.any(branch.dc[branch.active]):
        raise ValueError("GridSFM-Open expects an AC network; DC buses/branches are not supported.")
    if np.any(bus.bus_types == BusMode.PQV_tpe.value) or np.any(bus.bus_types == BusMode.P_tpe.value):
        raise ValueError("Remote-voltage and P-only controlled buses need an explicit GridSFM mapping.")

    matpower_type = np.full(nc.nbus, BusMode.PQ_tpe.value, dtype=np.int64)
    matpower_type[bus.bus_types == BusMode.PV_tpe.value] = BusMode.PV_tpe.value
    matpower_type[bus.bus_types == BusMode.Slack_tpe.value] = BusMode.Slack_tpe.value
    bus_rows = np.column_stack((bus.Vnom, matpower_type, bus.Vmin, bus.Vmax)).tolist()

    gen_indices = np.flatnonzero(gen.active)
    gen_buses = gen.bus_idx[gen_indices].astype(np.int64).tolist()
    generator_mbase = np.where(gen.snom[gen_indices] > 0.0, gen.snom[gen_indices], nc.Sbase)
    gen_rows = np.column_stack((
        generator_mbase, gen.p[gen_indices] / nc.Sbase,
        gen.pmin[gen_indices] / nc.Sbase, gen.pmax[gen_indices] / nc.Sbase,
        gen.q[gen_indices] / nc.Sbase, gen.qmin[gen_indices] / nc.Sbase,
        gen.qmax[gen_indices] / nc.Sbase, gen.v[gen_indices],
        gen.cost_2[gen_indices] * nc.Sbase ** 2,
        gen.cost_1[gen_indices] * nc.Sbase, gen.cost_0[gen_indices],
    )).tolist()

    load_indices = np.flatnonzero(load.active)
    load_buses = load.bus_idx[load_indices].astype(np.int64).tolist()
    load_rows = np.column_stack((
        load.S[load_indices].real / nc.Sbase,
        load.S[load_indices].imag / nc.Sbase,
    )).tolist()

    shunt = nc.shunt_data
    shunt_indices = np.flatnonzero(shunt.active)
    shunt_buses = shunt.bus_idx[shunt_indices].astype(np.int64).tolist()
    shunt_base = bus.Vnom[shunt.bus_idx[shunt_indices]] ** 2 / nc.Sbase
    shunt_rows = np.column_stack((
        shunt.Y[shunt_indices].imag * shunt_base,
        shunt.Y[shunt_indices].real * shunt_base,
    )).tolist()

    edges: dict[str, Any] = {}
    tap_values = np.ones(nc.nbr, dtype=float)
    for branch_index, tap_profile in branch.m_taps.get_map().items():
        tap_values[branch_index] = float(np.asarray(tap_profile).reshape(-1)[0])
    shift_values = np.zeros(nc.nbr, dtype=float)
    for branch_index, shift_profile in branch.tau_taps.get_map().items():
        shift_values[branch_index] = float(np.asarray(shift_profile).reshape(-1)[0])

    for family, selector in (("ac_line", ~branch.is_transformer), ("transformer", branch.is_transformer)):
        indices = np.flatnonzero(branch.active & selector)
        rating_pu = branch.rates[indices] / nc.Sbase
        angle_min = np.full(indices.size, -np.pi / 6.0)
        angle_max = np.full(indices.size, np.pi / 6.0)
        if family == "ac_line":
            rows = np.column_stack((
                angle_min, angle_max, branch.B[indices] / 2.0, branch.B[indices] / 2.0,
                branch.R[indices], branch.X[indices], rating_pu, rating_pu, rating_pu,
            )).tolist()
        else:
            rows = np.column_stack((
                angle_min, angle_max, branch.R[indices], branch.X[indices],
                rating_pu, rating_pu, rating_pu, tap_values[indices], shift_values[indices],
                branch.B[indices] / 2.0, branch.B[indices] / 2.0,
            )).tolist()
        if indices.size:
            edges[family] = {
                "senders": branch.F[indices].astype(np.int64).tolist(),
                "receivers": branch.T[indices].astype(np.int64).tolist(),
                "features": rows,
            }

    edges["generator_link"] = {"senders": list(range(len(gen_buses))), "receivers": gen_buses}
    edges["load_link"] = {"senders": list(range(len(load_buses))), "receivers": load_buses}
    if shunt_buses:
        edges["shunt_link"] = {"senders": list(range(len(shunt_buses))), "receivers": shunt_buses}

    return {"grid": {"nodes": {"bus": bus_rows, "generator": gen_rows,
                                  "load": load_rows, "shunt": shunt_rows}, "edges": edges}}


def predict(
    nc: NumericalCircuit,
    checkpoint: Path | None = None,
    model: GridTransformerBackbone | None = None,
) -> dict[str, Any]:
    """Run GridSFM-Open and return per-unit bus, generator, and branch outputs.

    :param nc: Compiled VeraGrid numerical circuit.
    :param checkpoint: Optional local GridSFM checkpoint (for example v1.1).
    :param model: Optional preloaded GridSFM model for repeated benchmark calls.
    :return: Model output with MW flow arrays added as ``Pij_mw`` etc.
    """
    # GridSFM's maintained single-graph loader is used to preserve its own
    # topology positional encodings, graph transforms, and output conventions.
    scenario = numerical_circuit_to_gridsfm(nc)
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    if model is None:
        if checkpoint is not None:
            model = load_model(str(checkpoint), device=device)
        else:
            model = load_from_hf("microsoft/GridSFM_Open", device=device)
    with tempfile.TemporaryDirectory(prefix="veragrid_gridsfm_") as temporary_directory:
        temporary = Path(temporary_directory) / "scenario.pyg.json"
        temporary.write_text(json.dumps(scenario))
        out = gridsfm_predict(model, temporary)
    for key in ("Pij", "Qij", "Pji", "Qji"):
        out[f"{key}_mw"] = out[key] * nc.Sbase
    out["Pg_mw"] = out["Pg"] * nc.Sbase
    out["Qg_mvar"] = out["Qg"] * nc.Sbase
    active_line_indices = np.flatnonzero(nc.passive_branch_data.active & ~nc.passive_branch_data.is_transformer)
    active_transformer_indices = np.flatnonzero(nc.passive_branch_data.active & nc.passive_branch_data.is_transformer)
    flow_indices = np.concatenate((active_line_indices, active_transformer_indices))
    for key in ("Pij_mw", "Qij_mw", "Pji_mw", "Qji_mw"):
        branch_aligned = np.full(nc.nbr, np.nan)
        branch_aligned[flow_indices] = out[key].numpy()
        out[f"{key}_by_veragrid_branch"] = branch_aligned
    return out


def main() -> None:
    """Load a VeraGrid file, compile it, run GridSFM, and print summaries."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path, help="VeraGrid .gridcal/.veragrid input file")
    parser.add_argument("--checkpoint", type=Path, help="Optional local GridSFM-Open checkpoint .pt; defaults to Hugging Face")
    args = parser.parse_args()

    circuit = gce.open_file(str(args.grid))
    nc = gce.compile_numerical_circuit_at(circuit)
    result = predict(nc, args.checkpoint)
    generator_dispatch = result["Pg_mw"].numpy()
    active_flow = result["Pij_mw_by_veragrid_branch"]
    print(f"Feasibility probability: {result['feas']:.4f}")
    print(f"Predicted dispatch: {generator_dispatch.size} generators, "
          f"{generator_dispatch.sum():.1f} MW total")
    print(f"Predicted line flows: {np.isfinite(active_flow).sum()} active branches; "
          f"max |P_from|={np.nanmax(np.abs(active_flow)):.1f} MW")


if __name__ == "__main__":
    main()
