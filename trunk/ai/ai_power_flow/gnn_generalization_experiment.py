"""Test VeraGrid's power-flow GNN on unseen operating points and grids.

Compare the same Tania-inspired GNN trained from a flat start or from an
interpretable linear-plus-reactive starting guess. No held-out solution is
used as an input or for model selection.
"""

from copy import deepcopy
from enum import Enum
from pathlib import Path

import numpy as np
import torch
from torch import nn

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Topology.simulation_indices import SimulationIndices
from trunk.ai.ai_power_flow.general_purpose_power_flow_gnn import (
    GeneralPurposeTypedGNNSolver, MultiGridDataset, PhysicsEvaluation, StatelessAcPowerFlowPhysics,
)
from trunk.ai.ai_power_flow.interpretable_initializer_experiment import (
    ac_mismatch, candidate_voltage, make_gnn_dataset, make_scenario, measure,
)


class Initializer(Enum):
    """Available starting points for the two otherwise identical models."""

    FLAT = 0
    PHYSICS = 1


class Scenario:
    """One solved snapshot with input tensors for both starting strategies."""

    __slots__ = ("name", "nc", "flat", "physics", "target_sf", "target_st")

    def __init__(self, name: str, nc: NumericalCircuit, flat: MultiGridDataset, physics: MultiGridDataset,
                 target_sf: np.ndarray, target_st: np.ndarray) -> None:
        """Store the labeled scenario without embedding targets in model inputs.

        :param name: Grid and scenario identifier.
        :param nc: Compiled active island.
        :param flat: Dataset with a flat initial voltage.
        :param physics: Dataset with the interpretable initial voltage.
        :param target_sf: Reference from-end branch powers in per unit.
        :param target_st: Reference to-end branch powers in per unit.
        """
        self.name: str = name
        self.nc: NumericalCircuit = nc
        self.flat: MultiGridDataset = flat
        self.physics: MultiGridDataset = physics
        self.target_sf: torch.Tensor = torch.tensor(target_sf[None, :], dtype=torch.complex64)
        self.target_st: torch.Tensor = torch.tensor(target_st[None, :], dtype=torch.complex64)


def dataset_with_guess(nc: NumericalCircuit, target: np.ndarray, guess: np.ndarray, name: str) -> MultiGridDataset:
    """Build GNN inputs using specified injections and an explicit voltage guess.

    :param nc: Compiled active circuit.
    :param target: Solved voltage used only as a training or evaluation label.
    :param guess: Initial voltage built without the solved voltage.
    :param name: Scenario identifier.
    :return: Single-snapshot dataset.
    """
    original: MultiGridDataset = make_gnn_dataset(nc, target, name)
    dataset: MultiGridDataset = MultiGridDataset(
        name=original.name, graph=original.graph, vr_true=original.vr_true, vi_true=original.vi_true,
        vref=original.vref, vr_init=torch.tensor(guess.real[None, :], dtype=torch.float32),
        vi_init=torch.tensor(guess.imag[None, :], dtype=torch.float32),
        pinj=original.pinj, qinj=original.qinj, branch_active=original.branch_active,
        time_array=original.time_array, unix_time=original.unix_time,
        time_features=original.time_features, n_time=original.n_time)
    return dataset


