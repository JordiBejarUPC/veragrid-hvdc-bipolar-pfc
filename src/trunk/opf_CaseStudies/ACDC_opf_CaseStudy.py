import os
import VeraGridEngine as gce
from VeraGridEngine.enumerations import FileType
import pandas as pd
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.OPF.Formulations.acdc_bipolar_opf_formulation import NonlinearBipolarOPFProblem

# Paths relative to this script, so it runs from any working directory
GRIDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "grids")
case_name = "case5_acdc"
input_grid = os.path.join(GRIDS_DIR, f"{case_name}.veragrid")

# Convert the MATPOWER file only when the .veragrid does not exist yet
if not os.path.exists(input_grid):
    my_grid = gce.open_file(filename=os.path.join(GRIDS_DIR, f"{case_name}.m"),
                            options=gce.FileOpenOptions(file_type=FileType.Matpower))
    gce.save_file(my_grid, input_grid)

grid = gce.open_file(input_grid)

# print("Grid Buses:")
# for i, bus in enumerate(grid.buses):
#     print(f"  [{i}] {bus.name} - is_dc: {bus.is_dc}, Vnom: {bus.Vnom}")

opf_options = gce.OptimalPowerFlowOptions(verbose=2,
                                          solver=gce.SolverType.NONLINEAR_OPF,
                                          ips_tolerance=1e-6,
                                          ips_iterations=500,
                                          ips_trust_radius=1.0,
                                          ips_init_with_pf=False,
                                          ips_control_q_limits=False,
                                          acopf_mode=gce.AcOpfMode.ACOPFstd,
                                          acopf_v0=None,
                                          acopf_S0=None,
                                         )

opf_driver = gce.OptimalPowerFlowDriver(grid=grid, options=opf_options)
opf_driver.run()

opf_res: gce.OptimalPowerFlowResults = opf_driver.results
print("Converged:", opf_res.converged)
print("Error:", opf_res.error)
print("Buses:\n", opf_res.get_bus_df())
print("Generators:\n", opf_res.get_gen_df())
print("Branches:\n", opf_res.get_branch_df())


#Validation Step 0:
# get_x_names, get_g_names and get_h_names included into the opfBipolarOPFProblem class
#Good for validation of the problem formulation
nc = compile_numerical_circuit_at(grid, t_idx=None)
islands = nc.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)

for k, isl in enumerate(islands):
    problem = NonlinearBipolarOPFProblem(nc=isl, options=opf_options, logger=gce.Logger(),
                                         pf_init=opf_options.ips_init_with_pf,
                                         Sbus_pf=nc.bus_data.installed_power[isl.bus_data.original_idx],
                                         voltage_pf=nc.bus_data.Vbus[isl.bus_data.original_idx])
    f, g, h = problem.update(problem.var2x())

    df_x = pd.DataFrame({"x0": problem.var2x()}, index=problem.get_x_names())
    df_g = pd.DataFrame({"g(x0)": g}, index=problem.get_g_names())
    df_h = pd.DataFrame({"h(x0)": h}, index=problem.get_h_names())

    for name, df in (("x", df_x), ("g", df_g), ("h", df_h)):
        print(f"\nIsland {k} - {name}:")
        print(df.index.str.extract(r"^(\w+)\[")[0].value_counts(sort=False).to_string())

    print("x names:", df_x.index.tolist())
    print("g names:", df_g.index.tolist())
    print("h names:", df_h.index.tolist())
