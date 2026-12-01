"""Numerically screen the real RMS SSA problem for directional Jacobian jumps."""

from enum import Enum
from pathlib import Path
import sys

import numpy as np
from numpy.typing import NDArray

# Match the repository examples' local-source bootstrap; no environment changes.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver, PowerFlowOptions
from VeraGridEngine.Simulations.Rms.initialization_rms import project_initial_algebraic_state
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import (
    SmallSignalStabilityRmsDriver, compute_state_matrix,
)
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Templates.Rms.common.voltage_source_template import build_thevenin_voltage_source
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var, max as symbolic_max
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.enumerations import GeneratorControlMode, VarPowerFlowReferenceType


class OutputKind(Enum):
    """Select hard lower limits or a smooth comparison model."""

    LIMITED = 0
    SMOOTH = 1


def build_controller(factory: VarFactory, kind: OutputKind) -> Block:
    """Build three implicit limiter equations coupled to AC terminal voltage.

    :param factory: Grid-owned symbolic variable factory.
    :param kind: Output behavior for the demonstration or its negative control.
    :return: A two-state RMS controller with network P/Q outputs.
    """
    voltage: Var = factory.add_var("Vm", reference=VarPowerFlowReferenceType.Vm)
    active: Var = factory.add_var("P", reference=VarPowerFlowReferenceType.P)
    reactive: Var = factory.add_var("Q", reference=VarPowerFlowReferenceType.Q)
    first: Var = factory.add_var("controller_x")
    second: Var = factory.add_var("controller_y")
    outputs: list[Var] = [factory.add_var(f"limited_{index}") for index in range(3)]
    equations: list[Expr] = list()
    first_rhs: Expr = -0.4 * first - second
    second_rhs: Expr = first - 0.4 * second
    reactive_rhs: Expr = Const(0.0)
    index: int
    output: Var
    for index, output in enumerate(outputs):
        cosine: float = float(np.cos(index * np.pi / 3.0))
        sine: float = float(np.sin(index * np.pi / 3.0))
        # Both terminal voltage and the unknown limiter output affect its input.
        signal: Expr = cosine * first + sine * second + 0.2 * (voltage - 1.0) - 0.15 * output
        limited: Expr
        if kind == OutputKind.LIMITED:
            limited = symbolic_max(Const(0.0), signal)
        else:
            limited = signal
        equations.append(output - limited)
        first_rhs = first_rhs - 0.04 * cosine * output
        second_rhs = second_rhs - 0.04 * sine * output
        reactive_rhs = reactive_rhs + 0.05 * output
    algebraic_vars: list[Var] = list(outputs)
    algebraic_vars.extend((active, reactive))
    equations.extend((active, reactive - reactive_rhs))
    initial: dict[Var, Expr] = dict()
    variable: Var
    for variable in (first, second, active, reactive):
        initial[variable] = Const(0.0)
    for variable in outputs:
        initial[variable] = Const(0.0)
    return Block(
        name="Implicit limiter controller", state_vars=list((first, second)),
        state_eqs=list((first_rhs, second_rhs)), algebraic_vars=algebraic_vars,
        algebraic_eqs=equations, in_vars=list((voltage,)), out_vars=list((active, reactive)),
        init_eqs=initial,
        external_mapping=dict(((VarPowerFlowReferenceType.Vm, voltage),
                               (VarPowerFlowReferenceType.P, active),
                               (VarPowerFlowReferenceType.Q, reactive))),
    )


def build_driver(kind: OutputKind) -> SmallSignalStabilityRmsDriver:
    """Compile a two-bus AC network through the production SSA driver.

    :param kind: Controller output behavior.
    :return: Initialized SSA driver at an exact zero-controller equilibrium.
    """
    grid: MultiCircuit = MultiCircuit(name="SSA numerical kink probe")
    source_bus: Bus = Bus(name="Source", Vnom=20.0, is_slack=True)
    controller_bus: Bus = Bus(name="Controller", Vnom=20.0)
    bus: Bus
    for bus in (source_bus, controller_bus):
        grid.add_bus(bus)
        initialize_bus_rms(bus, vf=grid.var_factory)
    line: Line = Line(bus_from=source_bus, bus_to=controller_bus, r=0.01, x=0.25)
    grid.add_line(line)
    source: Generator = Generator(name="Thevenin source", vset=1.0, r1=0.01, x1=0.15)
    controller: Generator = Generator(name="Limited controller", P=0.0, Q=0.0,
                                      control_mode=GeneratorControlMode.Q)
    grid.add_generator(source_bus, source)
    grid.add_generator(controller_bus, controller)
    power_flow: PowerFlowDriver = PowerFlowDriver(grid, PowerFlowOptions(tolerance=1e-10))
    power_flow.run()
    assert power_flow.results.converged, "Power flow failed"
    set_rms_model(source, build_thevenin_voltage_source(grid.var_factory, source.R1, source.X1).block,
                  grid.var_factory)
    set_rms_model(line, get_line_rms_template(grid.var_factory).block, grid.var_factory)
    set_rms_model(controller, build_controller(grid.var_factory, kind), grid.var_factory)
    driver: SmallSignalStabilityRmsDriver = SmallSignalStabilityRmsDriver(
        grid=grid, pf_results=power_flow.results,
        rms_options=RmsOptions(tolerance=1e-10, use_block_string_cache=False),
        sss_options=RmsSmallSignalStabilityOptions(k=0, ss_assessment_time=0.0),
    )
    driver.run()
    return driver


