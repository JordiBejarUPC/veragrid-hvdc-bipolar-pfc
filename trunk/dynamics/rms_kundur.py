

from __future__ import annotations

import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.enumerations import DynamicIntegrationMethod, RmsInitializationMethod
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Branches.transformer import Transformer2W

from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Simulations.Rms.rms_results import RmsResults
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae

from VeraGridEngine.Templates.Rms.synchronous_machines.genqec_exc_gov_sat_template import get_complete_generator_template_rms

from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template

from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_load_rms_template
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model

from VeraGridEngine.Utils.Symbolic import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
import VeraGridEngine.api as gce


# pr = profile.Profile()
# pr.disable()

def find_name_in_block(name: str, block: Block) -> Var | None:
    """
    Search one symbolic block hierarchy for a variable by name.

    :param name: Symbolic variable name to locate.
    :type name: str
    :param block: Root block to inspect.
    :type block: Block
    :return: Matching symbolic object when found, otherwise ``None``.
    :rtype: Var | None
    """
    var: Var
    for var in block.algebraic_vars + block.state_vars + list(block.event_dict.keys()):
        if name == var.name:
            return var
        else:
            pass

    mdl: Block
    for mdl in block.children:
        res: Var | None = find_name_in_block(name, mdl)
        if res is not None:
            return res
        else:
            pass

    return None


def get_result_series(results: RmsResults, variable: Var, group_index: int) -> np.ndarray | None:
    """Return one RMS variable time series when it is present in the selected result group.

    :param results: Completed RMS simulation results.
    :param variable: Symbolic variable whose samples are requested.
    :param group_index: Event-group position in the third results dimension.
    :return: One-dimensional view of the stored samples, or ``None`` when unavailable.
    """
    variable_index: int | None = results.uid2idx.get(variable.uid, None)
    group_is_valid: bool = group_index >= 0 and group_index < results.ng
    if variable_index is not None and group_is_valid:
        series: np.ndarray | None = results.values[:, variable_index, group_index]
    else:
        series = None
    return series


def get_time_seconds(results: RmsResults) -> np.ndarray:
    """Convert the RMS datetime-like time axis to elapsed seconds.

    :param results: Completed RMS simulation results.
    :return: Elapsed simulation time in seconds, starting at zero.
    """
    sample_count: int = len(results.time_array)
    if sample_count > 0:
        time_nanoseconds: np.ndarray = np.asarray(results.time_array.asi8, dtype=np.int64)
        time_seconds: np.ndarray = (time_nanoseconds - time_nanoseconds[0]).astype(float) * 1.0e-9
    else:
        time_seconds = np.empty(0, dtype=float)
    return time_seconds


def configure_plot_axis(axis: Axes, ylabel: str) -> None:
    """Apply the common Kundur time-series presentation to one axis.

    :param axis: Matplotlib axis to configure.
    :param ylabel: Physical quantity and unit displayed on the vertical axis.
    :return: None.
    """
    # A light grid makes oscillation damping and extrema easier to compare
    # without obscuring the individual machine or bus trajectories.
    axis.set_ylabel(ylabel)
    axis.grid(visible=True, alpha=0.3)


def save_generator_rotor_plot(results: RmsResults,
                              generators: list[Generator],
                              output_directory: Path,
                              group_index: int) -> Path:
    """Save generator frequency deviation and relative rotor-angle trajectories.

    The first generator is the angular reference so the lower panel directly
    exposes the inter-area mode that characterizes the Kundur system.

    :param results: Completed RMS simulation results.
    :param generators: Ordered synchronous generators included in the benchmark.
    :param output_directory: Existing folder that receives the image.
    :param group_index: Simulated RMS event-group position to plot.
    :return: Path of the saved PNG image.
    """
    time_seconds: np.ndarray = get_time_seconds(results=results)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(2, 1, figsize=(11.0, 7.5), sharex=True)
    frequency_axis: Axes = axes[0]
    angle_axis: Axes = axes[1]

    # The first available rotor angle provides a common reference for all
    # machines, making coherent and inter-area motion immediately visible.
    reference_angle: np.ndarray | None = None
    generator: Generator
    for generator in generators:
        if generator.rms_model is not None:
            delta_variable: Var | None = find_name_in_block(name="delta", block=generator.rms_model)
            if delta_variable is not None:
                reference_angle = get_result_series(
                    results=results,
                    variable=delta_variable,
                    group_index=group_index,
                )
            else:
                pass
        else:
            pass
        if reference_angle is not None:
            break
        else:
            pass

    for generator in generators:
        if generator.rms_model is not None:
            omega_variable: Var | None = find_name_in_block(name="omega", block=generator.rms_model)
            delta_variable = find_name_in_block(name="delta", block=generator.rms_model)
            omega_series: np.ndarray | None = None
            delta_series: np.ndarray | None = None
            if omega_variable is not None:
                omega_series = get_result_series(
                    results=results,
                    variable=omega_variable,
                    group_index=group_index,
                )
            else:
                pass
            if delta_variable is not None:
                delta_series = get_result_series(
                    results=results,
                    variable=delta_variable,
                    group_index=group_index,
                )
            else:
                pass

            # Frequency deviation is more legible than speed in per unit,
            # while relative angle removes the arbitrary network reference.
            if omega_series is not None:
                frequency_deviation_hz: np.ndarray = (omega_series - 1.0) * float(generator.freq)
                frequency_axis.plot(time_seconds, frequency_deviation_hz, label=generator.name, linewidth=1.3)
            else:
                pass
            if delta_series is not None and reference_angle is not None:
                relative_angle_degrees: np.ndarray = np.rad2deg(delta_series - reference_angle)
                angle_axis.plot(time_seconds, relative_angle_degrees, label=generator.name, linewidth=1.3)
            else:
                pass
        else:
            pass

    configure_plot_axis(axis=frequency_axis, ylabel="Frequency deviation [Hz]")
    configure_plot_axis(axis=angle_axis, ylabel="Rotor angle relative to Gen1 [deg]")
    angle_axis.set_xlabel("Time [s]")
    frequency_axis.legend(loc="best", ncol=2)
    angle_axis.legend(loc="best", ncol=2)
    figure.suptitle("Kundur generator rotor dynamics")
    figure.tight_layout()

    output_path: Path = output_directory / "kundur_generator_rotor_dynamics.png"
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)
    return output_path


