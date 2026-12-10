"""
OPF Case Study 1: Bipolar system vs its monopolar equivalent
- Builds the bipolar system of CaseStudy1_Bipolar.py and its monopolar equivalent, and solves the AC OPF on both
  grids with both formulations: the original (ac_opf_problem.NonLinearOptimalPfProblem) and the new one
  (acdc_bipolar_opf_formulation.NonlinearBipolarOPFProblem).
- The OPF problems are built and solved directly (compile -> island -> problem -> interior point solver ->
  get_solution), with the same solver settings that ac_opf_worker uses for islands with VSCs. The worker is not
  used, so the original formulation stays the one used by the driver until the new one is validated.
- Monopolar equivalent of a balanced bipole: same DC voltage, double current, so
      r_mono = r / 2,   alpha1_mono = 2*alpha1,   alpha2_mono = alpha2,   alpha3_mono = alpha3 / 2,   rate_mono = 2*rate
  (checked with the power flow: identical generation, VSC losses and DC voltages).
- Expected results:
    1. Monopolar grid, original formulation  -> reference
    2. Monopolar grid, bipolar formulation   -> identical to 1 (single-line still works)
    3. Bipolar grid,   original formulation  -> fails (no negative pole / DMR support)
    4. Bipolar grid,   bipolar formulation   -> same totals as 1 (generation, losses, AC voltages), positive pole =
                                                 monopolar DC voltages, negative pole = -monopolar, DMR ~ 0.
                                                 Initialised with a power flow, which gives the DC polarity
- Same grid as the paper case. The paper case has no loads and equal generator costs, so a load at Bus8 and different
  costs are added to make power flow through the DC link. Bus1 and Bus8 are only connected through VSCs, so they have
  no Ybus entry (both OPF formulations handle that since the Ybus_diag_pos fix).
"""

import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import ConverterControlType
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.OPF.Formulations.ac_opf_problem import NonLinearOptimalPfProblem
from VeraGridEngine.Simulations.OPF.Formulations.acdc_bipolar_opf_formulation import NonlinearBipolarOPFProblem
from VeraGridEngine.Simulations.OPF.NumericalMethods.newton_raphson_ips_fx import interior_point_solver
import math
import numpy as np
import pandas as pd

pd.set_option("display.width", 200)

#Params
Ub = 525 #kV
Sb = 100 #MW
Rb = (Ub ** 2) / Sb #Ohms
Ib = (Sb / Ub) #kA

a = 0.5515/Sb
b = 0.887*(Ib/Sb)
c = 3.77*((Ib**2)/Sb)

dcr_20 = 1.7241e-8 #ohm*m
A = 2.5e-3 #m
r_ohm_km = (dcr_20/A)*1000 # ohm/km
r_ohm = r_ohm_km*100 # ohm for a 100km line
r = (r_ohm/Rb) #p.u. for a 100km line

#OPF Params (not in the power flow case)
P_load = 1500 #MW, load at the receiving AC grid
Cost_g1 = 10 #EUR/MWh, cheap generation at the sending AC grid
Cost_g8 = 50 #EUR/MWh, expensive generation at the receiving AC grid
vsc_rate = 1000 #MVA per pole
tol = 1e-5 #p.u. and MW (IPS tolerance 1e-8 p.u. = 1e-6 MW)

#Interior point settings used by ac_opf_worker for islands with VSCs
ips_xi = 0.995
ips_step_control = False
ips_pf_init = False


# ----------------------------------------------------------------------------------------------------------------------
# Bipolar grid (CaseStudy1_Bipolar)
# ----------------------------------------------------------------------------------------------------------------------
grid_bip = gce.MultiCircuit(name="Bipolar_system", Sbase=Sb)

bus1 = gce.Bus(name="Bus1", Vnom=Ub, is_slack=True)
grid_bip.add_bus(bus1)

#DC buses
bus2 = gce.Bus(name="Bus2", Vnom=Ub, is_dc=True)
grid_bip.add_bus(bus2)

bus3 = gce.Bus(name="Bus3", Vnom=Ub, is_dc=True)
grid_bip.add_bus(bus3)

bus4 = gce.Bus(name="Bus4", Vnom=Ub, is_dc=True, Vm0=1.0, Va0=math.pi)
grid_bip.add_bus(bus4)

