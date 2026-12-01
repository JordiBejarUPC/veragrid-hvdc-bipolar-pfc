"""Convert a compiled VeraGrid AC circuit into an EnerGNN graph.

The graph is a model input, not a trained power-flow model. Its feature names
and units define a VeraGrid-specific schema that a model must be trained on.
"""

import numpy as np
import jax
import jax.numpy as jnp
import optax
import VeraGridEngine.api as gce
from flax import nnx
from energnn.graph import Graph, HyperEdgeSet, GraphStructure, HyperEdgeSetStructure, JaxBackend
from energnn.model.ready_to_use import TinyRecurrentEquivariantGNN

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.power_flow_ts_driver import PowerFlowTimeSeriesDriver


def numerical_circuit_to_energnn(nc: NumericalCircuit) -> Graph:
    """Build a NumPy-backed H2MG with buses and active AC branches.

    Bus addresses and rows follow numerical-circuit bus order; branch rows
    follow active numerical-circuit branch order. Powers and admittances are
    per unit, angles are radians, and nominal voltages are kV.

    :param nc: Compiled single-phase numerical circuit.
    :return: EnerGNN context graph for a model trained on this schema.
    :raises ValueError: If the network contains unsupported DC devices.
    """
    # A single AC admittance graph cannot represent DC converter physics.
    if nc.nhvdc or nc.nconv or np.any(nc.bus_data.is_dc) or np.any(nc.passive_branch_data.dc[nc.passive_branch_data.active]):
        raise ValueError("EnerGNN bridge supports AC circuits without HVDC or VSC devices")
    else:
        pass

    # Injections include active loads, generators, and batteries on the system base.
    bus = nc.bus_data
    branch = nc.passive_branch_data
    injection: np.ndarray = nc.get_power_injections_pu()
    admittance = nc.get_admittance_matrices()
    indices: np.ndarray = np.flatnonzero(branch.active)
    buses: HyperEdgeSet = HyperEdgeSet.from_dict(
        port_dict=dict(id=np.arange(nc.nbus, dtype=np.int32)),
        feature_dict=dict(p=injection.real, q=injection.imag,
                          voltage_magnitude=np.abs(bus.Vbus), voltage_angle=np.angle(bus.Vbus),
                          bus_type=bus.bus_types, active=bus.active, nominal_kv=bus.Vnom,
                          shunt_g=admittance.Yshunt_bus.real, shunt_b=admittance.Yshunt_bus.imag))

    # The four complex terminal admittances retain transformer taps and phase shifts.
    branches: HyperEdgeSet = HyperEdgeSet.from_dict(
        port_dict=dict(from_bus=branch.F[indices], to_bus=branch.T[indices]),
        feature_dict=dict(yff_real=admittance.yff[indices].real, yff_imag=admittance.yff[indices].imag,
                          yft_real=admittance.yft[indices].real, yft_imag=admittance.yft[indices].imag,
                          ytf_real=admittance.ytf[indices].real, ytf_imag=admittance.ytf[indices].imag,
                          ytt_real=admittance.ytt[indices].real, ytt_imag=admittance.ytt[indices].imag,
                          rate_pu=branch.rates[indices] / nc.Sbase,
                          is_transformer=branch.is_transformer[indices]))
    return Graph.from_dict(hyper_edge_set_dict=dict(bus=buses, branch=branches), n_addresses=nc.nbus)


def voltage_loss(model: TinyRecurrentEquivariantGNN, graph: Graph, target: jax.Array) -> jax.Array:
    """Compute mean squared voltage error for an EnerGNN graph.

    :param model: Trainable EnerGNN model.
    :param graph: JAX-backed input graph.
    :param target: Bus voltage magnitude and angle in radians.
    :return: Mean squared error in the two voltage components.
    """
    output, _ = model(graph)
    predicted: jax.Array = output.hyper_edge_sets["bus"].feature_array
    return jnp.mean(jnp.square(predicted - target))