def save_generator_power_plot(results: RmsResults,
                              generators: list[Generator],
                              output_directory: Path,
                              group_index: int) -> Path:
    """Save active and reactive power trajectories for every generator.

    :param results: Completed RMS simulation results.
    :param generators: Ordered synchronous generators included in the benchmark.
    :param output_directory: Existing folder that receives the image.
    :param group_index: Simulated RMS event-group position to plot.
    :return: Path of the saved PNG image.
    """
    time_seconds: np.ndarray = get_time_seconds(results=results)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(2, 1, figsize=(11.0, 7.5), sharex=True)
    active_power_axis: Axes = axes[0]
    reactive_power_axis: Axes = axes[1]

    # Active power reveals electromechanical exchange, while reactive power
    # shows the voltage-control response of each complete generator model.
    generator: Generator
    for generator in generators:
        if generator.rms_model is not None:
            active_power_variable: Var | None = find_name_in_block(name="Pg", block=generator.rms_model)
            reactive_power_variable: Var | None = find_name_in_block(name="Qg", block=generator.rms_model)
            active_power_series: np.ndarray | None = None
            reactive_power_series: np.ndarray | None = None
            if active_power_variable is not None:
                active_power_series = get_result_series(
                    results=results,
                    variable=active_power_variable,
                    group_index=group_index,
                )
            else:
                pass
            if reactive_power_variable is not None:
                reactive_power_series = get_result_series(
                    results=results,
                    variable=reactive_power_variable,
                    group_index=group_index,
                )
            else:
                pass
            if active_power_series is not None:
                active_power_axis.plot(time_seconds, active_power_series, label=generator.name, linewidth=1.3)
            else:
                pass
            if reactive_power_series is not None:
                reactive_power_axis.plot(time_seconds, reactive_power_series, label=generator.name, linewidth=1.3)
            else:
                pass
        else:
            pass

    configure_plot_axis(axis=active_power_axis, ylabel="Active power [p.u.]")
    configure_plot_axis(axis=reactive_power_axis, ylabel="Reactive power [p.u.]")
    reactive_power_axis.set_xlabel("Time [s]")
    active_power_axis.legend(loc="best", ncol=2)
    reactive_power_axis.legend(loc="best", ncol=2)
    figure.suptitle("Kundur generator power response")
    figure.tight_layout()

    output_path: Path = output_directory / "kundur_generator_power.png"
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)
    return output_path


def save_bus_voltage_plot(results: RmsResults,
                          buses: list[Bus],
                          output_directory: Path,
                          group_index: int) -> Path:
    """Save voltage magnitude and angle trajectories for every Kundur bus.

    :param results: Completed RMS simulation results.
    :param buses: Ordered AC buses included in the benchmark.
    :param output_directory: Existing folder that receives the image.
    :param group_index: Simulated RMS event-group position to plot.
    :return: Path of the saved PNG image.
    """
    time_seconds: np.ndarray = get_time_seconds(results=results)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(2, 1, figsize=(12.0, 8.0), sharex=True)
    magnitude_axis: Axes = axes[0]
    angle_axis: Axes = axes[1]

    # Bus voltage magnitude exposes transient voltage recovery, and the angle
    # panel exposes the network-wide electromechanical power transfer.
    bus: Bus
    for bus in buses:
        if bus.rms_model is not None:
            magnitude_variable: Var | None = bus.rms_model.external_mapping.get(
                VarPowerFlowReferenceType.Vm,
                None,
            )
            angle_variable: Var | None = bus.rms_model.external_mapping.get(
                VarPowerFlowReferenceType.Va,
                None,
            )
            magnitude_series: np.ndarray | None = None
            angle_series: np.ndarray | None = None
            if magnitude_variable is not None:
                magnitude_series = get_result_series(
                    results=results,
                    variable=magnitude_variable,
                    group_index=group_index,
                )
            else:
                pass
            if angle_variable is not None:
                angle_series = get_result_series(
                    results=results,
                    variable=angle_variable,
                    group_index=group_index,
                )
            else:
                pass
            if magnitude_series is not None:
                magnitude_axis.plot(time_seconds, magnitude_series, label=bus.name, linewidth=1.1)
            else:
                pass
            if angle_series is not None:
                angle_axis.plot(time_seconds, np.rad2deg(angle_series), label=bus.name, linewidth=1.1)
            else:
                pass
        else:
            pass

    configure_plot_axis(axis=magnitude_axis, ylabel="Voltage magnitude [p.u.]")
    configure_plot_axis(axis=angle_axis, ylabel="Voltage angle [deg]")
    angle_axis.set_xlabel("Time [s]")
    magnitude_axis.legend(loc="best", fontsize=8, ncol=4)
    angle_axis.legend(loc="best", fontsize=8, ncol=4)
    figure.suptitle("Kundur bus-voltage response")
    figure.tight_layout()

    output_path: Path = output_directory / "kundur_bus_voltages.png"
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)
    return output_path


