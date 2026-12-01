"""Prepare and compare default linear economic dispatch in VeraGrid and PyPSA."""

import argparse
import json
import logging
import platform
import sys
from enum import Enum
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

# Resolve the checkout before importing the engine so installed releases cannot win.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import numpy as np
import pandas as pd
import pypsa
import xarray as xr
from linopy import Model, Variable
import VeraGridEngine.api as vg
from VeraGridEngine.basic_structures import get_time_groups
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import MIPSolvers, TimeGrouping


class Study(Enum):
    """The two user-requested studies."""

    Snapshot = "1"
    Hourly = "1b"


def profile_values(device: object, values: np.ndarray, count: int) -> np.ndarray:
    """Extract scenario zero from a device profile.

    :param device: Device retained for contextual errors during inspection.
    :param values: Dense profile values.
    :param count: Expected number of time points.
    :return: A one-dimensional scenario-zero array.
    """
    result: np.ndarray = values[:, 0] if values.ndim == 2 else values
    assert len(result) == count, str(device)
    return result


def prepare_case(source: Path, donor: MultiCircuit, destination: Path) -> MultiCircuit:
    """Create a generation-only benchmark copy with explicit linear costs.

    :param source: Existing repository case.
    :param donor: Existing IEEE39 case providing the missing demand shape.
    :param destination: Output directory for reviewable native case artifacts.
    :return: Prepared case, preserving native profiles where available.
    """
    grid: MultiCircuit = vg.open_file(str(source))
    # Storage introduces intertemporal dispatch, beyond these generation baselines.
    grid.batteries.clear()
    needs_profiles: bool = grid.get_time_number() == 0
    if needs_profiles:
        demand: np.ndarray = np.zeros(donor.get_time_number(), dtype=float)
        for load in donor.loads:
            demand += profile_values(load, load.P_prof.toarray(), len(demand))
        shape: np.ndarray = demand / np.mean(demand)
        grid.format_profiles(donor.time_profile.copy())
        for load in grid.loads:
            load.P_prof = load.P * shape
            load.Q_prof = load.Q * shape
    else:
        pass

    # These are benchmark fuel assumptions, not claims about IEEE plant identities.
    # Prices are retained from the repository's PyPSA-Eur Great Britain case.
    records: list[dict[str, object]] = list()
    largest_capacity: float = max(generator.Pmax for generator in grid.generators)
    for generator in grid.generators:
        fuel: str
        price: float
        if generator.Pmax >= 0.8 * largest_capacity:
            fuel, price = "coal proxy", 24.10344827586207
        elif generator.Pmax >= 0.5 * largest_capacity:
            fuel, price = "CCGT proxy", 47.2
        elif generator.Pmax >= 0.2 * largest_capacity:
            fuel, price = "OCGT proxy", 58.38461538461539
        else:
            fuel, price = "oil proxy", 130.22646310432572
        generator.enabled_dispatch = True
        generator.Cost = price
        generator.Cost0 = 0.0
        generator.Cost2 = 0.0
        generator.Cost_prof = np.full(grid.get_time_number(), price, dtype=float)
        generator.Cost0_prof = np.zeros(grid.get_time_number(), dtype=float)
        generator.Cost2_prof = np.zeros(grid.get_time_number(), dtype=float)
        records.append(dict(name=generator.name, pmax_mw=generator.Pmax,
                            cost_per_mwh=price, assumption=fuel))
    for load in grid.loads:
        # Match unserved demand explicitly rather than hiding it in feasibility fixes.
        load.Cost = 10000.0
        load.Cost_prof = np.full(grid.get_time_number(), 10000.0, dtype=float)
    grid.set_state(t=0, scn_idx=0)
    destination.mkdir(parents=True, exist_ok=True)
    vg.save_file(grid, str(destination / "case.veragrid"))
    pd.DataFrame(records).to_csv(destination / "generator_costs.csv", index=False)
    boundaries: list[int] = get_time_groups(pd.DatetimeIndex(grid.time_profile), TimeGrouping.Hourly)
    metadata: dict[str, object] = dict(
        source=str(source.relative_to(source.parents[2])), source_sha256=sha256(source.read_bytes()).hexdigest(),
        snapshots=grid.get_time_number(), start=str(grid.time_profile[0]), end=str(grid.time_profile[-1]),
        hourly_groups=len(boundaries) - 1, donor_demand_shape=needs_profiles,
        storage_excluded=True, snapshot_profile_index=0,
        cost_source="Grids_and_profiles/grids/pypsa-eur-great-britain-99-bus.veragrid",
        fuel_assignment="Benchmark proxy from Pmax / largest source generator Pmax; not actual plant fuel")
    (destination / "manifest.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return grid


def make_network(grid: MultiCircuit, study: Study) -> pypsa.Network:
    """Translate the default VeraGrid DC formulation into native PyPSA components.

    :param grid: Prepared native grid.
    :param study: Snapshot or hourly grouped study.
    :return: Native PyPSA network with matching loads, costs, and branch reactances.
    """
    network: pypsa.Network = pypsa.Network(name=grid.name)
    times: pd.DatetimeIndex = pd.DatetimeIndex(grid.time_profile)
    if study == Study.Snapshot:
        times = times[:1]
    else:
        pass
    network.set_snapshots(times)
    # VeraGrid's default linear objective sums cost rates without duration weights.
    network.snapshot_weightings.loc[:, :] = 1.0
    bus_lookup: dict[object, str] = dict()
    for index, bus in enumerate(grid.buses):
        label: str = f"bus_{index}"
        bus_lookup[bus] = label
        # Unit voltage makes X/Sbase give exactly VeraGrid's MW/radian slope.
        network.add("Bus", label, v_nom=1.0, carrier="AC")
    count: int = grid.get_time_number()
    for index, generator in enumerate(grid.generators):
        pmax: np.ndarray = profile_values(generator, generator.Pmax_prof.toarray(), count)[:len(times)]
        pmin: np.ndarray = profile_values(generator, generator.Pmin_prof.toarray(), count)[:len(times)]
        active: np.ndarray = profile_values(generator, generator.active_prof.toarray(), count)[:len(times)]
        capacity: float = max(float(np.max(np.abs(pmax))), abs(generator.Pmax), 1.0)
        network.add("Generator", f"gen_{index}", bus=bus_lookup[generator.bus],
                    p_nom=capacity, p_min_pu=pmin * active / capacity,
                    p_max_pu=pmax * active / capacity, marginal_cost=generator.Cost)
    for index, load in enumerate(grid.loads):
        power: np.ndarray = profile_values(load, load.P_prof.toarray(), count)[:len(times)]
        active_load: np.ndarray = profile_values(load, load.active_prof.toarray(), count)[:len(times)]
        power = power * active_load
        network.add("Load", f"load_{index}", bus=bus_lookup[load.bus], p_set=power)
        network.add("Generator", f"shed_{index}", bus=bus_lookup[load.bus],
                    p_nom=max(float(np.max(power)), 1.0), p_min_pu=0.0,
                    p_max_pu=np.maximum(power, 0.0) / max(float(np.max(power)), 1.0),
                    marginal_cost=load.Cost)
    # Fixed transformer magnitudes are absent from VeraGrid's default DC equation.
    # Preserve that equation rather than silently using PyPSA transformer conventions.
    for index, branch in enumerate(grid.get_branches(add_hvdc=False, add_vsc=False, add_switch=True)):
        assert branch.active and abs(branch.tap_phase) < 1e-12 if isinstance(branch, vg.Transformer2W) else branch.active
        network.add("Line", f"branch_{index}", bus0=bus_lookup[branch.bus_from],
                    bus1=bus_lookup[branch.bus_to], x=branch.X / grid.Sbase,
                    r=0.0, s_nom=branch.rate if branch.monitor_loading else 1e9,
                    capital_cost=0.0)
    return network


def soften_limits(network: pypsa.Network, grid: MultiCircuit) -> None:
    """Match VeraGrid's default penalized branch overloads in the PyPSA model.

    :param network: Network with a freshly created Linopy model.
    :param grid: Source of overload penalties.
    :return: None.
    """
    model: Model = network.model
    flow: Variable = model.variables["Line-s"]
    positive: Variable = model.add_variables(lower=0.0, coords=flow.coords, name="overload_positive")
    negative: Variable = model.add_variables(lower=0.0, coords=flow.coords, name="overload_negative")
    limits: xr.DataArray = xr.DataArray(network.lines.s_nom.to_numpy(),
                                      coords=[network.lines.index], dims=["name"])
    penalties: xr.DataArray = xr.DataArray(
        np.array([branch.Cost for branch in grid.get_branches(add_hvdc=False, add_vsc=False, add_switch=True)]),
        coords=[network.lines.index], dims=["name"])
    model.remove_constraints("Line-fix-s-upper")
    model.remove_constraints("Line-fix-s-lower")
    model.add_constraints(flow + positive - negative <= limits, name="soft_upper")
    model.add_constraints(flow + positive - negative >= -limits, name="soft_lower")
    model.objective += ((positive + negative) * penalties).sum()


def run_veragrid(grid: MultiCircuit, study: Study) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, bool]:
    """Run the public VeraGrid driver with default options and requested grouping.

    :param grid: Prepared case.
    :param study: Requested study.
    :return: Generation, shedding, branch flows, wall seconds, and solve success.
    """
    options: vg.OptimalPowerFlowOptions = vg.OptimalPowerFlowOptions(mip_solver=MIPSolvers.HIGHS)
    started: float = perf_counter()
    if study == Study.Snapshot:
        driver: vg.OptimalPowerFlowDriver = vg.OptimalPowerFlowDriver(grid=grid, options=options)
        driver.run()
        return (driver.results.generator_power[None, :].copy(),
                driver.results.load_shedding[None, :].copy(),
                driver.results.Sf.real[None, :].copy(), perf_counter() - started,
                bool(driver.results.converged))
    else:
        options.time_grouping = TimeGrouping.Hourly
        ts_driver: vg.OptimalPowerFlowTimeSeriesDriver = vg.OptimalPowerFlowTimeSeriesDriver(
            grid=grid, options=options, time_indices=grid.get_all_time_indices(), scn_idx=0)
        ts_driver.run()
        return (ts_driver.results.generator_power.copy(), ts_driver.results.load_shedding.copy(),
                ts_driver.results.Sf.real.copy(), perf_counter() - started,
                bool(np.all(ts_driver.results.converged)))


