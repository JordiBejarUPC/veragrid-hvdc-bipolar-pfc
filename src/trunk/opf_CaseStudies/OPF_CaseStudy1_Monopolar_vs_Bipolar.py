"""
OPF Case Study 1: Bipolar system vs its monopolar equivalent
- Builds the bipolar system of CaseStudy1_Bipolar.py and its monopolar equivalent, and solves the AC OPF on both
  grids with both formulations: the original (ac_opf_problem.NonLinearOptimalPfProblem) and the new one
  (acdc_bipolar_opf_formulation.NonlinearBipolarOPFProblem).
- nonlinear_opf uses the original formulation for monopolar grids and the bipolar one for grids with bipolar VSCs
  (1 and 4). The crossed combinations (2 and 3) are built and solved directly (compile -> island -> problem ->
  interior point solver -> get_solution), with the same solver settings.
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
I_dc_max = 2 #kA, current limit of each DC conductor
dc_rate = I_dc_max * Ub #MW, rate of each DC line (the bipolar formulation limits the current to rate / Sb p.u.)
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
grid_bip.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=bus2, bus_to=bus3, r=r, rate=dc_rate))
grid_bip.add_dc_line(gce.DcLine(name="dc_line_45", bus_from=bus4, bus_to=bus5, r=r, rate=dc_rate))
grid_bip.add_dc_line(gce.DcLine(name="dc_line_0", bus_from=bus6, bus_to=bus7, r=r, rate=dc_rate))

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
grid_mono.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=m_bus2, bus_to=m_bus3, r=r/2, rate=2*dc_rate))

#VSC (both poles in one converter)
grid_mono.add_vsc(gce.VSC(name="VSC_1", bus_to=m_bus1, bus_from=m_bus2, rate=2*vsc_rate,
                          alpha1=2*a, alpha2=b, alpha3=c/2))
grid_mono.add_vsc(gce.VSC(name="VSC_3", bus_from=m_bus3, bus_to=m_bus8, rate=2*vsc_rate,
                          alpha1=2*a, alpha2=b, alpha3=c/2))


# ----------------------------------------------------------------------------------------------------------------------
# OPF options
# ----------------------------------------------------------------------------------------------------------------------
opf_options = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                          ips_tolerance=1e-6,
                                          ips_iterations=300,
                                          ips_trust_radius=1.0,
                                          ips_init_with_pf=False,
                                          acopf_mode=gce.AcOpfMode.ACOPFstd)


# ----------------------------------------------------------------------------------------------------------------------
# 1. Monopolar grid, original formulation
# ----------------------------------------------------------------------------------------------------------------------
res_mono_original = gce.nonlinear_opf(grid_mono, opf_options=opf_options)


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
# Initialised with a power flow, which gives the DC polarity (Va = 0 positive pole, Va = pi negative pole) and the
# starting generator outputs and VSC flows
options_pf = gce.PowerFlowOptions(retry_with_other_methods=False, tolerance=1e-8, use_stored_guess=False)
res_pf_bip = gce.power_flow(grid_bip, options=options_pf)
print("Bipolar grid, initialisation power flow converged:", res_pf_bip.converged, "error:", res_pf_bip.error)

opf_options_bip = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                              ips_tolerance=1e-6,
                                              ips_iterations=300,
                                              ips_trust_radius=1.0,
                                              ips_init_with_pf=True,
                                              acopf_mode=gce.AcOpfMode.ACOPFstd,
                                              acopf_v0=res_pf_bip.voltage,
                                              acopf_S0=res_pf_bip.Sbus,
                                              acopf_Sg0=res_pf_bip.gen_p + 1j * res_pf_bip.gen_q,
                                              acopf_St_vsc0=res_pf_bip.St_vsc,
                                              acopf_If_vsc0=res_pf_bip.If_vsc)
try:
    res_bip_bipolar = gce.nonlinear_opf(grid_bip, opf_options=opf_options_bip)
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
# Comparison: monopolar grid, both formulations must give the same solution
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
# Comparison: bipolar grid (bipolar formulation) vs monopolar equivalent (original formulation)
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


# ----------------------------------------------------------------------------------------------------------------------
# Comparison: power of each DC line, objective function, bus voltages and generation
# (Original monopolar formulation monopolar case vs bipolar formulation bipolar case vs monopolar with bipoalr formulation
# ----------------------------------------------------------------------------------------------------------------------
# Each pole of the bipolar grid must carry half of the power of the monopolar line, and the DMR nothing (balanced)
if res_bip_bipolar is None or not res_bip_bipolar.converged:
    print("\nDC line powers, objective function, voltages and generation: not available, the bipolar formulation did not converge on the "
          "bipolar grid")
else:
    br_bip = list(island_bip.passive_branch_data.names)
    Pf_mono_original = res_mono_original.Sf.real[br_mono.index("dc_line_23")] * Sb
    Pf_mono_bipolar = res_mono_bipolar.Sf.real[br_mono.index("dc_line_23")] * Sb
    Pf_pos = res_bip_bipolar.Sf.real[br_bip.index("dc_line_23")] * Sb
    Pf_neg = res_bip_bipolar.Sf.real[br_bip.index("dc_line_45")] * Sb
    Pf_dmr = res_bip_bipolar.Sf.real[br_bip.index("dc_line_0")] * Sb

    # Objective function: generation cost (EUR/h)
    cost_mono_original = (Cost_g1 * res_mono_original.Pg[0] + Cost_g8 * res_mono_original.Pg[1]) * Sb
    cost_mono_bipolar = (Cost_g1 * res_mono_bipolar.Pg[0] + Cost_g8 * res_mono_bipolar.Pg[1]) * Sb
    cost_bip = (Cost_g1 * res_bip_bipolar.Pg[0] + Cost_g8 * res_bip_bipolar.Pg[1]) * Sb

    nan = np.nan  # element that does not exist in that grid, printed as "-"
    Pf_bip = Pf_pos + Pf_neg + Pf_dmr

    print("\nColumns: mono_original = monopolar grid, original formulation | mono_bipolar = monopolar grid, bipolar "
          "formulation | bipolar = bipolar grid, bipolar formulation")
    print("Converged:", res_mono_original.converged, res_mono_bipolar.converged, res_bip_bipolar.converged)

    # Power of each DC line
    df_lines = pd.DataFrame({
        "mono_original": [Pf_mono_original, nan, nan, nan, Pf_mono_original, nan, nan],
        "mono_bipolar": [Pf_mono_bipolar, nan, nan, nan, Pf_mono_bipolar, nan, nan],
        "bipolar": [nan, Pf_pos, Pf_neg, Pf_dmr, Pf_bip, Pf_pos / Pf_mono_bipolar, Pf_neg / Pf_mono_bipolar],
    }, index=["Pf mono line (MW)", "Pf + pole (MW)", "Pf - pole (MW)", "Pf DMR (MW)", "Pf total (MW)",
              "+ pole / mono line", "- pole / mono line"])
    print("\nDC line powers")
    print(df_lines.to_string(na_rep="-", float_format="%.6f"))

    # Objective function
    df_cost = pd.DataFrame({
        "mono_original": [cost_mono_original, cost_bip - cost_mono_original],
        "mono_bipolar": [cost_mono_bipolar, cost_bip - cost_mono_bipolar],
        "bipolar": [cost_bip, nan],
    }, index=["Objective (EUR/h)", "bipolar - mono (EUR/h)"])
    print("\nObjective function")
    print(df_cost.to_string(na_rep="-", float_format="%.6f"))

    # Bus voltages (DC buses with sign: Vm * cos(Va)) and generation
    Vdc_mono_original = res_mono_original.Vm * np.cos(res_mono_original.Va)
    Vdc_mono_bipolar = res_mono_bipolar.Vm * np.cos(res_mono_bipolar.Va)
    b1, b2, b3, b8 = [bus_mono.index(name) for name in ["Bus1", "Bus2", "Bus3", "Bus8"]]

    df_buses = pd.DataFrame({
        "mono_original": [res_mono_original.Vm[b1], Vdc_mono_original[b2], Vdc_mono_original[b3], nan, nan, nan, nan,
                          res_mono_original.Vm[b8],
                          res_mono_original.Pg[0] * Sb, res_mono_original.Pg[1] * Sb,
                          res_mono_original.Qg[0] * Sb, res_mono_original.Qg[1] * Sb],
        "mono_bipolar": [res_mono_bipolar.Vm[b1], Vdc_mono_bipolar[b2], Vdc_mono_bipolar[b3], nan, nan, nan, nan,
                         res_mono_bipolar.Vm[b8],
                         res_mono_bipolar.Pg[0] * Sb, res_mono_bipolar.Pg[1] * Sb,
                         res_mono_bipolar.Qg[0] * Sb, res_mono_bipolar.Qg[1] * Sb],
        "bipolar": [res_bip_bipolar.Vm[bus_bip.index("Bus1")],
                    Vdc_bip[bus_bip.index("Bus2")],
                    Vdc_bip[bus_bip.index("Bus3")],
                    Vdc_bip[bus_bip.index("Bus4")],
                    Vdc_bip[bus_bip.index("Bus5")],
                    Vdc_bip[bus_bip.index("Bus6")],
                    Vdc_bip[bus_bip.index("Bus7")],
                    res_bip_bipolar.Vm[bus_bip.index("Bus8")],
                    res_bip_bipolar.Pg[0] * Sb, res_bip_bipolar.Pg[1] * Sb,
                    res_bip_bipolar.Qg[0] * Sb, res_bip_bipolar.Qg[1] * Sb],
    }, index=["V Bus1 AC (p.u.)", "V Bus2 + pole (p.u.)", "V Bus3 + pole (p.u.)", "V Bus4 - pole (p.u.)",
              "V Bus5 - pole (p.u.)", "V Bus6 DMR gnd (p.u.)", "V Bus7 DMR (p.u.)", "V Bus8 AC (p.u.)",
              "P g1 (MW)", "P g8 (MW)", "Q g1 (MVAr)", "Q g8 (MVAr)"])
    print("\nBus voltages and generation")
    print(df_buses.to_string(na_rep="-", float_format="%.6f"))
