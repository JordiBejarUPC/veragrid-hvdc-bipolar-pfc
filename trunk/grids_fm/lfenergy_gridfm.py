"""Bridge a VeraGrid ``NumericalCircuit`` to LF Energy's GridFM GraphKit.

GraphKit is a research toolkit rather than one universal released checkpoint:
inference needs a task-matched model checkpoint, its YAML architecture/task
configuration, and the normalizer statistics used to train it. This example
builds GraphKit graphs from numerical circuits and runs batched in-memory
power-flow inference with an already loaded matching task and normalizer.

Install ``gridfm-graphkit`` (Python 3.10–3.12) plus a matching PyTorch/PyG
stack, and supply a checkpoint/config/normalizer trained for PowerFlow or
OptimalPowerFlow. The time-series function below supports PowerFlow only.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import VeraGridEngine.api as gce
from torch_geometric.data import Batch, HeteroData
from gridfm_graphkit.datasets.graph_builder import build_hetero_data
from gridfm_graphkit.datasets.globals import PD_H, QD_H, QG_H, PG_H, VN_KV, VM_H, VA_H, VM_OUT, VA_OUT
from gridfm_graphkit.datasets.normalizers import HeteroDataMVANormalizer
from gridfm_graphkit.datasets.task_transforms import PowerFlowTransforms
from gridfm_graphkit.io.param_handler import NestedNamespace, get_task
from torch_geometric.loader import DataLoader

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.power_flow_ts_driver import PowerFlowTimeSeriesDriver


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

    return build_hetero_data(bus_df, gen_df, branch_df)


def create_time_series_task(
    circuit: gce.MultiCircuit,
    time_indices: np.ndarray,
    args: NestedNamespace,
) -> tuple[torch.nn.Module, HeteroDataMVANormalizer]:
    """Create a fresh PowerFlow task and fit its normalizer on training inputs.

    :param circuit: Grid with time profiles.
    :param time_indices: Training indices only, excluding validation and test.
    :param args: GraphKit PowerFlow architecture and training configuration.
    :return: Randomly initialized task and its fitted normalizer.
    """
    if len(time_indices) == 0 or args.task.task_name != "PowerFlow":
        raise ValueError("Provide training indices and a PowerFlow configuration")
    else:
        pass
    powers: list[np.ndarray] = list()
    max_voltage: float = 0.0
    base_mva: float = float(circuit.Sbase)
    for t in time_indices:
        nc: NumericalCircuit = gce.compile_numerical_circuit_at(circuit, t_idx=int(t))
        graph: HeteroData = build_graphkit_graph(nc)
        bus: np.ndarray = graph["bus"].x.numpy()
        gen: np.ndarray = graph["gen"].x.numpy()
        powers.append(bus[:, [PD_H, QD_H, QG_H]].reshape(-1))
        powers.append(gen[:, PG_H])
        max_voltage = max(max_voltage, float(np.max(bus[:, VN_KV])))
    all_powers: np.ndarray = np.concatenate(powers)
    nonzero: np.ndarray = all_powers[all_powers != 0]
    if nonzero.size == 0:
        raise ValueError("Training inputs need nonzero power")
    else:
        pass
    # Some imported cases omit nominal kV; keep their zero features finite.
    if max_voltage <= 0:
        max_voltage = 1.0
    else:
        pass
    scale: float = float(np.percentile(nonzero, 95))
    if scale <= 0:
        raise ValueError("The training power normalization scale must be positive")
    else:
        pass
    normalizer: HeteroDataMVANormalizer = HeteroDataMVANormalizer(args)
    normalizer.fit_from_dict(dict(baseMVA_orig=torch.tensor(base_mva),
                                  baseMVA=torch.tensor(scale),
                                  vn_kv_max=torch.tensor(max_voltage)))
    task: torch.nn.Module = get_task(args, [normalizer])
    return task, normalizer


def train_time_series(
    circuit: gce.MultiCircuit,
    time_indices: np.ndarray,
    task: torch.nn.Module,
    args: NestedNamespace,
    normalizer: HeteroDataMVANormalizer,
    epochs: int = 20,
    batch_size: int = 16,
    learning_rate: float = 0.001,
) -> np.ndarray:
    """Train the PowerFlow voltage outputs using in-memory VeraGrid solutions.

    The supplied task is updated in place. Its architecture and normalizer must
    match; use a fresh task for training from scratch or a loaded task to fine-tune.
    Only the supplied training indices are solved and used for optimization.

    :param circuit: Grid with time profiles.
    :param time_indices: Profile indices to use for training.
    :param task: GridFM PowerFlow task on CPU.
    :param args: Configuration matching the task.
    :param normalizer: Fitted normalizer matching the task.
    :param epochs: Number of training passes.
    :param batch_size: Number of scenarios per training batch.
    :param learning_rate: Adam learning rate.
    :return: Mean masked voltage loss for each epoch.
    """
    if len(time_indices) == 0 or epochs < 1 or batch_size < 1 or learning_rate <= 0:
        raise ValueError("Training indices, epochs, batch size, and learning rate must be positive")
    else:
        pass
    if args.task.task_name != "PowerFlow":
        raise ValueError("Only the PowerFlow task is supported")
    else:
        pass

    # Solve the requested operating points once; do not write scenario datasets.
    driver: PowerFlowTimeSeriesDriver = PowerFlowTimeSeriesDriver(
        grid=circuit, time_indices=time_indices, scn_idx=0)
    driver.run()
    if not np.all(driver.results.converged_values):
        raise ValueError("A training power flow did not converge")
    else:
        pass
    transform: PowerFlowTransforms = PowerFlowTransforms(args)
    graphs: list[HeteroData] = list()
    for row, t in enumerate(time_indices):
        nc: NumericalCircuit = gce.compile_numerical_circuit_at(circuit, t_idx=int(t))
        if abs(nc.Sbase - normalizer.baseMVA_orig) > 1e-6:
            raise ValueError("GridFM checkpoint and circuit must use the same base MVA")
        else:
            pass
        graph: HeteroData = build_graphkit_graph(nc)
        solved_voltage: np.ndarray = driver.results.voltage[row]
        graph["bus"].y[:, VM_H] = torch.as_tensor(np.abs(solved_voltage), dtype=torch.float32)
        graph["bus"].y[:, VA_H] = torch.as_tensor(np.angle(solved_voltage, deg=True), dtype=torch.float32)
        normalizer.transform(graph)
        graphs.append(transform(graph))

    # Optimize only the voltage components that the PF mask asks the model to predict.
    loader: DataLoader = DataLoader(graphs, batch_size=batch_size, shuffle=True)
    optimizer: torch.optim.Adam = torch.optim.Adam(task.parameters(), lr=learning_rate)
    losses: np.ndarray = np.empty(epochs, dtype=float)
    task.train()
    for epoch in range(epochs):
        total_loss: float = 0.0
        total_values: int = 0
        for batch in loader:
            optimizer.zero_grad()
            output: dict[str, torch.Tensor] = task(batch)
            vm_mask: torch.Tensor = batch.mask_dict["bus"][:, VM_H]
            va_mask: torch.Tensor = batch.mask_dict["bus"][:, VA_H]
            vm_error: torch.Tensor = output["bus"][vm_mask, VM_OUT] - batch.y_dict["bus"][vm_mask, VM_H]
            va_error: torch.Tensor = output["bus"][va_mask, VA_OUT] - batch.y_dict["bus"][va_mask, VA_H]
            count: int = vm_error.numel() + va_error.numel()
            if count == 0:
                raise ValueError("No masked voltage targets in training batch")
            else:
                pass
            loss: torch.Tensor = (vm_error.square().sum() + va_error.square().sum()) / count
            if not torch.isfinite(loss):
                raise ValueError("GridFM training loss is not finite")
            else:
                pass
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach()) * count
            total_values += count
        losses[epoch] = total_loss / total_values
    task.eval()
    return losses


def predict_time_series(
    circuit: gce.MultiCircuit,
    time_indices: np.ndarray,
    task: torch.nn.Module,
    args: NestedNamespace,
    normalizer: HeteroDataMVANormalizer,
    batch_size: int = 16,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Predict independent power-flow snapshots without writing scenario files.

    :param circuit: Grid with time profiles.
    :param time_indices: Profile indices in the desired output order.
    :param task: Loaded PowerFlow task in evaluation mode on the CPU.
    :param args: Configuration matching the task checkpoint.
    :param normalizer: Fitted normalizer matching the checkpoint.
    :param batch_size: Maximum number of snapshots in one model call.
    :return: Complex voltage (p.u.), bus injection, from and to branch powers
        (MVA), each with time along the first axis and circuit order along the second.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    else:
        pass
    if task.training:
        raise ValueError("Set the GridFM task to evaluation mode before inference")
    else:
        pass

    nt: int = len(time_indices)
    voltage: np.ndarray = np.empty((nt, circuit.get_bus_number()), dtype=complex)
    injection: np.ndarray = np.empty_like(voltage)
    sf: np.ndarray = np.empty((nt, circuit.get_branch_number()), dtype=complex)
    st: np.ndarray = np.empty_like(sf)
    transform: PowerFlowTransforms = PowerFlowTransforms(args)

    # Each PyG graph is an independent operating point, even if topology is shared.
    for start in range(0, nt, batch_size):
        circuits: list[NumericalCircuit] = list()
        graphs: list[HeteroData] = list()
        for t in time_indices[start:start + batch_size]:
            nc: NumericalCircuit = gce.compile_numerical_circuit_at(circuit, t_idx=int(t))
            if abs(nc.Sbase - normalizer.baseMVA_orig) > 1e-6:
                raise ValueError("GridFM checkpoint and circuit must use the same base MVA")
            else:
                pass
            graph: HeteroData = build_graphkit_graph(nc)
            normalizer.transform(graph)
            graphs.append(transform(graph))
            circuits.append(nc)

        batch: Batch = Batch.from_data_list(graphs)
        with torch.inference_mode():
            output: dict[str, torch.Tensor] = task(batch)
            normalizer.inverse_output(output, batch)
            vm: torch.Tensor = torch.where(batch.mask_dict["bus"][:, VM_H],
                                           output["bus"][:, VM_OUT], batch.y_dict["bus"][:, VM_H])
            va: torch.Tensor = torch.where(batch.mask_dict["bus"][:, VA_H],
                                           output["bus"][:, VA_OUT], batch.y_dict["bus"][:, VA_H])
            values: np.ndarray = (vm * torch.exp(1j * va)).cpu().numpy()

        # Recover electrical quantities using the actual network at each time step.
        offsets: np.ndarray = batch["bus"].ptr.cpu().numpy()
        for index, nc in enumerate(circuits):
            v: np.ndarray = values[offsets[index]:offsets[index + 1]]
            admittance = nc.get_admittance_matrices()
            voltage[start + index, :] = v
            injection[start + index, :] = v * np.conj(admittance.Ybus @ v) * nc.Sbase
            sf[start + index, :] = v[nc.passive_branch_data.F] * np.conj(admittance.Yf @ v) * nc.Sbase
            st[start + index, :] = v[nc.passive_branch_data.T] * np.conj(admittance.Yt @ v) * nc.Sbase
    return voltage, injection, sf, st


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
        parser.error("Provide --config, --checkpoint, and --normalizer-stats together.")
    elif not args.config.is_file() or not args.checkpoint.is_file() or not args.normalizer_stats.is_file():
        parser.error("The selected GraphKit config, checkpoint, and normalizer statistics must exist.")
    else:
        # Normalization and task masking are required before checkpoint inference.
        parser.error("Checkpoint loading is not wired to this CLI. Use predict_time_series() "
                     "with an already loaded PowerFlow task, configuration, and normalizer.")


if __name__ == "__main__":
    main()