def run_pypsa(network: pypsa.Network, grid: MultiCircuit, study: Study) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, bool]:
    """Solve PyPSA in the same partitions used by VeraGrid's public driver.

    :param network: Matched network.
    :param grid: Prepared case providing native grouping and penalties.
    :param study: Requested study.
    :return: Generation, shedding, branch flows, wall seconds, and solve success.
    """
    boundaries: list[int] = get_time_groups(network.snapshots, TimeGrouping.Hourly)
    groups: list[pd.DatetimeIndex] = list()
    if study == Study.Snapshot or len(network.snapshots) == 1:
        groups.append(network.snapshots)
    else:
        for index in range(1, len(boundaries)):
            stop: int = boundaries[index] + (1 if index == len(boundaries) - 1 else 0)
            groups.append(network.snapshots[boundaries[index - 1]:stop])
    generation: np.ndarray = np.zeros((len(network.snapshots), len(grid.generators)), dtype=float)
    shedding: np.ndarray = np.zeros((len(network.snapshots), len(grid.loads)), dtype=float)
    flows: np.ndarray = np.zeros((len(network.snapshots), len(network.lines)), dtype=float)
    solved: bool = True
    started: float = perf_counter()
    for group_index, group in enumerate(groups):
        network.optimize.create_model(snapshots=group, consistency_check=False, include_objective_constant=False)
        soften_limits(network, grid)
        status: tuple[str, str] = network.optimize.solve_model(
            solver_name="highs", log_to_console=False, io_api="direct")
        solved = solved and status == ("ok", "optimal")
        rows: np.ndarray = network.snapshots.get_indexer(group)
        generation[rows] = network.generators_t.p.loc[group, [f"gen_{i}" for i in range(len(grid.generators))]].to_numpy()
        shedding[rows] = network.generators_t.p.loc[group, [f"shed_{i}" for i in range(len(grid.loads))]].to_numpy()
        flows[rows] = network.lines_t.p0.loc[group].to_numpy()
        if study == Study.Hourly and (group_index + 1) % 24 == 0:
            print(f"  PyPSA hourly groups: {group_index + 1}/{len(groups)}", flush=True)
        else:
            pass
    return generation, shedding, flows, perf_counter() - started, solved


