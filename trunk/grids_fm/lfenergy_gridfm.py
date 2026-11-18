"""Bridge a VeraGrid ``NumericalCircuit`` to LF Energy's GridFM GraphKit.

GraphKit is a research toolkit rather than one universal released checkpoint:
inference needs a task-matched model checkpoint, its YAML architecture/task
configuration, and the normalizer statistics used to train it. This example
builds the GraphKit graph from the numerical circuit and provides a strict
handoff point for the project's inference runtime. It does not pretend that a
random/un-normalized graph is a valid pretrained-model input.

Install ``gridfm-graphkit`` (Python 3.10–3.12) plus a matching PyTorch/PyG
stack, and supply a checkpoint/config/normalizer trained for PowerFlow or
OptimalPowerFlow. For a production inference pipeline, GraphKit's documented
``predict`` CLI is the supported runner; the current CLI consumes GraphKit
scenario datasets rather than an in-memory VeraGrid object.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import VeraGridEngine.api as gce
from gridfm_graphkit.datasets.graph_builder import build_hetero_data

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit


def numerical_circuit_to_graphkit_tables(
    nc: NumericalCircuit,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build GraphKit's bus, generator, and branch feature tables.

    GraphKit's documented graph builder consumes these feature columns. The
    returned tables represent a single snapshot and preserve VeraGrid's bus
    index order. ``pf/qf/pt/qt`` are placeholders: the graph is an inference
    input, and these labels must be masked by the model's task pipeline.

    :param nc: Compiled single-phase numerical circuit.
    :return: Bus, generator, and branch tables in GraphKit feature layout.
    """
    bus_data = nc.bus_data
    generator_data = nc.generator_data
    load_data = nc.load_data
    branch_data = nc.passive_branch_data
    admittance = nc.get_admittance_matrices()

    bus_p = np.zeros(nc.nbus)
    bus_q = np.zeros(nc.nbus)
    np.add.at(bus_p, load_data.bus_idx[load_data.active], load_data.S[load_data.active].real)
    np.add.at(bus_q, load_data.bus_idx[load_data.active], load_data.S[load_data.active].imag)

    bus_types = bus_data.bus_types
    is_ref = bus_types == 3
    is_pv = bus_types == 2
    is_pq = bus_types == 1
    bus_df = pd.DataFrame({
        "bus": np.arange(nc.nbus, dtype=np.int64),
        "Pd": bus_p,
        "Qd": bus_q,
        "Qg": np.zeros(nc.nbus),
        "Vm": np.abs(bus_data.Vbus),
        "Va": np.angle(bus_data.Vbus, deg=True),
        "PQ": is_pq.astype(np.int64),
        "PV": is_pv.astype(np.int64),
        "REF": is_ref.astype(np.int64),
        "min_vm_pu": bus_data.Vmin,
        "max_vm_pu": bus_data.Vmax,
        "min_q_mvar": generator_data.get_qmin_per_bus(),
        "max_q_mvar": generator_data.get_qmax_per_bus(),
        "GS": admittance.Yshunt_bus.real,
        "BS": admittance.Yshunt_bus.imag,
        "vn_kv": bus_data.Vnom,
    })

    active_generators = np.flatnonzero(generator_data.active)
    gen_df = pd.DataFrame({
        "gen_index": np.arange(active_generators.size, dtype=np.int64),
        "bus": generator_data.bus_idx[active_generators],
        "p_mw": generator_data.p[active_generators],
        "min_p_mw": generator_data.pmin[active_generators],
        "max_p_mw": generator_data.pmax[active_generators],
        "cp0_eur": generator_data.cost_0[active_generators],
        "cp1_eur_per_mw": generator_data.cost_1[active_generators],
        "cp2_eur_per_mw2": generator_data.cost_2[active_generators],
        "in_service": np.ones(active_generators.size, dtype=np.int64),
    })

    active_branches = np.flatnonzero(branch_data.active)
    branch_df = pd.DataFrame({
        "from_bus": branch_data.F[active_branches],
        "to_bus": branch_data.T[active_branches],
        "pf": np.zeros(active_branches.size),
        "qf": np.zeros(active_branches.size),
        "pt": np.zeros(active_branches.size),
        "qt": np.zeros(active_branches.size),
        "Yff_r": admittance.yff[active_branches].real,
        "Yff_i": admittance.yff[active_branches].imag,
        "Yft_r": admittance.yft[active_branches].real,
        "Yft_i": admittance.yft[active_branches].imag,
        "Ytt_r": admittance.ytt[active_branches].real,
        "Ytt_i": admittance.ytt[active_branches].imag,
        "Ytf_r": admittance.ytf[active_branches].real,
        "Ytf_i": admittance.ytf[active_branches].imag,
        "tap": nc.active_branch_data.tap_module[active_branches],
        "ang_min": np.full(active_branches.size, -180.0),
        "ang_max": np.full(active_branches.size, 180.0),
        "rate_a": branch_data.rates[active_branches],
        "br_status": np.ones(active_branches.size, dtype=np.int64),
    })
    return bus_df, gen_df, branch_df


def build_graphkit_graph(nc: NumericalCircuit) -> Any:
    """Use GraphKit's own shared graph builder on VeraGrid-derived tables.

    :param nc: Compiled single-phase numerical circuit.
    :return: PyTorch Geometric ``HeteroData`` graph in GraphKit layout.
    """
    bus_df, gen_df, branch_df = numerical_circuit_to_graphkit_tables(nc)

    # To run TS, all we do is to build batches
    # let AI figure it out
    return build_hetero_data(bus_df, gen_df, branch_df)


def main() -> None:
    """Compile a VeraGrid file and demonstrate the GraphKit graph handoff."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", nargs="?", type=Path,
                        default=Path(__file__).resolve().parents[2] / "src/tests/data/grids/case14.matpower",
                        help="VeraGrid grid file (default: bundled IEEE 14-bus case)")
    parser.add_argument("--task", choices=("PowerFlow", "OptimalPowerFlow"),
                        default="PowerFlow")
    parser.add_argument("--config", type=Path, help="Matching GraphKit YAML config")
    parser.add_argument("--checkpoint", type=Path, help="Task-matched model checkpoint")
    parser.add_argument("--normalizer-stats", type=Path,
                        help="Normalizer stats from the checkpoint's training run")
    args = parser.parse_args()

    circuit = gce.open_file(str(args.grid))
    nc = gce.compile_numerical_circuit_at(circuit)
    graph = build_graphkit_graph(nc)
    print(graph)
    print("GraphKit graph built from NumericalCircuit. Model inference is not implemented.")

    if args.config is None and args.checkpoint is None and args.normalizer_stats is None:
        return
    elif args.config is None or args.checkpoint is None or args.normalizer_stats is None:
        parser.error("Provide --config, --checkpoint, and --normalizer-stats to run a trained model. "
                     "GraphKit's supported CLI currently predicts from its scenario dataset format; "
                     "an in-memory VeraGrid inference runner requires the matching task pipeline.")
    elif not args.config.is_file() or not args.checkpoint.is_file() or not args.normalizer_stats.is_file():
        parser.error("The selected GraphKit config, checkpoint, and normalizer statistics must exist.")
    else:
        # Normalization and task masking are required before checkpoint inference.
        parser.error("GraphKit checkpoint inference is not yet wired here: the installed public "
                     "predict path expects a GraphKit scenario dataset. The graph conversion above "
                     "is the reviewed VeraGrid-to-GraphKit boundary.")


if __name__ == "__main__":
    main()