def save_kundur_plots(results: RmsResults,
                      generators: list[Generator],
                      buses: list[Bus],
                      output_directory: Path) -> list[Path]:
    """Save the principal electromechanical and voltage plots for the Kundur case.

    :param results: Completed RMS simulation results.
    :param generators: Ordered synchronous generators included in the benchmark.
    :param buses: Ordered AC buses included in the benchmark.
    :param output_directory: Folder that receives all generated image files.
    :return: Paths of the three saved PNG images.
    """
    # The script defines one base event group. Keeping the selection explicit
    # makes the plotted scenario agree with the stored third results dimension.
    group_index: int = 0
    has_base_results: bool = (
        results.ng > group_index
        and len(results.has_event_group_results) > group_index
        and bool(results.has_event_group_results[group_index])
        and len(results.well_initialized) > group_index
        and bool(results.well_initialized[group_index])
        and len(results.converged) > group_index
        and bool(results.converged[group_index])
    )
    if has_base_results:
        output_directory.mkdir(parents=True, exist_ok=True)
        output_paths: list[Path] = list()
        output_paths.append(save_generator_rotor_plot(
            results=results,
            generators=generators,
            output_directory=output_directory,
            group_index=group_index,
        ))
        output_paths.append(save_generator_power_plot(
            results=results,
            generators=generators,
            output_directory=output_directory,
            group_index=group_index,
        ))
        output_paths.append(save_bus_voltage_plot(
            results=results,
            buses=buses,
            output_directory=output_directory,
            group_index=group_index,
        ))
    else:
        output_paths = list()
    return output_paths


def print_largest_initial_algebraic_residuals(problem: RmsProblemDae,
                                               results: RmsResults,
                                               maximum_rows: int = 8) -> None:
    """Print the largest RMS algebraic residuals at the initialized operating point.

    This diagnostic is emitted only after a failed run. Pairing each residual
    row with its positional algebraic variable and symbolic equation makes it
    possible to distinguish a network mismatch from a device-local startup
    inconsistency without launching a second simulation.

    :param problem: Compiled RMS problem retained by the failed driver.
    :param results: RMS results containing globally qualified variable labels.
    :param maximum_rows: Maximum number of residual rows to print.
    :return: None.
    """
    initial_values: np.ndarray = np.asarray(problem.get_x0(), dtype=float)
    initial_derivatives: np.ndarray = np.asarray(problem.get_dx0(), dtype=float)
    residuals: np.ndarray = np.asarray(
        problem.rhs_algebraic(initial_values, initial_derivatives),
        dtype=float,
    )
    absolute_residuals: np.ndarray = np.abs(residuals)
    ranked_indices: np.ndarray = np.argsort(absolute_residuals, kind="stable")[::-1]
    row_count: int = min(maximum_rows, len(ranked_indices))

    print("Largest initial RMS algebraic residuals:")
    row_position: int = 0
    while row_position < row_count:
        equation_index: int = int(ranked_indices[row_position])
        residual_value: float = float(residuals[equation_index])
        if equation_index < len(problem.algebraic_vars):
            variable: Var = problem.algebraic_vars[equation_index]
            variable_label: str = results.uid2vars_glob_name.get(variable.uid, variable.name)
        else:
            variable_label = "unmapped algebraic row"
        if equation_index < len(problem.algebraic_eqs):
            equation_text: str = str(problem.algebraic_eqs[equation_index])
        else:
            equation_text = "unavailable"
        print(
            f"  row={equation_index}, variable={variable_label}, "
            f"residual={residual_value:+.12e}, equation={equation_text}"
        )
        row_position += 1