def compare_case(grid: MultiCircuit, destination: Path, study: Study) -> dict[str, object]:
    """Persist independent results and calculate feasibility and cost comparisons.

    :param grid: Prepared native grid.
    :param destination: Case output folder.
    :param study: Requested study.
    :return: Compact comparison record suitable for a CSV report.
    """
    network: pypsa.Network = make_network(grid, study)
    network.export_to_netcdf(destination / f"pypsa_{study.value}.nc")
    if study == Study.Snapshot:
        # Warm JIT and solver initialization in both tools before reporting timings.
        run_veragrid(grid, study)
        run_pypsa(network, grid, study)
    else:
        pass
    vg_power, vg_shed, vg_flow, vg_seconds, vg_ok = run_veragrid(grid, study)
    pp_power, pp_shed, pp_flow, pp_seconds, pp_ok = run_pypsa(network, grid, study)
    costs: np.ndarray = np.array([generator.Cost for generator in grid.generators])
    penalties: np.ndarray = np.array([branch.Cost for branch in grid.get_branches(add_hvdc=False, add_vsc=False, add_switch=True)])
    limits: np.ndarray = network.lines.s_nom.to_numpy()
    vg_overload: np.ndarray = np.maximum(np.abs(vg_flow) - limits, 0.0)
    pp_overload: np.ndarray = np.maximum(np.abs(pp_flow) - limits, 0.0)
    vg_cost: float = float(np.sum(vg_power * costs) + np.sum(vg_shed) * 10000.0 + np.sum(vg_overload * penalties))
    pp_cost: float = float(np.sum(pp_power * costs) + np.sum(pp_shed) * 10000.0 + np.sum(pp_overload * penalties))
    demand: np.ndarray = network.get_switchable_as_dense("Load", "p_set").sum(axis=1).to_numpy()
    vg_balance: float = float(np.max(np.abs(vg_power.sum(axis=1) + vg_shed.sum(axis=1) - demand)))
    pp_balance: float = float(np.max(np.abs(pp_power.sum(axis=1) + pp_shed.sum(axis=1) - demand)))
    relative_gap: float = abs(vg_cost - pp_cost) / max(abs(vg_cost), 1.0)
    for engine, power, shed, flow in (("veragrid", vg_power, vg_shed, vg_flow), ("pypsa", pp_power, pp_shed, pp_flow)):
        np.savez_compressed(destination / f"{engine}_{study.value}_results.npz",
                            generation=power, shedding=shed, branch_flow=flow)
    vg_feasibility: float = check_dispatch(network, grid, vg_power, vg_shed, vg_flow)
    pp_feasibility: float = check_dispatch(network, grid, pp_power, pp_shed, pp_flow)
    passed: bool = (vg_ok and pp_ok and relative_gap < 1e-6
                    and max(vg_balance, pp_balance, vg_feasibility, pp_feasibility) < 1e-5)
    return dict(case=destination.name, study=study.value, snapshots=len(network.snapshots),
                veragrid_seconds=vg_seconds, pypsa_seconds=pp_seconds,
                veragrid_solved=vg_ok, pypsa_solved=pp_ok, passed=passed,
                veragrid_cost_rate_sum=vg_cost, pypsa_cost_rate_sum=pp_cost,
                relative_cost_gap=relative_gap, max_dispatch_difference_mw=float(np.max(np.abs(vg_power - pp_power))),
                veragrid_balance_error_mw=vg_balance, pypsa_balance_error_mw=pp_balance,
                veragrid_feasibility_error_mw=vg_feasibility, pypsa_feasibility_error_mw=pp_feasibility,
                veragrid_shedding_mw_sum=float(np.sum(vg_shed)), pypsa_shedding_mw_sum=float(np.sum(pp_shed)),
                veragrid_overload_mw_max=float(np.max(vg_overload)), pypsa_overload_mw_max=float(np.max(pp_overload)))