def projected_matrix(driver: SmallSignalStabilityRmsDriver, equilibrium: NDArray[np.float64],
                     direction: NDArray[np.float64], amplitude: float) -> NDArray[np.float64]:
    """Perturb differential states, solve the algebraics, then use SSA reduction.

    :param driver: Production SSA driver owning the compiled nonlinear DAE.
    :param equilibrium: Full assessment vector.
    :param direction: Differential perturbation direction.
    :param amplitude: Signed perturbation magnitude.
    :return: Unbalanced state matrix in physical differential coordinates.
    """
    trial: NDArray[np.float64] = equilibrium.copy()
    trial[:direction.size] += amplitude * direction
    derivatives: NDArray[np.float64] = np.zeros_like(equilibrium)
    projected: NDArray[np.float64]
    converged: bool
    residual: float
    projected, converged, residual = project_initial_algebraic_state(
        driver.problem, trial, derivatives, tolerance=1e-12, max_iter=40
    )
    assert converged, f"Algebraic projection failed: residual={residual:g}"
    balanced: NDArray[np.float64]
    physical: NDArray[np.float64]
    balanced, physical = compute_state_matrix(driver.problem, projected, derivatives)
    return physical


def probe_driver(driver: SmallSignalStabilityRmsDriver, budget: int = 12) -> int:
    """Look for persistent two-sided jumps along a bounded set of directions.

    :param driver: SSA driver whose initialized assessment point is screened.
    :param budget: Maximum number of differential directions to probe.
    :return: Number of directions classified as kink candidates.
    """
    equilibrium: NDArray[np.float64] = driver.problem.get_x0()
    derivatives: NDArray[np.float64] = np.zeros_like(equilibrium)
    assert np.linalg.norm(driver.problem.rhs_state(equilibrium, derivatives), np.inf) < 1e-10
    assert np.linalg.norm(driver.problem.rhs_algebraic(equilibrium, derivatives), np.inf) < 1e-10
    assert driver.problem.get_states_number() == 2, "Demo direction generator requires two states"
    candidates: int = 0
    index: int
    for index in range(budget):
        angle: float = (index + 0.5) * np.pi / budget
        direction: NDArray[np.float64] = np.array((np.cos(angle), np.sin(angle)))
        jumps: NDArray[np.float64] = np.empty(3)
        finest_positive: NDArray[np.float64] = np.empty((2, 2))
        finest_negative: NDArray[np.float64] = np.empty((2, 2))
        scale_index: int
        amplitude: float
        for scale_index, amplitude in enumerate((1e-3, 1e-4, 1e-5)):
            finest_positive = projected_matrix(driver, equilibrium, direction, amplitude)
            finest_negative = projected_matrix(driver, equilibrium, direction, -amplitude)
            jumps[scale_index] = float(np.linalg.norm(finest_positive - finest_negative, ord="fro"))
        # Smooth Jacobian differences shrink with epsilon; a branch jump plateaus.
        threshold: float = 1e-6 * max(1.0, float(np.linalg.norm(finest_positive, ord="fro")))
        detected: bool = bool(jumps[-1] > threshold and jumps[-1] > 0.5 * jumps[-2])
        if detected:
            candidates += 1
            print(f"direction {index}: kink candidate; jumps={jumps}; "
                  f"positive spectrum={np.linalg.eigvals(finest_positive)}; "
                  f"negative spectrum={np.linalg.eigvals(finest_negative)}")
        else:
            print(f"direction {index}: no persistent jump; jumps={jumps}")
    print(f"{candidates}/{budget} directions show persistent jumps; sampled coverage only.")
    return candidates


def run_example() -> None:
    """Validate numerical kink screening against hard-limited and smooth DAEs.

    :return: None.
    """
    print("Hard-limited model: production SSA driver plus consistent DAE probes")
    limited: SmallSignalStabilityRmsDriver = build_driver(OutputKind.LIMITED)
    assert probe_driver(limited) > 0, "Hard limiter kinks were missed"
    print("Smooth negative control: same network, limiters replaced by their inputs")
    smooth: SmallSignalStabilityRmsDriver = build_driver(OutputKind.SMOOTH)
    assert probe_driver(smooth) == 0, "Smooth nonlinearity was mistaken for a kink"
    print("Passed hard-limiter detection and smooth negative-control checks.")


if __name__ == "__main__":
    run_example()
else:
    pass