def rms_kundur() -> None:
    """
    Build and run the Kundur RMS benchmark using the standard RMS scripting flow.

    :return: None.
    :rtype: None
    """
    ###########################################################################################################################
    # Build VeraGrid object
    ###########################################################################################################################

    grid = gce.MultiCircuit()  # Buses
    bus1 = Bus(name="Bus1", Vnom=20)
    bus2 = Bus(name="Bus2", Vnom=20)
    bus3 = Bus(name="Bus3", Vnom=20, is_slack=True)
    bus4 = Bus(name="Bus4", Vnom=20)
    bus5 = Bus(name="Bus5", Vnom=230)
    bus6 = Bus(name="Bus6", Vnom=230)
    bus7 = Bus(name="Bus7", Vnom=230)
    bus8 = Bus(name="Bus8", Vnom=230)
    bus9 = Bus(name="Bus9", Vnom=230)
    bus10 = Bus(name="Bus10", Vnom=230)
    bus11 = Bus(name="Bus11", Vnom=230)

    grid.add_bus(bus1)
    grid.add_bus(bus2)
    grid.add_bus(bus3)
    grid.add_bus(bus4)
    grid.add_bus(bus5)
    grid.add_bus(bus6)
    grid.add_bus(bus7)
    grid.add_bus(bus8)
    grid.add_bus(bus9)
    grid.add_bus(bus10)
    grid.add_bus(bus11)

    for bus in grid.buses:
        initialize_bus_rms(bus, vf=grid.var_factory)

    # Line
    line0 = gce.Line(name="line 5-6-1", bus_from=bus5, bus_to=bus6, r=0.00500, x=0.05000, b=0.02187, rate=750.0)
    line1 = gce.Line(name="line 5-6-2", bus_from=bus5, bus_to=bus6, r=0.00500, x=0.05000, b=0.02187, rate=750.0)
    line2 = gce.Line(name="line 6-7-1", bus_from=bus6, bus_to=bus7, r=0.00300, x=0.03000, b=0.00583, rate=700.0)
    line3 = gce.Line(name="line 6-7-2", bus_from=bus6, bus_to=bus7, r=0.00300, x=0.03000, b=0.00583, rate=700.0)
    line4 = gce.Line(name="line 6-7-3", bus_from=bus6, bus_to=bus7, r=0.00300, x=0.03000, b=0.00583, rate=700.0)
    line5 = gce.Line(name="line 7-8-1", bus_from=bus7, bus_to=bus8, r=0.01100, x=0.11000, b=0.19250, rate=400.0)
    line6 = gce.Line(name="line 7-8-2", bus_from=bus7, bus_to=bus8, r=0.01100, x=0.11000, b=0.19250, rate=400.0)
    line7 = gce.Line(name="line 8-9-1", bus_from=bus8, bus_to=bus9, r=0.01100, x=0.11000, b=0.19250, rate=400.0)
    line8 = gce.Line(name="line 8-9-2", bus_from=bus8, bus_to=bus9, r=0.01100, x=0.11000, b=0.19250, rate=400.0)
    line9 = gce.Line(name="line 9-10-1", bus_from=bus9, bus_to=bus10, r=0.00300, x=0.03000, b=0.00583, rate=700.0)
    line10 = gce.Line(name="line 9-10-2", bus_from=bus9, bus_to=bus10, r=0.00300, x=0.03000, b=0.00583, rate=700.0)
    line11 = gce.Line(name="line 9-10-3", bus_from=bus9, bus_to=bus10, r=0.00300, x=0.03000, b=0.00583, rate=700.0)
    line12 = gce.Line(name="line 10-11-1", bus_from=bus10, bus_to=bus11, r=0.00500, x=0.05000, b=0.02187, rate=750.0)
    line13 = gce.Line(name="line 10-11-2", bus_from=bus10, bus_to=bus11, r=0.00500, x=0.05000, b=0.02187, rate=750.0)

    # Transformers
    xt1: float = 0.15 * (100.0 / 900.0)

    # These branches connect different nominal-voltage levels, so the circuit
    # classifies them as transformers. Constructing them with their final type
    # keeps the Python objects below identical to the objects stored by the grid.
    trafo_G1: Transformer2W = Transformer2W(
        name="trafo 5-1", bus_from=bus5, bus_to=bus1, HV=230.0, LV=20.0,
        r=0.0, x=xt1, b=0.0, rate=900.0,
    )
    trafo_G2: Transformer2W = Transformer2W(
        name="trafo 6-2", bus_from=bus6, bus_to=bus2, HV=230.0, LV=20.0,
        r=0.0, x=xt1, b=0.0, rate=900.0,
    )
    trafo_G3: Transformer2W = Transformer2W(
        name="trafo 11-3", bus_from=bus11, bus_to=bus3, HV=230.0, LV=20.0,
        r=0.0, x=xt1, b=0.0, rate=900.0,
    )
    trafo_G4: Transformer2W = Transformer2W(
        name="trafo 10-4", bus_from=bus10, bus_to=bus4, HV=230.0, LV=20.0,
        r=0.0, x=xt1, b=0.0, rate=900.0,
    )

    # load
    load1 = gce.Load(name="load1", P=9.999999, Q=0.999999)
    load2 = gce.Load(name="load2", P=9.999999, Q=0.999999)

    # Generators
    fn_1 = 60.0
    M_1 = 13.0 * 9.0
    D_1 = 10.0 * 9.0
    ra_1 = 0.0
    xd_1 = 0.3 * 100.0 / 900.0
    omega_ref_1 = 1.0
    Kp_1 = 0.0
    Ki_1 = 0.0

    fn_2 = 60.0
    M_2 = 13.0 * 9.0
    D_2 = 10.0 * 9.0
    ra_2 = 0.0
    xd_2 = 0.3 * 100.0 / 900.0
    omega_ref_2 = 1.0
    Kp_2 = 0.0
    Ki_2 = 0.0

    fn_3 = 60.0
    M_3 = 12.35 * 9.0
    D_3 = 10.0 * 9.0
    ra_3 = 0.0
    xd_3 = 0.3 * 100.0 / 900.0
    omega_ref_3 = 1.0
    Kp_3 = 0.0
    Ki_3 = 0.0

    fn_4 = 60.0
    M_4 = 12.35 * 9.0
    D_4 = 10.0 * 9.0
    ra_4 = 0.0
    xd_4 = 0.3 * 100.0 / 900.0
    omega_ref_4 = 1.0
    Kp_4 = 0.0
    Ki_4 = 0.0

    # Generators
    gen1 = Generator(
        name="Gen1", P=10.0, Pmin=-100.0, Pmax=1200.0, vset=1.03, Snom=900.0,
        x1=xd_1, r1=ra_1, freq=fn_1,
           )

    gen2 = Generator(
        name="Gen2", P=10.0, Pmin=-100.0, Pmax=1200.0, vset=1.01, Snom=900.0,
        x1=xd_2, r1=ra_2, freq=fn_2,

    )

    gen3 = Generator(
        name="Gen3", P=10.0, Pmin=-100.0, Pmax=1200.0, vset=1.03, Snom=900.0,
        x1=xd_3, r1=ra_3, freq=fn_3,

    )

    gen4 = Generator(
        name="Gen4", P=10.0, Pmin=-100.0, Pmax=1200.0, vset=1.01, Snom=900.0,
        x1=xd_4, r1=ra_4, freq=fn_4,

    )

    grid.add_load(bus=bus7, api_obj=load1)
    grid.add_load(bus=bus9, api_obj=load2)

    grid.add_generator(bus=bus1, api_obj=gen1)
    grid.add_generator(bus=bus2, api_obj=gen2)
    grid.add_generator(bus=bus3, api_obj=gen3)
    grid.add_generator(bus=bus4, api_obj=gen4)

    grid.add_line(line0)
    grid.add_line(line1)
    grid.add_line(line2)
    grid.add_line(line3)
    grid.add_line(line4)
    grid.add_line(line5)
    grid.add_line(line6)
    grid.add_line(line7)
    grid.add_line(line8)
    grid.add_line(line9)
    grid.add_line(line10)
    grid.add_line(line11)
    grid.add_line(line12)
    grid.add_line(line13)
    grid.add_transformer2w(trafo_G1)
    grid.add_transformer2w(trafo_G2)
    grid.add_transformer2w(trafo_G3)
    grid.add_transformer2w(trafo_G4)

    gce.save_file(grid=grid, filename="../../src/tests/data/dynamic_versions/kundur_static_6_8_1.veragrid")




    ######################################################################################################
    # Build Rms models
    ######################################################################################################


    # Build rms models from template
    # generators
    genqec_mdl1 = get_complete_generator_template_rms(grid.var_factory).block
    genqec_mdl2 = get_complete_generator_template_rms(grid.var_factory).block
    genqec_mdl3 = get_complete_generator_template_rms(grid.var_factory).block
    genqec_mdl4 = get_complete_generator_template_rms(grid.var_factory).block

    # lines
    line0_mdl = get_line_rms_template(grid.var_factory).block
    line1_mdl = get_line_rms_template(grid.var_factory).block
    line2_mdl = get_line_rms_template(grid.var_factory).block
    line3_mdl = get_line_rms_template(grid.var_factory).block
    line4_mdl = get_line_rms_template(grid.var_factory).block
    line5_mdl = get_line_rms_template(grid.var_factory).block
    line6_mdl = get_line_rms_template(grid.var_factory).block
    line7_mdl = get_line_rms_template(grid.var_factory).block
    line8_mdl = get_line_rms_template(grid.var_factory).block
    line9_mdl = get_line_rms_template(grid.var_factory).block
    line10_mdl = get_line_rms_template(grid.var_factory).block
    line11_mdl = get_line_rms_template(grid.var_factory).block
    line12_mdl = get_line_rms_template(grid.var_factory).block
    line13_mdl = get_line_rms_template(grid.var_factory).block

    # The ANDES comparison represents these fixed-ratio generator transformers
    # with the same pi-equivalent RMS equations as an AC line. The static grid
    # objects remain Transformer2W instances so the model is attached to the
    # exact objects compiled by the RMS problem.
    trafo1_mdl: Block = get_line_rms_template(grid.var_factory).block
    trafo2_mdl: Block = get_line_rms_template(grid.var_factory).block
    trafo3_mdl: Block = get_line_rms_template(grid.var_factory).block
    trafo4_mdl: Block = get_line_rms_template(grid.var_factory).block

    #loads
    load1_mdl = get_load_rms_template(grid.var_factory).block
    load2_mdl = get_load_rms_template(grid.var_factory).block

    # set models parameters
    load1_mdl.set_parameter_in_model(var_name="Pl0", new_value=-0.0999999)
    load1_mdl.set_parameter_in_model(var_name="Ql0", new_value=-0.009999999862208533)

    load2_mdl.set_parameter_in_model(var_name="Pl0", new_value=-0.0999999)
    load2_mdl.set_parameter_in_model(var_name="Ql0", new_value=-0.009999999862208533)


    # genqec_mdl1.connect([genqec_mdl1.in_vars[0]], [bus1.rms_model.out_vars[0]])
    # genqec_mdl1.connect([genqec_mdl1.in_vars[1]], [bus1.rms_model.out_vars[1]])
    #
    # genqec_mdl2.connect([genqec_mdl2.in_vars[0]], [bus2.rms_model.out_vars[0]])
    # genqec_mdl2.connect([genqec_mdl2.in_vars[1]], [bus2.rms_model.out_vars[1]])
    #
    # genqec_mdl3.connect([genqec_mdl3.in_vars[0]], [bus3.rms_model.out_vars[0]])
    # genqec_mdl3.connect([genqec_mdl3.in_vars[1]], [bus3.rms_model.out_vars[1]])
    #
    # genqec_mdl4.connect([genqec_mdl4.in_vars[0]], [bus4.rms_model.out_vars[0]])
    # genqec_mdl4.connect([genqec_mdl4.in_vars[1]], [bus4.rms_model.out_vars[1]])
    #
    #
    # line0_mdl.connect([line0_mdl.in_vars[0]], [bus5.rms_model.out_vars[0]])
    # line0_mdl.connect([line0_mdl.in_vars[1]], [bus5.rms_model.out_vars[1]])
    #
    # line0_mdl.connect([line0_mdl.in_vars[2]], [bus6.rms_model.out_vars[0]])
    # line0_mdl.connect([line0_mdl.in_vars[3]], [bus6.rms_model.out_vars[1]])
    #
    # line1_mdl.connect([line1_mdl.in_vars[0]], [bus5.rms_model.out_vars[0]])
    # line1_mdl.connect([line1_mdl.in_vars[1]], [bus5.rms_model.out_vars[1]])
    #
    # line1_mdl.connect([line1_mdl.in_vars[2]], [bus6.rms_model.out_vars[0]])
    # line1_mdl.connect([line1_mdl.in_vars[3]], [bus6.rms_model.out_vars[1]])
    #
    # line2_mdl.connect([line2_mdl.in_vars[0]], [bus6.rms_model.out_vars[0]])
    # line2_mdl.connect([line2_mdl.in_vars[1]], [bus6.rms_model.out_vars[1]])
    #
    # line2_mdl.connect([line2_mdl.in_vars[2]], [bus7.rms_model.out_vars[0]])
    # line2_mdl.connect([line2_mdl.in_vars[3]], [bus7.rms_model.out_vars[1]])
    #
    # line3_mdl.connect([line3_mdl.in_vars[0]], [bus6.rms_model.out_vars[0]])
    # line3_mdl.connect([line3_mdl.in_vars[1]], [bus6.rms_model.out_vars[1]])
    #
    # line3_mdl.connect([line3_mdl.in_vars[2]], [bus7.rms_model.out_vars[0]])
    # line3_mdl.connect([line3_mdl.in_vars[3]], [bus7.rms_model.out_vars[1]])
    #
    # line4_mdl.connect([line4_mdl.in_vars[0]], [bus6.rms_model.out_vars[0]])
    # line4_mdl.connect([line4_mdl.in_vars[1]], [bus6.rms_model.out_vars[1]])
    #
    # line4_mdl.connect([line4_mdl.in_vars[2]], [bus7.rms_model.out_vars[0]])
    # line4_mdl.connect([line4_mdl.in_vars[3]], [bus7.rms_model.out_vars[1]])
    #
    # line5_mdl.connect([line5_mdl.in_vars[0]], [bus7.rms_model.out_vars[0]])
    # line5_mdl.connect([line5_mdl.in_vars[1]], [bus7.rms_model.out_vars[1]])
    #
    # line5_mdl.connect([line5_mdl.in_vars[2]], [bus8.rms_model.out_vars[0]])
    # line5_mdl.connect([line5_mdl.in_vars[3]], [bus8.rms_model.out_vars[1]])
    #
    # line6_mdl.connect([line6_mdl.in_vars[0]], [bus7.rms_model.out_vars[0]])
    # line6_mdl.connect([line6_mdl.in_vars[1]], [bus7.rms_model.out_vars[1]])
    #
    # line6_mdl.connect([line6_mdl.in_vars[2]], [bus8.rms_model.out_vars[0]])
    # line6_mdl.connect([line6_mdl.in_vars[3]], [bus8.rms_model.out_vars[1]])
    #
    # line7_mdl.connect([line7_mdl.in_vars[0]], [bus8.rms_model.out_vars[0]])
    # line7_mdl.connect([line7_mdl.in_vars[1]], [bus8.rms_model.out_vars[1]])
    #
    # line7_mdl.connect([line7_mdl.in_vars[2]], [bus9.rms_model.out_vars[0]])
    # line7_mdl.connect([line7_mdl.in_vars[3]], [bus9.rms_model.out_vars[1]])
    #
    # line8_mdl.connect([line8_mdl.in_vars[0]], [bus8.rms_model.out_vars[0]])
    # line8_mdl.connect([line8_mdl.in_vars[1]], [bus8.rms_model.out_vars[1]])
    #
    # line8_mdl.connect([line8_mdl.in_vars[2]], [bus9.rms_model.out_vars[0]])
    # line8_mdl.connect([line8_mdl.in_vars[3]], [bus9.rms_model.out_vars[1]])
    #
    # line9_mdl.connect([line9_mdl.in_vars[0]], [bus9.rms_model.out_vars[0]])
    # line9_mdl.connect([line9_mdl.in_vars[1]], [bus9.rms_model.out_vars[1]])
    #
    # line9_mdl.connect([line9_mdl.in_vars[2]], [bus10.rms_model.out_vars[0]])
    # line9_mdl.connect([line9_mdl.in_vars[3]], [bus10.rms_model.out_vars[1]])
    #
    # line10_mdl.connect([line10_mdl.in_vars[0]], [bus9.rms_model.out_vars[0]])
    # line10_mdl.connect([line10_mdl.in_vars[1]], [bus9.rms_model.out_vars[1]])
    #
    # line10_mdl.connect([line10_mdl.in_vars[2]], [bus10.rms_model.out_vars[0]])
    # line10_mdl.connect([line10_mdl.in_vars[3]], [bus10.rms_model.out_vars[1]])
    #
    # line11_mdl.connect([line11_mdl.in_vars[0]], [bus9.rms_model.out_vars[0]])
    # line11_mdl.connect([line11_mdl.in_vars[1]], [bus9.rms_model.out_vars[1]])
    #
    # line11_mdl.connect([line11_mdl.in_vars[2]], [bus10.rms_model.out_vars[0]])
    # line11_mdl.connect([line11_mdl.in_vars[3]], [bus10.rms_model.out_vars[1]])
    #
    # line12_mdl.connect([line12_mdl.in_vars[0]], [bus10.rms_model.out_vars[0]])
    # line12_mdl.connect([line12_mdl.in_vars[1]], [bus10.rms_model.out_vars[1]])
    #
    # line12_mdl.connect([line12_mdl.in_vars[2]], [bus11.rms_model.out_vars[0]])
    # line12_mdl.connect([line12_mdl.in_vars[3]], [bus11.rms_model.out_vars[1]])
    #
    # line13_mdl.connect([line13_mdl.in_vars[0]], [bus10.rms_model.out_vars[0]])
    # line13_mdl.connect([line13_mdl.in_vars[1]], [bus10.rms_model.out_vars[1]])
    #
    # line13_mdl.connect([line13_mdl.in_vars[2]], [bus11.rms_model.out_vars[0]])
    # line13_mdl.connect([line13_mdl.in_vars[3]], [bus11.rms_model.out_vars[1]])
    #
    # trafo1_mdl.connect([trafo1_mdl.in_vars[0]], [bus5.rms_model.out_vars[0]])
    # trafo1_mdl.connect([trafo1_mdl.in_vars[1]], [bus5.rms_model.out_vars[1]])
    #
    # trafo1_mdl.connect([trafo1_mdl.in_vars[2]], [bus1.rms_model.out_vars[0]])
    # trafo1_mdl.connect([trafo1_mdl.in_vars[3]], [bus1.rms_model.out_vars[1]])
    #
    # trafo2_mdl.connect([trafo2_mdl.in_vars[0]], [bus6.rms_model.out_vars[0]])
    # trafo2_mdl.connect([trafo2_mdl.in_vars[1]], [bus6.rms_model.out_vars[1]])
    #
    # trafo2_mdl.connect([trafo2_mdl.in_vars[2]], [bus2.rms_model.out_vars[0]])
    # trafo2_mdl.connect([trafo2_mdl.in_vars[3]], [bus2.rms_model.out_vars[1]])
    #
    # trafo3_mdl.connect([trafo3_mdl.in_vars[0]], [bus11.rms_model.out_vars[0]])
    # trafo3_mdl.connect([trafo3_mdl.in_vars[1]], [bus11.rms_model.out_vars[1]])
    #
    # trafo3_mdl.connect([trafo3_mdl.in_vars[2]], [bus3.rms_model.out_vars[0]])
    # trafo3_mdl.connect([trafo3_mdl.in_vars[3]], [bus3.rms_model.out_vars[1]])
    #
    # trafo4_mdl.connect([trafo4_mdl.in_vars[0]], [bus10.rms_model.out_vars[0]])
    # trafo4_mdl.connect([trafo4_mdl.in_vars[1]], [bus10.rms_model.out_vars[1]])
    #
    # trafo4_mdl.connect([trafo4_mdl.in_vars[2]], [bus4.rms_model.out_vars[0]])
    # trafo4_mdl.connect([trafo4_mdl.in_vars[3]], [bus4.rms_model.out_vars[1]])
    #
    #
    #
    # load1_mdl.connect([load1_mdl.in_vars[0]], [bus7.rms_model.out_vars[0]])
    # load1_mdl.connect([load1_mdl.in_vars[1]], [bus7.rms_model.out_vars[1]])
    #
    # load2_mdl.connect([load2_mdl.in_vars[0]], [bus9.rms_model.out_vars[0]])
    # load2_mdl.connect([load2_mdl.in_vars[1]], [bus9.rms_model.out_vars[1]])

    # Attach RMS models through the standard helper so model wiring and device
    # ownership follow the same path used by RMS tests and the GUI scripting flow.
    set_rms_model(device=gen1, model=genqec_mdl1, var_factory=grid.var_factory)
    set_rms_model(device=gen2, model=genqec_mdl2, var_factory=grid.var_factory)
    set_rms_model(device=gen3, model=genqec_mdl3, var_factory=grid.var_factory)
    set_rms_model(device=gen4, model=genqec_mdl4, var_factory=grid.var_factory)

    set_rms_model(device=line0, model=line0_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line1, model=line1_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line2, model=line2_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line3, model=line3_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line4, model=line4_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line5, model=line5_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line6, model=line6_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line7, model=line7_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line8, model=line8_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line9, model=line9_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line10, model=line10_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line11, model=line11_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line12, model=line12_mdl, var_factory=grid.var_factory)
    set_rms_model(device=line13, model=line13_mdl, var_factory=grid.var_factory)

    set_rms_model(device=trafo_G1, model=trafo1_mdl, var_factory=grid.var_factory)
    set_rms_model(device=trafo_G2, model=trafo2_mdl, var_factory=grid.var_factory)
    set_rms_model(device=trafo_G3, model=trafo3_mdl, var_factory=grid.var_factory)
    set_rms_model(device=trafo_G4, model=trafo4_mdl, var_factory=grid.var_factory)

    set_rms_model(device=load1, model=load1_mdl, var_factory=grid.var_factory)
    set_rms_model(device=load2, model=load2_mdl, var_factory=grid.var_factory)

    # The RMS driver evaluates declared event groups. A dedicated base group
    # therefore records the undisturbed Kundur trajectory used by the plots.
    base_events_group: RmsEventsGroup = RmsEventsGroup(name="Kundur base case")
    grid.add_rms_events_group(obj=base_events_group)

    # grid.add_line(line0)
    # grid.add_line(line1)
    # grid.add_line(line2)
    # grid.add_line(line3)
    # grid.add_line(line4)
    # grid.add_line(line5)
    # grid.add_line(line6)
    # grid.add_line(line7)
    # grid.add_line(line8)
    # grid.add_line(line9)
    # grid.add_line(line10)
    # grid.add_line(line11)
    # grid.add_line(line12)
    # grid.add_line(line13)
    # grid.add_line(trafo_G1)
    # grid.add_line(trafo_G2)
    # grid.add_line(trafo_G3)
    # grid.add_line(trafo_G4)
    #
    # grid.add_load(bus=bus7, api_obj=load1)
    # grid.add_load(bus=bus9, api_obj=load2)
    #
    # grid.add_generator(bus=bus1, api_obj=gen1)
    # grid.add_generator(bus=bus2, api_obj=gen2)
    # grid.add_generator(bus=bus3, api_obj=gen3)
    # grid.add_generator(bus=bus4, api_obj=gen4)

    gce.save_file(grid=grid, filename="../../src/tests/data/dynamic_versions/kundur_rms_6_8_1.veragrid")

    pf_options = PowerFlowOptions(
        solver_type=gce.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1e-6,
        max_iter=25,
        control_q=False,
        control_taps_modules=True,
        control_taps_phase=True,
        control_remote_voltage=True,
        orthogonalize_controls=True,
        apply_temperature_correction=True,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )
    power_flow = PowerFlowDriver(grid, pf_options)
    power_flow.run()
    res = power_flow.results
    print(f"Converged: {res.converged}")

    # pr.enable()

    options = RmsOptions(time_step=0.001,
                         simulation_time=20,
                         tolerance=1e-6,
                         integration_method=DynamicIntegrationMethod.DaeBackEuler,
                         initialization_method=RmsInitializationMethod.Explicit,
                         use_init_values=False,
                         max_iter=1000,
                         verbose=0)
    total_simulation_time: float = 0.0
    t0 = time.perf_counter()

    driver: RmsSimulationDriver = RmsSimulationDriver(grid=grid, options=options, pf_results=res)
    driver.run()

    total_simulation_time += time.perf_counter() - t0
    print(f"total simulation time: {total_simulation_time}")

    # Save each physical family in a separate image so voltage, machine
    # dynamics, and power exchange can be inspected independently.
    if driver.results is not None:
        generators: list[Generator] = list([gen1, gen2, gen3, gen4])
        buses: list[Bus] = list([bus1, bus2, bus3, bus4, bus5, bus6, bus7, bus8, bus9, bus10, bus11])
        plot_directory: Path = Path(__file__).resolve().parent / "rms_kundur_plots"
        saved_plot_paths: list[Path] = save_kundur_plots(
            results=driver.results,
            generators=generators,
            buses=buses,
            output_directory=plot_directory,
        )
        saved_plot_path: Path
        for saved_plot_path in saved_plot_paths:
            print(f"Saved Kundur plot: {saved_plot_path}")
        if len(saved_plot_paths) > 0:
            pass
        else:
            print("The RMS simulation did not converge, so no Kundur plots were saved.")
            if driver.logger.has_logs():
                driver.logger.print(title="RMS driver diagnostics")
            else:
                pass
            if driver.problem is not None:
                print_largest_initial_algebraic_residuals(
                    problem=driver.problem,
                    results=driver.results,
                )
            else:
                pass
    else:
        print("No RMS results were available, so no Kundur plots were saved.")



    # plot

    # omega = genrow_mdl1.out_vars[2]
    # Pg = genrow_mdl1.out_vars[0]
    # Qg = genrow_mdl1.out_vars[1]
    # Ir = genrow_mdl1.out_vars[3]
    # Efd = genrow_mdl1.in_vars[3]
    # Te = genrow_mdl1.out_vars[4]

    # delta = find_name_in_block("delta", genrow_mdl1)

    # Generator state variables
    # plt.plot(t, y[:, slv.get_var_idx(omega)], label="omega (pu)")
    # plt.plot(t, y[:, solver.get_var_idx(delta)], label="delta (pu)")
    # plt.plot(t, y[:, solver.get_var_idx(Pg)], label="P (pu)")
    # plt.plot(t, y[:, solver.get_var_idx(Qg)], label="Q (pu)")
    # plt.plot(t, y[:, slv.get_var_idx(Ir)], label="Ir (pu)")

    # plt.legend(loc='upper right', ncol=2)
    # plt.xlabel("Time (s)")
    # plt.ylabel("Values (pu)")
    # plt.xlim([0, 15])
    # # plt.ylim([0.85, 1.15])
    # plt.grid(True)
    # plt.tight_layout()
    # plt.show()


if __name__ == '__main__':
    rms_kundur()
else:
    pass