def check_dispatch(network: pypsa.Network, grid: MultiCircuit, power: np.ndarray, shed: np.ndarray, flow: np.ndarray) -> float:
    """Independently check nodal balance, generator bounds, and DC flow equations.

    :param network: Matching component data and profiles.
    :param grid: Source bus angle limits and reference bus.
    :param power: Generator dispatch in source order.
    :param shed: Unserved demand in source order.
    :param flow: Branch active power in source order.
    :return: Largest violation in MW.
    """
    incidence: np.ndarray = np.zeros((len(network.buses), len(network.lines)), dtype=float)
    injection: np.ndarray = np.zeros((len(power), len(network.buses)), dtype=float)
    # NetCDF can omit profiles equal to static defaults; resolve both representations.
    load_profiles: pd.DataFrame = network.get_switchable_as_dense("Load", "p_set")
    for index, row in enumerate(network.lines.itertuples()):
        incidence[network.buses.index.get_loc(row.bus0), index] = 1.0
        incidence[network.buses.index.get_loc(row.bus1), index] = -1.0
    for index in range(power.shape[1]):
        bus: str = network.generators.loc[f"gen_{index}", "bus"]
        injection[:, network.buses.index.get_loc(bus)] += power[:, index]
    for index, row in enumerate(network.loads.itertuples()):
        injection[:, network.buses.index.get_loc(row.bus)] += shed[:, index] - load_profiles[row.Index].to_numpy()
    balance_error: float = float(np.max(np.abs(injection - flow @ incidence.T)))
    # Recover angles from all branch differences; this also checks every cycle.
    angles: np.ndarray = np.linalg.lstsq(incidence.T, (flow * network.lines.x.to_numpy()).T, rcond=None)[0]
    flow_error: float = float(np.max(np.abs((incidence.T @ angles).T / network.lines.x.to_numpy() - flow)))
    references: list[int] = [index for index, bus in enumerate(grid.buses) if bus.is_slack]
    assert len(references) == 1, "This baseline requires one connected system and one explicit reference bus"
    angles -= angles[references[0], :].copy()
    lower_angles: np.ndarray = np.array([bus.angle_min for bus in grid.buses])[:, None]
    upper_angles: np.ndarray = np.array([bus.angle_max for bus in grid.buses])[:, None]
    assert np.all(angles >= lower_angles - 1e-8) and np.all(angles <= upper_angles + 1e-8), "Source angle bounds violated"
    generator_names: list[str] = [f"gen_{index}" for index in range(power.shape[1])]
    capacity: np.ndarray = network.generators.loc[generator_names, "p_nom"].to_numpy()
    minimum: np.ndarray = network.get_switchable_as_dense("Generator", "p_min_pu")[generator_names].to_numpy() * capacity
    maximum: np.ndarray = network.get_switchable_as_dense("Generator", "p_max_pu")[generator_names].to_numpy() * capacity
    bounds_error: float = max(float(np.max(minimum - power)), float(np.max(power - maximum)), 0.0)
    load_power: np.ndarray = load_profiles.to_numpy()
    shed_error: float = max(float(np.max(-shed)), float(np.max(shed - np.maximum(load_power, 0.0))), 0.0)
    return max(balance_error, flow_error, bounds_error, shed_error)


