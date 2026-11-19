"""Check device-level reactive balance for fixed, droop and voltage-control shunts."""

from pathlib import Path
import sys

# Run against the engine in this checkout without changing environment variables.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Injections.controllable_shunt import ControllableShunt
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.enumerations import ShuntControlMode, SolverType


def check_shunt(control_mode: ShuntControlMode) -> bool:
    """Compare a shunt's reported Q with the Q required by its terminal balance.

    :param control_mode: Native shunt control law to exercise.
    :return: Whether PF converges and the reported device powers balance.
    """
    grid: MultiCircuit = MultiCircuit(name=f"Shunt Q reporting {control_mode}", Sbase=100.0)
    slack: Bus = grid.add_bus(Bus(name="Reference", Vnom=110.0, is_slack=True))
    target: Bus = grid.add_bus(Bus(name="Shunt and load", Vnom=110.0))
    grid.add_generator(slack, Generator(name="Reference", vset=1.0))
    grid.add_load(target, Load(name="Load", P=40.0, Q=30.0))
    grid.add_line(Line(bus_from=slack, bus_to=target, r=0.01, x=0.1))
    shunt: ControllableShunt = ControllableShunt(
        name="Controlled shunt", B=20.0, Bmin=-20.0, Bmax=20.0,
        vset=1.1, qdroop=400.0, control_mode=control_mode)
    grid.add_controllable_shunt(target, shunt)
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, control_q=False, retry_with_other_methods=False,
        tolerance=1e-9, max_iter=50)
    driver: PowerFlowDriver = PowerFlowDriver(grid=grid, options=options)
    driver.run()
    results: PowerFlowResults = driver.results
    # Shunt result Q is consumption-positive, unlike bus and branch injections.
    reported_injection: float = -float(results.shunt_q[0])
    required_injection: float = float(results.St[0].imag) + grid.loads[0].Q
    mismatch: float = required_injection - reported_injection
    balanced: bool = abs(mismatch) < 1e-5
    print(f"\nMode: {control_mode}; converged: {bool(results.converged)}; control_q=False")
    print(f"Voltage: {abs(results.voltage[1]):.9f} pu")
    print(f"Reported shunt Q consumption: {results.shunt_q[0]:.9f} MVAr")
    print(f"Reported shunt Q injection:   {reported_injection:.9f} MVAr")
    print(f"Required shunt Q injection:   {required_injection:.9f} MVAr")
    print(f"Unreported injection:         {mismatch:.9f} MVAr; balanced: {balanced}")
    if control_mode == ShuntControlMode.Continuous:
        # Preserve the failing voltage-controller example for GUI inspection.
        output: Path = Path(__file__).with_name("continuous_shunt_q_reporting.veragrid")
        log: Logger = FileSave(circuit=grid, file_name=str(output)).save()
        print(log)
        print(f"Saved GUI grid: {output}")
    else:
        pass
    return bool(results.converged) and balanced


def main() -> None:
    """Exercise all three shunt laws without modifying the PF implementation.

    :return: None.
    """
    mode: ShuntControlMode
    for mode in (ShuntControlMode.Locked, ShuntControlMode.QVDroop, ShuntControlMode.Continuous):
        check_shunt(control_mode=mode)


if __name__ == "__main__":
    main()
else:
    pass