def branch_power(nc: NumericalCircuit, voltage: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Calculate terminal branch powers from a complex bus-voltage vector.

    :param nc: Compiled active island.
    :param voltage: Complex per-unit bus voltage.
    :return: From- and to-end complex branch powers in per unit.
    """
    admittance = nc.get_admittance_matrices()
    branch = nc.passive_branch_data
    sf: np.ndarray = voltage[branch.F] * np.conj(admittance.Yf @ voltage)
    st: np.ndarray = voltage[branch.T] * np.conj(admittance.Yt @ voltage)
    return sf, st


def create_scenario(path: Path, scale: float, outage: int) -> Scenario:
    """Solve a snapshot once and construct two input-only initializations.

    :param path: Grid file.
    :param scale: Load multiplier.
    :param outage: Index of the outaged line, or -1 for intact.
    :return: Scenario with reference labels and two independent input sets.
    """
    nc: NumericalCircuit = make_scenario(path, scale, outage)
    if np.any(np.abs(nc.get_current_injections_pu()) > 1e-12) or np.any(np.abs(nc.get_admittance_injections_pu()) > 1e-12):
        raise ValueError(f"ZIP current/admittance injections are not supported in this comparison: {path.name}")
    else:
        pass
    indices: SimulationIndices = nc.get_simulation_indices()
    # Remove stored angles and PQ magnitudes, which may contain a solved case state.
    slack: complex = complex(nc.bus_data.Vbus[indices.vd[0]])
    flat: np.ndarray = np.ones(nc.nbus, dtype=complex) * np.exp(1j * np.angle(slack))
    flat[indices.pv] = np.abs(nc.bus_data.Vbus[indices.pv]) * np.exp(1j * np.angle(slack))
    flat[indices.vd] = nc.bus_data.Vbus[indices.vd]
    physics_guess: np.ndarray = candidate_voltage(nc, 1.0, initial_voltage=flat)
    result = measure(nc, None)
    if not result.converged or ac_mismatch(nc, result.voltage) > 1e-5:
        raise ValueError(f"Reference power flow failed: {path.name}, load={scale}, outage={outage}")
    else:
        pass
    name: str = f"{path.name} load={scale:.2f} outage={outage}"
    target_sf: np.ndarray
    target_st: np.ndarray
    target_sf, target_st = branch_power(nc, result.voltage)
    scenario: Scenario = Scenario(name=name, nc=nc,
                                  flat=dataset_with_guess(nc, result.voltage, flat, name),
                                  physics=dataset_with_guess(nc, result.voltage, physics_guess, name),
                                  target_sf=target_sf, target_st=target_st)
    return scenario


def predict(model: GeneralPurposeTypedGNNSolver, dataset: MultiGridDataset) -> tuple[torch.Tensor, torch.Tensor]:
    """Run the GNN and impose the supplied slack and PV voltage setpoints.

    :param model: Trainable VeraGrid GNN.
    :param dataset: Snapshot input and graph.
    :return: Real and imaginary predicted per-unit voltage tensors.
    """
    vr: torch.Tensor
    vi: torch.Tensor
    vr, vi = model(graph=dataset.graph, pinj_tn=dataset.pinj, qinj_tn=dataset.qinj,
                   branch_active_tm=dataset.branch_active, vref_tn=dataset.vref,
                   vr_init_tn=dataset.vr_init, vi_init_tn=dataset.vi_init,
                   time_features_tk=dataset.time_features)
    pv: torch.Tensor = dataset.graph.bus_type[None, :] == 1
    magnitude: torch.Tensor = torch.sqrt(vr.square() + vi.square()).clamp_min(1e-8)
    setpoint: torch.Tensor = torch.sqrt(dataset.vr_init.square() + dataset.vi_init.square())
    vr = torch.where(pv, vr * setpoint / magnitude, vr)
    vi = torch.where(pv, vi * setpoint / magnitude, vi)
    return vr, vi


def scenario_loss(model: GeneralPurposeTypedGNNSolver, physics: StatelessAcPowerFlowPhysics,
                  scenario: Scenario, initializer: Initializer) -> torch.Tensor:
    """Score voltage, terminal flow and physically specified bus equations.

    :param model: Trainable GNN.
    :param physics: Existing GNN AC evaluator.
    :param scenario: Solved development scenario.
    :param initializer: Starting point assigned to this model.
    :return: Dimensionless weighted training or validation loss.
    """
    if initializer == Initializer.FLAT:
        dataset: MultiGridDataset = scenario.flat
    else:
        dataset = scenario.physics
    vr: torch.Tensor
    vi: torch.Tensor
    vr, vi = predict(model, dataset)
    evaluation: PhysicsEvaluation = physics(graph=dataset.graph, vr=vr, vi=vi,
                                            branch_active=dataset.branch_active)
    # Only P on non-slack and Q on PQ buses are specified in an AC power flow.
    non_slack: torch.Tensor = dataset.graph.bus_type != 0
    pq: torch.Tensor = dataset.graph.bus_type == 2
    mismatch_p: torch.Tensor = evaluation.p_bus[:, non_slack] - dataset.pinj[:, non_slack]
    mismatch_q: torch.Tensor = evaluation.q_bus[:, pq] - dataset.qinj[:, pq]
    voltage_loss: torch.Tensor = (vr - dataset.vr_true).square().mean() + (vi - dataset.vi_true).square().mean()
    flow_loss: torch.Tensor = ((evaluation.pf - scenario.target_sf.real).square().mean()
                               + (evaluation.qf - scenario.target_sf.imag).square().mean()
                               + (evaluation.pt - scenario.target_st.real).square().mean()
                               + (evaluation.qt - scenario.target_st.imag).square().mean())
    mismatch_loss: torch.Tensor = mismatch_p.square().mean() + mismatch_q.square().mean()
    return voltage_loss + 0.1 * flow_loss + 0.01 * mismatch_loss


def train_model(train: list[Scenario], validation: list[Scenario], initializer: Initializer,
                steps: int = 600, seed: int = 0) -> GeneralPurposeTypedGNNSolver:
    """Fit a GNN and select its checkpoint using only validation scenarios.

    :param train: Training scenarios on development grids.
    :param validation: Disjoint load levels on development grids.
    :param initializer: Model's starting-voltage strategy.
    :param steps: Number of optimizer steps.
    :param seed: Seed for model initialization and scenario sampling.
    :return: Best validation checkpoint, in evaluation mode.
    """
    if not train or not validation or steps < 50:
        raise ValueError("Training and validation scenarios and at least 50 steps are required")
    else:
        pass
    torch.manual_seed(seed)
    rng: np.random.Generator = np.random.default_rng(seed)
    model: GeneralPurposeTypedGNNSolver = GeneralPurposeTypedGNNSolver(embed_dim=32, msg_hidden=64,
                                                                       tgn_layers=4, msg_steps=2)
    physics: StatelessAcPowerFlowPhysics = StatelessAcPowerFlowPhysics()
    optimizer: torch.optim.AdamW = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=1e-6)
    best_loss: float = float("inf")
    best_state = deepcopy(model.state_dict())
    best_step: int = 0
    for step in range(1, steps + 1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        loss: torch.Tensor = torch.zeros(())
        choices: np.ndarray = rng.integers(0, len(train), size=2)
        for index in choices:
            loss = loss + scenario_loss(model, physics, train[int(index)], initializer) / len(choices)
        if not torch.isfinite(loss):
            raise ValueError(f"Non-finite training loss at step {step}")
        else:
            pass
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step % 50 == 0:
            model.eval()
            with torch.no_grad():
                score: float = float(np.mean([float(scenario_loss(model, physics, row, initializer)) for row in validation]))
            if score < best_loss:
                best_loss = score
                best_state = deepcopy(model.state_dict())
                best_step = step
            else:
                pass
            print(f"{initializer.name} step={step} validation_loss={score:.6g}", flush=True)
        else:
            pass
    model.load_state_dict(best_state)
    if best_step == 0:
        raise ValueError("Training did not produce a finite validation score")
    else:
        pass
    model.eval()
    print(f"{initializer.name} selected validation step={best_step}, loss={best_loss:.6g}", flush=True)
    return model


def guarded_voltage(nc: NumericalCircuit, start: np.ndarray, prediction: np.ndarray) -> tuple[np.ndarray, float]:
    """Select a voltage correction by its unsolved AC mismatch.

    :param nc: Compiled AC scenario.
    :param start: Physics-based starting voltage.
    :param prediction: GNN-predicted voltage with prescribed bus values.
    :return: Best candidate voltage and its correction fraction.
    """
    indices: SimulationIndices = nc.get_simulation_indices()
    best_voltage: np.ndarray = start.copy()
    best_mismatch: float = ac_mismatch(nc, best_voltage)
    best_fraction: float = 0.0
    # A bounded line search only uses equations and setpoints available before solving.
    for fraction in (0.25, 0.5, 0.75, 1.0):
        trial: np.ndarray = start + fraction * (prediction - start)
        trial[indices.pv] = np.abs(start[indices.pv]) * np.exp(1j * np.angle(trial[indices.pv]))
        trial[indices.vd] = start[indices.vd]
        mismatch: float = ac_mismatch(nc, trial)
        if np.isfinite(mismatch) and mismatch < best_mismatch:
            best_voltage = trial
            best_mismatch = mismatch
            best_fraction = fraction
        else:
            pass
    return best_voltage, best_fraction


def report(model: GeneralPurposeTypedGNNSolver | None, scenarios: list[Scenario], initializer: Initializer,
           split: str, guarded: bool = False) -> None:
    """Report raw GNN errors without Newton refinement.

    :param model: Trained model, or None to measure the starting voltage alone.
    :param scenarios: Held-out scenarios.
    :param initializer: Model's starting-voltage strategy.
    :param split: Human-readable split name.
    :param guarded: Select an AC-mismatch-reducing fraction of the GNN correction.
    :return: None.
    """
    vm_errors: list[np.ndarray] = list()
    angle_errors: list[np.ndarray] = list()
    p_errors: list[np.ndarray] = list()
    q_errors: list[np.ndarray] = list()
    residuals: list[float] = list()
    fractions: list[float] = list()
    with torch.no_grad():
        for scenario in scenarios:
            if initializer == Initializer.FLAT:
                dataset: MultiGridDataset = scenario.flat
            else:
                dataset = scenario.physics
            vr: torch.Tensor
            vi: torch.Tensor
            if model is None:
                vr, vi = dataset.vr_init, dataset.vi_init
            else:
                vr, vi = predict(model, dataset)
            voltage: np.ndarray = vr[0].numpy() + 1j * vi[0].numpy()
            if guarded:
                start: np.ndarray = dataset.vr_init[0].numpy() + 1j * dataset.vi_init[0].numpy()
                voltage, fraction = guarded_voltage(scenario.nc, start, voltage)
                fractions.append(fraction)
                if ac_mismatch(scenario.nc, voltage) > ac_mismatch(scenario.nc, start) + 1e-9:
                    raise AssertionError("Guard increased the initial AC mismatch")
                else:
                    pass
            else:
                pass
            truth: np.ndarray = dataset.vr_true[0].numpy() + 1j * dataset.vi_true[0].numpy()
            sf: np.ndarray
            st: np.ndarray
            sf, st = branch_power(scenario.nc, voltage)
            target_sf: np.ndarray = scenario.target_sf[0].numpy()
            target_st: np.ndarray = scenario.target_st[0].numpy()
            vm_errors.append(np.abs(np.abs(voltage) - np.abs(truth)))
            angle_errors.append(np.abs(np.angle(voltage / truth)))
            p_errors.append(np.abs(np.concatenate((sf.real - target_sf.real, st.real - target_st.real))) * scenario.nc.Sbase)
            q_errors.append(np.abs(np.concatenate((sf.imag - target_sf.imag, st.imag - target_st.imag))) * scenario.nc.Sbase)
            residuals.append(ac_mismatch(scenario.nc, voltage))
    label: str = initializer.name + ("_START" if model is None else "_GNN")
    if guarded:
        label += "_GUARDED"
    else:
        pass
    print(f"{split} {label} scenarios={len(scenarios)} "
          f"Vm_mae={np.mean(np.concatenate(vm_errors)):.6g}pu "
          f"angle_mae={np.mean(np.concatenate(angle_errors)):.6g}rad "
          f"P_flow_mae={np.mean(np.concatenate(p_errors)):.6g}MW "
          f"Q_flow_mae={np.mean(np.concatenate(q_errors)):.6g}Mvar "
          f"median_max_mismatch={np.median(residuals):.6g}pu "
          f"worst_max_mismatch={np.max(residuals):.6g}pu", flush=True)
    if guarded:
        print(f"{split} {label} accepted={np.count_nonzero(fractions)}/{len(fractions)} "
              f"mean_fraction={np.mean(fractions):.3f}", flush=True)
    else:
        pass


def main() -> None:
    """Train on two grids and assess unseen outages and entirely unseen grids."""
    torch.set_num_threads(1)
    folder: Path = Path(__file__).resolve().parent / "files"
    train: list[Scenario] = list()
    validation: list[Scenario] = list()
    seen_outages: list[Scenario] = list()
    unseen_grids: list[Scenario] = list()
    # Keep test outage identities and all test grid identities out of model selection.
    for name in ("case14.matpower", "case_ieee30.matpower"):
        for scale in (0.8, 1.0, 1.2):
            for outage in (-1, 0, 1):
                train.append(create_scenario(folder / name, scale, outage))
        for scale in (0.9, 1.1):
            for outage in (-1, 0, 1):
                validation.append(create_scenario(folder / name, scale, outage))
        for scale in (0.85, 1.15):
            for outage in (2, 3):
                seen_outages.append(create_scenario(folder / name, scale, outage))
    for name in ("IEEE39_1W.gridcal", "case89pegase.matpower"):
        for scale in (0.85, 1.15):
            for outage in (-1, 2, 3):
                unseen_grids.append(create_scenario(folder / name, scale, outage))
    print(f"Training={len(train)}, validation={len(validation)}, unseen outages={len(seen_outages)}, "
          f"unseen grids={len(unseen_grids)}", flush=True)
    # Check the GNN's training physics against VeraGrid's branch admittances.
    physics: StatelessAcPowerFlowPhysics = StatelessAcPowerFlowPhysics()
    for scenario in (train[0], unseen_grids[-1]):
        dataset: MultiGridDataset = scenario.flat
        evaluation: PhysicsEvaluation = physics(graph=dataset.graph, vr=dataset.vr_true, vi=dataset.vi_true,
                                                branch_active=dataset.branch_active)
        np.testing.assert_allclose((evaluation.pf + 1j * evaluation.qf).numpy(), scenario.target_sf.numpy(),
                                   atol=0.002, rtol=1e-4)
        np.testing.assert_allclose((evaluation.pt + 1j * evaluation.qt).numpy(), scenario.target_st.numpy(),
                                   atol=0.002, rtol=1e-4)
    for initializer in (Initializer.FLAT, Initializer.PHYSICS):
        report(None, seen_outages, initializer, "unseen_outages")
        for name in ("IEEE39_1W.gridcal", "case89pegase.matpower"):
            selected_scenarios: list[Scenario] = [row for row in unseen_grids if row.name.startswith(name)]
            report(None, selected_scenarios, initializer, name)
    for initializer in (Initializer.FLAT, Initializer.PHYSICS):
        model: GeneralPurposeTypedGNNSolver = train_model(train, validation, initializer)
        report(model, seen_outages, initializer, "unseen_outages")
        for name in ("IEEE39_1W.gridcal", "case89pegase.matpower"):
            selected_scenarios = [row for row in unseen_grids if row.name.startswith(name)]
            report(model, selected_scenarios, initializer, name)


if __name__ == "__main__":
    main()
