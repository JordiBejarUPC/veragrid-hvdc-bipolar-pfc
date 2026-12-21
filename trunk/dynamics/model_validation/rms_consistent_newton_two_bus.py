#!/usr/bin/env python3
"""Exercise RMS consistent-Newton initialization on a two-bus generator grid."""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "src"))

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.synchronous_machines.genqec_exc_gov_sat_template import (
    get_complete_generator_template_rms,
)
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_load_rms_template
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.enumerations import RmsInitializationMethod


def build_grid(removed_init_names: set[str]) -> tuple[gce.MultiCircuit, list[str]]:
    """Build the two-bus RMS grid and optionally remove generator init equations."""
    grid = gce.MultiCircuit(Sbase=100.0, fbase=50.0)
    slack_bus = gce.Bus(name="Bus0", Vnom=90.0, is_slack=True)
    load_bus = gce.Bus(name="Bus1", Vnom=90.0)
    for bus in (slack_bus, load_bus):
        initialize_bus_rms(bus, vf=grid.var_factory)
        grid.add_bus(bus)

    line = gce.Line(
        name="Line0-1",
        bus_from=slack_bus,
        bus_to=load_bus,
        r=0.029585798816568046,
        x=0.07100591715976332,
        b=0.03,
        rate=900.0,
    )
    load = gce.Load(name="Load1", P=10.0, Q=1.0)
    generator = gce.Generator(
        name="Gen0",
        P=100.0,
        vset=1.0,
        Snom=900.0,
        r1=0.3,
        x1=0.86138701,
        freq=50.0,
    )
    grid.add_line(line)
    grid.add_load(bus=load_bus, api_obj=load)
    grid.add_generator(bus=slack_bus, api_obj=generator)

    set_rms_model(
        device=line,
        model=get_line_rms_template(grid.var_factory, name=line.name).block,
        var_factory=grid.var_factory,
    )
    load_model = get_load_rms_template(grid.var_factory, name=load.name).block
    load_model.set_parameter_in_model(var_name="Pl0", new_value=-0.1)
    load_model.set_parameter_in_model(var_name="Ql0", new_value=-0.01)
    set_rms_model(device=load, model=load_model, var_factory=grid.var_factory)

    generator_model = get_complete_generator_template_rms(
        grid.var_factory,
        name=generator.name,
    ).block
    removed: list[str] = []
    for block in generator_model.get_all_blocks():
        for variable in list(block.init_eqs):
            if variable.name in removed_init_names:
                del block.init_eqs[variable]
                removed.append(f"{block.name}.{variable.name}")
    set_rms_model(
        device=generator,
        model=generator_model,
        var_factory=grid.var_factory,
    )
    grid.add_rms_events_group(gce.RmsEventsGroup(name="BaseCase"))
    return grid, removed


def run(
        removed_init_names: set[str],
        fix_pf_bus_voltages: bool,
        initialization_method: RmsInitializationMethod,
) -> bool:
    """Run power flow and consistent-Newton initialization with diagnostics."""
    grid, removed = build_grid(removed_init_names=removed_init_names)
    pf_results = gce.power_flow(
        grid,
        options=gce.PowerFlowOptions(
            solver_type=gce.SolverType.NR,
            retry_with_other_methods=False,
            verbose=0,
            tolerance=1.0e-6,
            max_iter=25,
            control_q=False,
            distributed_slack=False,
        ),
    )
    print(f"Removed init equations: {removed or 'none'}")
    print(f"Power flow converged: {bool(pf_results.converged)}")
    print(f"Fixed PF bus voltages: {fix_pf_bus_voltages}")
    print(f"Initialization method: {initialization_method.value}")

    try:
        problem = RmsProblemDae(
            grid=grid,
            options=gce.RmsOptions(
                tolerance=1.0e-7,
                max_iter=100,
                initialization_method=initialization_method,
                init_fix_pf_bus_voltages=fix_pf_bus_voltages,
            ),
            pf_results=pf_results,
        )
    except RuntimeError as error:
        print(f"Consistent Newton converged: False ({error})")
        return False

    print(f"Algebraic variables/equations: {len(problem.algebraic_vars)}/{len(problem.algebraic_eqs)}")
    print("RMS initialization completed")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--remove-init",
        nargs="*",
        default=[],
        metavar="VARIABLE",
        help="Generator variables whose initialization equations are removed.",
    )
    parser.add_argument(
        "--fix-pf-bus-voltages",
        action="store_true",
        help="Keep bus RMS voltage variables at their power-flow seeds.",
    )
    parser.add_argument(
        "--method",
        choices=("auto", "consistent-newton"),
        default="consistent-newton",
    )
    args = parser.parse_args()
    initialization_method = {
        "auto": RmsInitializationMethod.Auto,
        "consistent-newton": RmsInitializationMethod.ConsistentNewton,
    }[args.method]
    raise SystemExit(
        0
        if run(
            set(args.remove_init),
            fix_pf_bus_voltages=bool(args.fix_pf_bus_voltages),
            initialization_method=initialization_method,
        )
        else 1
    )


if __name__ == "__main__":
    main()