bus5 = gce.Bus(name="Bus5", Vnom=Ub, is_dc=True, Vm0=1.0, Va0=math.pi)
grid_bip.add_bus(bus5)

bus6 = gce.Bus(name="Bus6", Vnom=Ub, is_dc=True, is_grounded=True, Vm0=0.000000001, Va0=0.000000001)
grid_bip.add_bus(bus6)

bus7 = gce.Bus(name="Bus7", Vnom=Ub, is_dc=True, vmin=-0.1, vmax=0.1, Vm0=0.000000001, Va0=0.000000001)  # DMR: Vm close to 0, either sign
grid_bip.add_bus(bus7)

bus8 = gce.Bus(name="Bus8", Vnom=Ub, is_slack=True)
grid_bip.add_bus(bus8)

#Generators
grid_bip.add_generator(bus1, gce.Generator(name='g1', vset=1.0, Cost=Cost_g1))
grid_bip.add_generator(bus8, gce.Generator(name='g8', vset=1.0, Cost=Cost_g8))

#Loads
grid_bip.add_load(bus8, gce.Load(name='load8', P=P_load, Q=0.0))

#DC_lines
grid_bip.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=bus2, bus_to=bus3, r=r))
grid_bip.add_dc_line(gce.DcLine(name="dc_line_45", bus_from=bus4, bus_to=bus5, r=r))
grid_bip.add_dc_line(gce.DcLine(name="dc_line_0", bus_from=bus6, bus_to=bus7, r=r))

#VSC (the control modes are only used by the power flow that initialises the bipolar OPF: one Vm_dc reference per
#pole gives the DC polarity. The OPF ignores them: all converters are free)
grid_bip.add_vsc(gce.VSC(name="VSC_1", bus_to=bus1, bus_from=bus2, bus_dc_n=bus6, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Vm_dc, control1_val=1.0,
                         control2=ConverterControlType.Qac, control2_val=0.0))
grid_bip.add_vsc(gce.VSC(name="VSC_2", bus_to=bus1, bus_from=bus4, bus_dc_n=bus6, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Vm_dc, control1_val=-1.0,
                         control2=ConverterControlType.Qac, control2_val=0.0))
grid_bip.add_vsc(gce.VSC(name="VSC_3", bus_from=bus3, bus_to=bus8, bus_dc_n=bus7, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Pdc, control1_val=P_load / 2,
                         control2=ConverterControlType.Qac, control2_val=0.0))
grid_bip.add_vsc(gce.VSC(name="VSC_4", bus_from=bus5, bus_to=bus8, bus_dc_n=bus7, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Pdc, control1_val=P_load / 2,
                         control2=ConverterControlType.Qac, control2_val=0.0))


# ----------------------------------------------------------------------------------------------------------------------
# Monopolar equivalent grid
# ----------------------------------------------------------------------------------------------------------------------
grid_mono = gce.MultiCircuit(name="Monopolar_equivalent", Sbase=Sb)

m_bus1 = gce.Bus(name="Bus1", Vnom=Ub, is_slack=True)
grid_mono.add_bus(m_bus1)

#DC buses
m_bus2 = gce.Bus(name="Bus2", Vnom=Ub, is_dc=True)
grid_mono.add_bus(m_bus2)

m_bus3 = gce.Bus(name="Bus3", Vnom=Ub, is_dc=True)
grid_mono.add_bus(m_bus3)

m_bus8 = gce.Bus(name="Bus8", Vnom=Ub, is_slack=True)
grid_mono.add_bus(m_bus8)

#Generators
grid_mono.add_generator(m_bus1, gce.Generator(name='g1', vset=1.0, Cost=Cost_g1))
grid_mono.add_generator(m_bus8, gce.Generator(name='g8', vset=1.0, Cost=Cost_g8))

#Loads
grid_mono.add_load(m_bus8, gce.Load(name='load8', P=P_load, Q=0.0))

#DC_lines (both poles in parallel)
grid_mono.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=m_bus2, bus_to=m_bus3, r=r/2))

#VSC (both poles in one converter)
grid_mono.add_vsc(gce.VSC(name="VSC_1", bus_to=m_bus1, bus_from=m_bus2, rate=2*vsc_rate,
                          alpha1=2*a, alpha2=b, alpha3=c/2))