def verify_artifacts(directory: Path) -> None:
    """Reopen saved native cases and PyPSA networks to validate delivered inputs.

    :param directory: Directory containing a prepared case and its study files.
    :return: None; inconsistent saved artifacts fail with an assertion.
    """
    grid: MultiCircuit = vg.open_file(str(directory / "case.veragrid"))
    manifest: dict[str, object] = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    costs: pd.DataFrame = pd.read_csv(directory / "generator_costs.csv")
    assert grid.get_time_number() == manifest["snapshots"]
    assert len(grid.batteries) == 0
    assert np.allclose(np.array([generator.Cost for generator in grid.generators]), costs.cost_per_mwh.to_numpy())
    for study in Study:
        network: pypsa.Network = pypsa.Network(directory / f"pypsa_{study.value}.nc")
        expected_points: int = 1 if study == Study.Snapshot else grid.get_time_number()
        assert len(network.snapshots) == expected_points
        assert len(network.buses) == len(grid.buses)
        assert network.snapshots.equals(pd.DatetimeIndex(grid.time_profile[:expected_points]))
        load_profiles: pd.DataFrame = network.get_switchable_as_dense("Load", "p_set")
        maximum_profiles: pd.DataFrame = network.get_switchable_as_dense("Generator", "p_max_pu")
        for index, load in enumerate(grid.loads):
            native_load: np.ndarray = profile_values(load, load.P_prof.toarray(), grid.get_time_number())[:expected_points]
            native_active: np.ndarray = profile_values(load, load.active_prof.toarray(), grid.get_time_number())[:expected_points]
            assert np.allclose(native_load * native_active, load_profiles[f"load_{index}"].to_numpy())
        for index, generator in enumerate(grid.generators):
            capacity: float = float(network.generators.loc[f"gen_{index}", "p_nom"])
            native_maximum: np.ndarray = profile_values(generator, generator.Pmax_prof.toarray(), grid.get_time_number())[:expected_points]
            native_availability: np.ndarray = profile_values(generator, generator.active_prof.toarray(), grid.get_time_number())[:expected_points]
            assert np.allclose(native_maximum * native_availability,
                               maximum_profiles[f"gen_{index}"].to_numpy() * capacity)
            assert np.isclose(generator.Cost, network.generators.loc[f"gen_{index}", "marginal_cost"])
        for engine in ("veragrid", "pypsa"):
            with np.load(directory / f"{engine}_{study.value}_results.npz") as results:
                assert results["generation"].shape == (expected_points, len(grid.generators))
                assert results["shedding"].shape == (expected_points, len(grid.loads))
                assert results["branch_flow"].shape == (expected_points, len(network.lines))
                assert check_dispatch(network, grid, results["generation"], results["shedding"], results["branch_flow"]) < 1e-5
    print(f"Verified saved artifacts: {directory.name}", flush=True)