@nnx.jit
def voltage_training_step(model: TinyRecurrentEquivariantGNN, optimizer: nnx.Optimizer,
                          graph: Graph, target: jax.Array) -> jax.Array:
    """Update the model once using a compiled gradient step.

    :param model: Trainable model.
    :param optimizer: Adam optimizer associated with the model.
    :param graph: Training input graph.
    :param target: Solved bus voltages.
    :return: Loss before the update.
    """
    loss, gradients = nnx.value_and_grad(voltage_loss)(model, graph, target)
    optimizer.update(model, gradients)
    return loss


def train_power_flow(circuit: gce.MultiCircuit, time_indices: np.ndarray,
                     epochs: int = 20, learning_rate: float = 0.001) -> tuple[TinyRecurrentEquivariantGNN, np.ndarray]:
    """Train a voltage surrogate from converged VeraGrid time-series solutions.

    :param circuit: Grid with time profiles.
    :param time_indices: Profile indices used for training only.
    :param epochs: Number of training passes.
    :param learning_rate: Adam learning rate.
    :return: Trained model and mean loss per epoch.
    """
    if len(time_indices) == 0 or epochs < 1 or learning_rate <= 0:
        raise ValueError("Training indices, epochs and learning rate must be positive")
    else:
        pass
    # Solve only the training snapshots, so inference can use held-out profiles.
    driver: PowerFlowTimeSeriesDriver = PowerFlowTimeSeriesDriver(grid=circuit, time_indices=time_indices, scn_idx=0)
    driver.run()
    if not np.all(driver.results.converged_values):
        raise ValueError("A training power flow did not converge")
    else:
        pass
    graphs: list[Graph] = list()
    targets: list[jax.Array] = list()
    backend: JaxBackend = JaxBackend()
    for row, t in enumerate(time_indices):
        nc: NumericalCircuit = gce.compile_numerical_circuit_at(circuit, t_idx=int(t))
        graphs.append(numerical_circuit_to_energnn(nc).to_backend(backend))
        voltage: np.ndarray = driver.results.voltage[row]
        targets.append(jnp.asarray(np.column_stack((np.angle(voltage), np.abs(voltage))), dtype=jnp.float32))

    # Derive the input schema directly from the graph and predict two bus features.
    structures: dict[str, HyperEdgeSetStructure] = dict()
    for name, edges in graphs[0].hyper_edge_sets.items():
        structures[name] = HyperEdgeSetStructure.from_list(port_list=list(edges.port_dict),
                                                          feature_list=list(edges.feature_dict))
    input_structure: GraphStructure = GraphStructure.from_dict(hyper_edge_set_structure_dict=structures)
    output_structure: GraphStructure = GraphStructure.from_dict(hyper_edge_set_structure_dict=dict(
        bus=HyperEdgeSetStructure.from_list(port_list=list(), feature_list=["angle", "magnitude"])))
    model: TinyRecurrentEquivariantGNN = TinyRecurrentEquivariantGNN(in_structure=input_structure,
                                                                     out_structure=output_structure)
    optimizer: nnx.Optimizer = nnx.Optimizer(model, optax.adam(learning_rate), wrt=nnx.Param)
    losses: np.ndarray = np.empty(epochs)
    for epoch in range(epochs):
        total: float = 0.0
        for graph, target in zip(graphs, targets):
            loss: jax.Array = voltage_training_step(model, optimizer, graph, target)
            total += float(loss)
        losses[epoch] = total / len(graphs)
        if not np.isfinite(losses[epoch]):
            raise ValueError("EnerGNN training produced a non-finite loss")
        else:
            pass
    # Freeze learned normalization statistics before evaluating held-out data.
    model.eval()
    return model, losses


def predict_power_flow(nc: NumericalCircuit, model: TinyRecurrentEquivariantGNN) -> np.ndarray:
    """Predict complex bus voltages for a compiled snapshot.

    :param nc: Compiled circuit to predict.
    :param model: Model trained with :func:`train_power_flow`.
    :return: Complex per-unit voltage in numerical-circuit bus order.
    """
    graph: Graph = numerical_circuit_to_energnn(nc).to_backend(JaxBackend())
    output, _ = model(graph)
    values: np.ndarray = np.asarray(output.hyper_edge_sets["bus"].feature_array)
    return values[:, 1] * np.exp(1j * values[:, 0])