grid_mono.add_vsc(gce.VSC(name="VSC_3", bus_from=m_bus3, bus_to=m_bus8, rate=2*vsc_rate,
                          alpha1=2*a, alpha2=b, alpha3=c/2))


# ----------------------------------------------------------------------------------------------------------------------
# OPF options
# ----------------------------------------------------------------------------------------------------------------------
opf_options = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                          ips_tolerance=1e-8,
                                          ips_iterations=300,
                                          ips_trust_radius=1.0,
                                          ips_init_with_pf=False,
                                          acopf_mode=gce.AcOpfMode.ACOPFstd)


# ----------------------------------------------------------------------------------------------------------------------
# 1. Monopolar grid, original formulation
# ----------------------------------------------------------------------------------------------------------------------
# Each problem gets its own compiled circuit: the problem constructor modifies the shunt data of the nc it receives
nc_mono = compile_numerical_circuit_at(grid_mono, t_idx=None)
island_mono = nc_mono.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)[0]
problem_mono_original = NonLinearOptimalPfProblem(nc=island_mono,
                                                  options=opf_options,
                                                  logger=Logger(),
                                                  pf_init=opf_options.ips_init_with_pf,
                                                  Sbus_pf=nc_mono.bus_data.installed_power[island_mono.bus_data.original_idx],
                                                  voltage_pf=nc_mono.bus_data.Vbus[island_mono.bus_data.original_idx])
ips_mono_original = interior_point_solver(problem=problem_mono_original,
                                          max_iter=opf_options.ips_iterations,
                                          tol=opf_options.ips_tolerance,
                                          pf_init=ips_pf_init,
                                          trust=opf_options.ips_trust_radius,
                                          verbose=0,
                                          step_control=ips_step_control,
                                          xi=ips_xi)
res_mono_original = problem_mono_original.get_solution(ips_results=ips_mono_original, verbose=0)


# ----------------------------------------------------------------------------------------------------------------------
# 2. Monopolar grid, bipolar formulation
# ----------------------------------------------------------------------------------------------------------------------
nc_mono = compile_numerical_circuit_at(grid_mono, t_idx=None)
island_mono = nc_mono.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)[0]
problem_mono_bipolar = NonlinearBipolarOPFProblem(nc=island_mono,
                                                  options=opf_options,
                                                  logger=Logger(),
                                                  pf_init=opf_options.ips_init_with_pf,
                                                  Sbus_pf=nc_mono.bus_data.installed_power[island_mono.bus_data.original_idx],
                                                  voltage_pf=nc_mono.bus_data.Vbus[island_mono.bus_data.original_idx])
ips_mono_bipolar = interior_point_solver(problem=problem_mono_bipolar,
                                         max_iter=opf_options.ips_iterations,
                                         tol=opf_options.ips_tolerance,
                                         pf_init=ips_pf_init,
                                         trust=opf_options.ips_trust_radius,
                                         verbose=0,
                                         step_control=ips_step_control,
                                         xi=ips_xi)
res_mono_bipolar = problem_mono_bipolar.get_solution(ips_results=ips_mono_bipolar, verbose=0)


# ----------------------------------------------------------------------------------------------------------------------
# 3. Bipolar grid, original formulation (expected to fail: no negative pole / DMR support)
# ----------------------------------------------------------------------------------------------------------------------
nc_bip = compile_numerical_circuit_at(grid_bip, t_idx=None)
island_bip = nc_bip.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)[0]
try:
    problem_bip_original = NonLinearOptimalPfProblem(nc=island_bip,
                                                     options=opf_options,
                                                     logger=Logger(),
                                                     pf_init=opf_options.ips_init_with_pf,
                                                     Sbus_pf=nc_bip.bus_data.installed_power[island_bip.bus_data.original_idx],
                                                     voltage_pf=nc_bip.bus_data.Vbus[island_bip.bus_data.original_idx])
    ips_bip_original = interior_point_solver(problem=problem_bip_original,
                                             max_iter=opf_options.ips_iterations,
                                             tol=opf_options.ips_tolerance,
                                             pf_init=ips_pf_init,
                                             trust=opf_options.ips_trust_radius,
                                             verbose=0,
                                             step_control=ips_step_control,
                                             xi=ips_xi)
    res_bip_original = problem_bip_original.get_solution(ips_results=ips_bip_original, verbose=0)