def main() -> None:
    """Prepare the repository cases and run both requested studies.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", default="all", choices=("all", "ieee39", "ieee57", "ieee118"))
    parser.add_argument("--verify-only", action="store_true", help="Reopen and verify existing delivered artifacts.")
    arguments: argparse.Namespace = parser.parse_args()
    logging.getLogger("pypsa").setLevel(logging.ERROR)
    logging.getLogger("linopy").setLevel(logging.ERROR)
    pypsa.options.api.legacy_string_dtype = False
    root: Path = Path(__file__).resolve().parents[2]
    output: Path = Path(__file__).resolve().parent
    sources: Path = root / "Grids_and_profiles" / "grids"
    if arguments.verify_only:
        for directory in sorted((output / "cases").iterdir()):
            if arguments.case in ("all", directory.name):
                verify_artifacts(directory)
            else:
                pass
        return
    else:
        pass
    donor: MultiCircuit = vg.open_file(str(sources / "IEEE39_1W.gridcal"))
    records: list[dict[str, object]] = list()
    for name, filename in (("ieee39", "IEEE39_1W.gridcal"),
                           ("ieee57", "IEEE57_withcont_withprofiles.gridcal"),
                           ("ieee118", "IEEE118_opf.gridcal")):
        destination: Path = output / "cases" / name
        if arguments.case in ("all", name):
            print(f"Preparing {name}", flush=True)
            grid: MultiCircuit = prepare_case(sources / filename, donor, destination)
            for study in Study:
                print(f"Running {name} study {study.value}: {grid.get_time_number()} available time points", flush=True)
                record: dict[str, object] = compare_case(grid, destination, study)
                records.append(record)
                print(json.dumps(record), flush=True)
                pd.DataFrame(records).to_csv(output / "results.csv", index=False)
            verify_artifacts(destination)
        else:
            pass
    versions: dict[str, str] = dict(python=sys.version, pypsa=pypsa.__version__, veragrid_source=vg.__file__,
                                    highspy=version("highspy"), pulp=version("pulp"), numpy=version("numpy"),
                                    pandas=version("pandas"), platform=platform.platform(), processor=platform.processor())
    (output / "versions.json").write_text(json.dumps(versions, indent=2), encoding="utf-8")
    assert all(record["passed"] for record in records), "Benchmark comparisons failed; inspect results.csv"


if __name__ == "__main__":
    main()
else:
    pass
