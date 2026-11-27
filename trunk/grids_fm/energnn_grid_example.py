"""Check the VeraGrid-to-EnerGNN graph on a real compiled network."""

from pathlib import Path

import numpy as np
import pytest
import VeraGridEngine.api as gce

from energnn_grid import numerical_circuit_to_energnn, train_power_flow, predict_power_flow
from VeraGridEngine.Simulations.PowerFlow.power_flow_ts_driver import PowerFlowTimeSeriesDriver


# def test_case14_graph() -> None:
"""Preserve bus injections, branch topology, and electrical parameters."""
path: Path = Path(__file__).resolve().parents[2] / "src/tests/data/grids/case14.gridcal"
circuit: gce.MultiCircuit = gce.open_file(str(path))
nc = gce.compile_numerical_circuit_at(circuit)
nc.passive_branch_data.active[0] = 0
graph = numerical_circuit_to_energnn(nc)
buses = graph.hyper_edge_sets["bus"]
branches = graph.hyper_edge_sets["branch"]
indices: np.ndarray = np.flatnonzero(nc.passive_branch_data.active)
admittance = nc.get_admittance_matrices()

np.testing.assert_array_equal(buses.port_dict["id"], np.arange(nc.nbus))
np.testing.assert_allclose(buses.feature_dict["p"], nc.get_power_injections_pu().real, atol=1e-6)
np.testing.assert_array_equal(branches.port_dict["from_bus"], nc.passive_branch_data.F[indices])
np.testing.assert_array_equal(branches.port_dict["to_bus"], nc.passive_branch_data.T[indices])
np.testing.assert_allclose(branches.feature_dict["yft_imag"], admittance.yft[indices].imag, atol=1e-5)
nc.bus_data.is_dc[0] = True

with pytest.raises(ValueError, match="supports AC"):
    numerical_circuit_to_energnn(nc)

# Train on the intact network and two individual line outages; reserve a
# different line outage and load level for the held-out comparison.
circuit.create_profiles(steps=7, step_length=1, step_unit="h")
for load in circuit.get_loads():
    for index, factor in enumerate((0.8, 1.0, 0.8, 1.0, 0.8, 1.0, 0.9)):
        load.P_prof.set_at(time_index=index, scn_idx=0, value=load.P * factor)
        load.Q_prof.set_at(time_index=index, scn_idx=0, value=load.Q * factor)
lines = circuit.get_lines()
for index in (2, 3):
    lines[0].active_prof.set_at(time_index=index, scn_idx=0, value=False)
for index in (4, 5):
    lines[1].active_prof.set_at(time_index=index, scn_idx=0, value=False)
lines[2].active_prof.set_at(time_index=6, scn_idx=0, value=False)

# Ensure topology changes reach the compiled circuit and EnerGNN graph.
intact = gce.compile_numerical_circuit_at(circuit, t_idx=0)
held_out = gce.compile_numerical_circuit_at(circuit, t_idx=6)
assert np.count_nonzero(held_out.passive_branch_data.active) == np.count_nonzero(intact.passive_branch_data.active) - 1
assert numerical_circuit_to_energnn(held_out).hyper_edge_sets["branch"].n_obj == np.count_nonzero(held_out.passive_branch_data.active)
model, loss = train_power_flow(circuit, np.arange(6), epochs=300)
predicted = predict_power_flow(held_out, model)
reference_driver = PowerFlowTimeSeriesDriver(grid=circuit, time_indices=np.array([6]), scn_idx=0)
reference_driver.run()
if not np.all(reference_driver.results.converged_values):
    raise ValueError("Held-out reference power flow did not converge")
else:
    pass
reference = reference_driver.results.voltage[0]
print(f"Training loss: {loss[0]:.6f} -> {loss[-1]:.6f}")
print(f"Held-out outage: {lines[2].name}")
print(f"Held-out mean voltage magnitude error: {np.mean(np.abs(np.abs(predicted) - np.abs(reference))):.6f} p.u.")
print(f"Held-out mean voltage angle error: {np.mean(np.abs(np.angle(predicted / reference))):.6f} rad")