except Exception as e:
    res_bip_original = None
    print("3. Bipolar grid, original formulation failed (expected):", type(e).__name__, e)


# ----------------------------------------------------------------------------------------------------------------------
# 4. Bipolar grid, bipolar formulation
# ----------------------------------------------------------------------------------------------------------------------
# Initialised with a power flow, which gives the DC polarity (Va = 0 positive pole, Va = pi negative pole). As in
# ac_opf_worker with VSCs and a converged power flow seed, the interior point multipliers are initialised too.
# Grounded buses are considered, as in the power flow (Bus6 -> Vm = 0)
options_pf = gce.PowerFlowOptions(retry_with_other_methods=False, tolerance=1e-8, use_stored_guess=False)
res_pf_bip = gce.power_flow(grid_bip, options=options_pf)
print("Bipolar grid, initialisation power flow converged:", res_pf_bip.converged, "error:", res_pf_bip.error)

nc_bip = compile_numerical_circuit_at(grid_bip, t_idx=None, consider_grounded_buses=True)
island_bip = nc_bip.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)[0]
try:
    problem_bip_bipolar = NonlinearBipolarOPFProblem(nc=island_bip,
                                                     options=opf_options,
                                                     logger=Logger(),
                                                     pf_init=True,
                                                     Sbus_pf=res_pf_bip.Sbus[island_bip.bus_data.original_idx],
                                                     voltage_pf=res_pf_bip.voltage[island_bip.bus_data.original_idx])
    ips_bip_bipolar = interior_point_solver(problem=problem_bip_bipolar,
                                            max_iter=opf_options.ips_iterations,
                                            tol=opf_options.ips_tolerance,
                                            pf_init=True,
                                            trust=opf_options.ips_trust_radius,
                                            verbose=0,
                                            step_control=ips_step_control,
                                            xi=ips_xi)
    res_bip_bipolar = problem_bip_bipolar.get_solution(ips_results=ips_bip_bipolar, verbose=0)
except Exception as e:
    res_bip_bipolar = None
    print("4. Bipolar grid, bipolar formulation failed:", type(e).__name__, e)


print('\n1. Monopolar grid, original formulation  converged:', res_mono_original.converged, 'error:', res_mono_original.error)
print('2. Monopolar grid, bipolar formulation   converged:', res_mono_bipolar.converged, 'error:', res_mono_bipolar.error)
if res_bip_original is not None:
    print('3. Bipolar grid,   original formulation  converged:', res_bip_original.converged, 'error:', res_bip_original.error)
if res_bip_bipolar is not None:
    print('4. Bipolar grid,   bipolar formulation   converged:', res_bip_bipolar.converged, 'error:', res_bip_bipolar.error)


# ----------------------------------------------------------------------------------------------------------------------
# Comparison 1 vs 2: monopolar grid, both formulations must give the same solution
# ----------------------------------------------------------------------------------------------------------------------
br_mono = list(island_mono.passive_branch_data.names)
gen_mono = list(island_mono.generator_data.names)
vsc_mono = list(island_mono.vsc_data.names)
bus_mono = list(island_mono.bus_data.names)

df_mono = pd.DataFrame({
    "original": np.r_[res_mono_original.Vm, res_mono_original.Va,
                      res_mono_original.Pg * Sb, res_mono_original.Qg * Sb,
                      res_mono_original.Sf.real * Sb,
                      res_mono_original.vsc_Pt * Sb, res_mono_original.vsc_Qt * Sb,
                      res_mono_original.vsc_Pf * Sb, res_mono_original.vsc_It],
    "bipolar": np.r_[res_mono_bipolar.Vm, res_mono_bipolar.Va,
                     res_mono_bipolar.Pg * Sb, res_mono_bipolar.Qg * Sb,
                     res_mono_bipolar.Sf.real * Sb,
                     res_mono_bipolar.vsc_Pt * Sb, res_mono_bipolar.vsc_Qt * Sb,
                     res_mono_bipolar.vsc_Pf * Sb, res_mono_bipolar.vsc_It],
}, index=[f"Vm {name}" for name in bus_mono]
         + [f"Va {name}" for name in bus_mono]
         + [f"P {name} (MW)" for name in gen_mono]
         + [f"Q {name} (MVAr)" for name in gen_mono]
         + [f"Pf {name} (MW)" for name in br_mono]
         + [f"Pt {name} (MW)" for name in vsc_mono]
         + [f"Qt {name} (MVAr)" for name in vsc_mono]
         + [f"Pf {name} (MW)" for name in vsc_mono]
         + [f"It {name} (p.u.)" for name in vsc_mono])
