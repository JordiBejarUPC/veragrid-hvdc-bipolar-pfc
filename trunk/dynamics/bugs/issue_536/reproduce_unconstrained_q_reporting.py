"""Check issue #536: unconstrained PF and insufficient device Q capability."""

from pathlib import Path
import sys

# Resolve this checkout so the example also runs without an installed engine.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Injections.battery import Battery
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.enumerations import SolverType


def build_grid(qmax_mvar: float) -> MultiCircuit:
    """Build a loaded PV bus sharing its voltage control between two devices.

    :param qmax_mvar: Upper Q capability of each local controller in MVAr.
    :return: Two-bus circuit with a local generator, battery and load.
    """
    grid: MultiCircuit = MultiCircuit(name="Issue 536 unconstrained reactive reporting", Sbase=100.0)
    reference: Bus = grid.add_bus(Bus(name="Reference", Vnom=110.0, is_slack=True))
    target: Bus = grid.add_bus(Bus(name="PV generator and local load", Vnom=110.0))
    # A high PV target requires more Q than the limited devices can supply.
    grid.add_generator(reference, Generator(name="Reference generator", vset=1.0))
    grid.add_generator(target, Generator(
        name="Limited PV generator", P=10.0, vset=1.1, Qmin=-10.0, Qmax=qmax_mvar))
    grid.add_battery(target, Battery(
        name="Limited PV battery", P=0.0, vset=1.1, Qmin=-10.0, Qmax=qmax_mvar))
    grid.add_load(target, Load(name="Local load", P=40.0, Q=30.0))
    grid.add_line(Line(name="Reference to PV bus", bus_from=reference,
                       bus_to=target, r=0.01, x=0.1))
    return grid


def report_balance(grid: MultiCircuit) -> bool:
    """Solve without Q limits and compare allocated Q with line terminal flow.

    :param grid: Two-bus reproduction circuit.
    :return: Whether PF converged and the local reactive balance is satisfied.
    """
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, control_q=False, retry_with_other_methods=False,
        tolerance=1e-9, max_iter=50)
    driver: PowerFlowDriver = PowerFlowDriver(grid=grid, options=options)
    driver.run()
    results: PowerFlowResults = driver.results
    generator_q: float = float(results.gen_q[1])
    battery_q: float = float(results.battery_q[0])
    load_q: float = float(grid.loads[0].Q)
    expected_net_q: float = generator_q + battery_q - load_q
    # St is positive for power leaving the target bus into the line.
    branch_net_q: float = float(results.St[0].imag)
    mismatch: float = branch_net_q - expected_net_q
    balanced: bool = abs(mismatch) < 1e-5
    print(f"\nLocal load Q:                {load_q:12.6f} MVAr")
    print(f"PF converged:               {bool(results.converged)}")
    required_q: float = float(results.Sbus[1].imag) + load_q
    capacity_q: float = float(grid.generators[1].Qmax + grid.batteries[0].Qmax)
    print("Reactive-limit control:     False")
    print(f"Required device Q:          {required_q:12.6f} MVAr")
    print(f"Combined upper Q limit:     {capacity_q:12.6f} MVAr")
    print(f"Reported generator Q:       {generator_q:12.6f} MVAr")
    print(f"Reported battery Q:         {battery_q:12.6f} MVAr")
    print(f"Device net Q = gen+bat-load:{expected_net_q:12.6f} MVAr")
    print(f"Reported bus Q:             {results.Sbus[1].imag:12.6f} MVAr")
    print(f"Line terminal Q leaving bus:{branch_net_q:12.6f} MVAr")
    print(f"Physical Q mismatch:        {mismatch:12.6f} MVAr")
    if balanced:
        print("BALANCED: complete solved Q is allocated to devices.")
        if required_q > capacity_q:
            print("Device Q exceeds capability, as allowed by control_q=False.")
        else:
            print("Device capability is sufficient.")
    else:
        print("ISSUE 536 REPRODUCED: solved bus Q is not fully allocated to devices.")
    return bool(results.converged) and balanced


def main() -> None:
    """Compare sufficient and insufficient Q capability, saving the latter.

    :return: None.
    """
    # First allow enough capability, then keep the same unconstrained network
    # solution while reducing device capability below the required output.
    reference_grid: MultiCircuit = build_grid(qmax_mvar=200.0)
    reference_balanced: bool = report_balance(grid=reference_grid)
    limited_grid: MultiCircuit = build_grid(qmax_mvar=20.0)
    output_path: Path = Path(__file__).with_name("unconstrained_q_reporting.veragrid")
    save_log: Logger = FileSave(circuit=limited_grid, file_name=str(output_path)).save()
    print(save_log)
    limited_balanced: bool = report_balance(grid=limited_grid)
    print(f"\nSaved GUI grid: {output_path}")
    print(f"Sufficient-capacity balance: {reference_balanced}; insufficient-capacity balance: {limited_balanced}")



if __name__ == "__main__":
    main()
else:
    pass