df_mono["abs_diff"] = (df_mono["original"] - df_mono["bipolar"]).abs()

print("\nMonopolar grid: original vs bipolar formulation")
print(df_mono)
print("EQUIVALENT" if df_mono["abs_diff"].max() < tol else "NOT EQUIVALENT", "- max diff:", df_mono["abs_diff"].max())


# ----------------------------------------------------------------------------------------------------------------------
# Comparison 1 vs 4: bipolar grid (bipolar formulation) vs monopolar equivalent (original formulation)
# ----------------------------------------------------------------------------------------------------------------------
if res_bip_bipolar is None or not res_bip_bipolar.converged:
    print("\nBipolar grid vs monopolar equivalent: not available, the bipolar formulation did not converge on the "
          "bipolar grid")
else:
    br_bip = list(island_bip.passive_branch_data.names)
    bus_bip = list(island_bip.bus_data.names)
    Vdc_bip = res_bip_bipolar.Vm * np.cos(res_bip_bipolar.Va)  # signed DC voltage: +Vm positive pole, -Vm negative
    losses_bip = (res_bip_bipolar.Sf.real + res_bip_bipolar.St.real) * Sb
    losses_mono = (res_mono_original.Sf.real + res_mono_original.St.real) * Sb

    df_equiv = pd.DataFrame({
        "monopolar": [res_mono_original.Pg[0] * Sb,
                      res_mono_original.Pg[1] * Sb,
                      res_mono_original.Qg[0] * Sb,
                      res_mono_original.Qg[1] * Sb,
                      res_mono_original.Pg.sum() * Sb - P_load,
                      losses_mono[br_mono.index("dc_line_23")],
                      res_mono_original.Vm[bus_mono.index("Bus1")],
                      res_mono_original.Vm[bus_mono.index("Bus8")],
                      res_mono_original.Vm[bus_mono.index("Bus2")],
                      res_mono_original.Vm[bus_mono.index("Bus3")],
                      -res_mono_original.Vm[bus_mono.index("Bus2")],  # negative pole = -monopolar
                      -res_mono_original.Vm[bus_mono.index("Bus3")],
                      0.0,  # DMR
                      0.0],
        "bipolar": [res_bip_bipolar.Pg[0] * Sb,
                    res_bip_bipolar.Pg[1] * Sb,
                    res_bip_bipolar.Qg[0] * Sb,
                    res_bip_bipolar.Qg[1] * Sb,
                    res_bip_bipolar.Pg.sum() * Sb - P_load,
                    losses_bip[[br_bip.index("dc_line_23"), br_bip.index("dc_line_45"), br_bip.index("dc_line_0")]].sum(),
                    res_bip_bipolar.Vm[bus_bip.index("Bus1")],
                    res_bip_bipolar.Vm[bus_bip.index("Bus8")],
                    Vdc_bip[bus_bip.index("Bus2")],
                    Vdc_bip[bus_bip.index("Bus3")],
                    Vdc_bip[bus_bip.index("Bus4")],
                    Vdc_bip[bus_bip.index("Bus5")],
                    Vdc_bip[bus_bip.index("Bus6")],
                    Vdc_bip[bus_bip.index("Bus7")]],
    }, index=["P g1 (MW)", "P g8 (MW)", "Q g1 (MVAr)", "Q g8 (MVAr)",
              "Total losses (MW)", "DC line losses (MW)",
              "Vm Bus1", "Vm Bus8",
              "Vdc Bus2 (+)", "Vdc Bus3 (+)", "Vdc Bus4 (-)", "Vdc Bus5 (-)", "Vdc Bus6 (DMR)", "Vdc Bus7 (DMR)"])
    df_equiv["abs_diff"] = (df_equiv["monopolar"] - df_equiv["bipolar"]).abs()

    print("\nBipolar grid (bipolar formulation) vs monopolar equivalent (original formulation)")
    print(df_equiv)
    print("EQUIVALENT" if df_equiv["abs_diff"].max() < tol else "NOT EQUIVALENT", "- max diff:", df_equiv["abs_diff"].max())
