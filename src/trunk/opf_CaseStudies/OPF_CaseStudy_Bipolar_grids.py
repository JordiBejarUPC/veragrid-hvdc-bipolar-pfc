"""
Operation of a bipolar HVDC grid with the bipolar OPF formulation: balanced vs unbalanced, with and without an active
DC line current limit.

The grid is the bipolar one of OPF_CaseStudy1_Monopolar_vs_Bipolar.py:

    Bus1 (AC, g1) - VSC_1 - Bus2 (+) -- dc_line_23 -- Bus3 (+) - VSC_3 - Bus8 (AC, g8, load)
                            Bus6 (gnd) - dc_line_0 (DMR) - Bus7
                  - VSC_2 - Bus4 (-) -- dc_line_45 -- Bus5 (-) - VSC_4 -

Each case changes only the data in the "cases" list. For every case:
  1. A power flow gives the starting point of the OPF (DC polarity, generators and VSC flows)
  2. The OPF is solved
  3. The OPF results are set as the controls of a power flow, which must give the same operating point
"""

import math
import numpy as np
import pandas as pd
import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import ConverterControlType

pd.set_option("display.width", 250)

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

#OPF Params
P_load = 1500 #MW, load at the receiving AC grid
Cost_g1 = 10 #EUR/MWh, cheap generation at the sending AC grid
Cost_g8 = 50 #EUR/MWh, expensive generation at the receiving AC grid
vsc_rate = 1000 #MVA per pole
tol_ips = 1e-6 #p.u.
tol_pf = 1e-2 #MW, maximum power difference allowed between the OPF and the power flow
tol_v = 1e-5 #p.u., maximum voltage difference allowed between the OPF and the power flow

# ----------------------------------------------------------------------------------------------------------------------
# Cases
# ----------------------------------------------------------------------------------------------------------------------
# I_max:    current limit of every DC line (kA). With 2 kA the limit is not active
# vsc4:     rate of VSC_4 (MVA), 0 = VSC_4 out of service
# r_neg:    multiplier of the resistance of the negative pole line
# Pdc:      DC power of VSC_3 and VSC_4 in the initialisation power flow (MW)
cases = [
    dict(name="Balanced",                    I_max=2, vsc4=1000, r_neg=1,  Pdc=(750, 750)),
    dict(name="VSC_4 at 500 MVA",            I_max=2, vsc4=500,  r_neg=1,  Pdc=(1000, 500)),
    dict(name="Negative line R x50",         I_max=2, vsc4=1000, r_neg=50, Pdc=(750, 750)),
    dict(name="VSC_4 out",                   I_max=2, vsc4=0,    r_neg=1,  Pdc=(1000, 0)),

    dict(name="Balanced",                    I_max=1, vsc4=1000, r_neg=1,  Pdc=(750, 750)),
    dict(name="VSC_4 at 500 MVA",            I_max=1, vsc4=500,  r_neg=1,  Pdc=(1000, 500)),
    dict(name="Negative line R x50",         I_max=1, vsc4=1000, r_neg=50, Pdc=(750, 750)),
    dict(name="VSC_4 out",                   I_max=1, vsc4=0,    r_neg=1,  Pdc=(1000, 0)),
]

rows = list()

for case in cases:

    # ------------------------------------------------------------------------------------------------------------------
    # Bipolar grid
    # ------------------------------------------------------------------------------------------------------------------
    dc_rate = case["I_max"] * Ub #MW, the bipolar formulation limits the DC current to rate / Sb p.u.

    grid = gce.MultiCircuit(name="Bipolar_system", Sbase=Sb)

    bus1 = gce.Bus(name="Bus1", Vnom=Ub, is_slack=True)
    grid.add_bus(bus1)

    #DC buses
    bus2 = gce.Bus(name="Bus2", Vnom=Ub, is_dc=True)
    grid.add_bus(bus2)

    bus3 = gce.Bus(name="Bus3", Vnom=Ub, is_dc=True)
    grid.add_bus(bus3)

    bus4 = gce.Bus(name="Bus4", Vnom=Ub, is_dc=True, Vm0=1.0, Va0=math.pi)
    grid.add_bus(bus4)

    bus5 = gce.Bus(name="Bus5", Vnom=Ub, is_dc=True, Vm0=1.0, Va0=math.pi)
    grid.add_bus(bus5)

    bus6 = gce.Bus(name="Bus6", Vnom=Ub, is_dc=True, is_grounded=True, Vm0=0.000000001, Va0=0.000000001)
    grid.add_bus(bus6)

    bus7 = gce.Bus(name="Bus7", Vnom=Ub, is_dc=True, vmin=-0.1, vmax=0.1, Vm0=0.000000001, Va0=0.000000001)  # DMR
    grid.add_bus(bus7)

    bus8 = gce.Bus(name="Bus8", Vnom=Ub, is_slack=True)
    grid.add_bus(bus8)

    #Generators
    g1 = gce.Generator(name='g1', vset=1.0, Cost=Cost_g1)
    grid.add_generator(bus1, g1)
    g8 = gce.Generator(name='g8', vset=1.0, Cost=Cost_g8)
    grid.add_generator(bus8, g8)

    #Loads
    grid.add_load(bus8, gce.Load(name='load8', P=P_load, Q=0.0))

    #DC_lines
    r_neg = r * case["r_neg"]
    grid.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=bus2, bus_to=bus3, r=r, rate=dc_rate))
    grid.add_dc_line(gce.DcLine(name="dc_line_45", bus_from=bus4, bus_to=bus5, r=r_neg, rate=dc_rate))
    grid.add_dc_line(gce.DcLine(name="dc_line_0", bus_from=bus6, bus_to=bus7, r=r, rate=dc_rate))

    #VSC (the control modes are only used by the power flows, the OPF ignores them)
    vsc1 = gce.VSC(name="VSC_1", bus_to=bus1, bus_from=bus2, bus_dc_n=bus6, rate=vsc_rate,
                   alpha1=a, alpha2=b, alpha3=c,
                   control1=ConverterControlType.Vm_dc, control1_val=1.0,
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc1)

    vsc2 = gce.VSC(name="VSC_2", bus_to=bus1, bus_from=bus4, bus_dc_n=bus6, rate=vsc_rate,
                   alpha1=a, alpha2=b, alpha3=c,
                   control1=ConverterControlType.Vm_dc, control1_val=-1.0,
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc2)

    vsc3 = gce.VSC(name="VSC_3", bus_from=bus3, bus_to=bus8, bus_dc_n=bus7, rate=vsc_rate,
                   alpha1=a, alpha2=b, alpha3=c,
                   control1=ConverterControlType.Pdc, control1_val=case["Pdc"][0],
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc3)

    vsc4 = gce.VSC(name="VSC_4", bus_from=bus5, bus_to=bus8, bus_dc_n=bus7, rate=case["vsc4"],
                   alpha1=a, alpha2=b, alpha3=c,
                   control1=ConverterControlType.Pdc, control1_val=case["Pdc"][1],
                   control2=ConverterControlType.Qac, control2_val=0.0)
    if case["vsc4"] > 0: # out of service = not added, because the OPF can still use the elements with active=False
        grid.add_vsc(vsc4)

    # ------------------------------------------------------------------------------------------------------------------
    # 1. Initialisation power flow
    # ------------------------------------------------------------------------------------------------------------------
    options_pf = gce.PowerFlowOptions(retry_with_other_methods=False, tolerance=1e-8, use_stored_guess=False)
    res_pf0 = gce.power_flow(grid, options=options_pf)

    # ------------------------------------------------------------------------------------------------------------------
    # 2. OPF
    # ------------------------------------------------------------------------------------------------------------------
    options_opf = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                              ips_tolerance=tol_ips,
                                              ips_iterations=300,
                                              ips_trust_radius=1.0,
                                              ips_init_with_pf=True,
                                              acopf_mode=gce.AcOpfMode.ACOPFstd,
                                              acopf_v0=res_pf0.voltage,
                                              acopf_S0=res_pf0.Sbus,
                                              acopf_Sg0=res_pf0.gen_p + 1j * res_pf0.gen_q,
                                              acopf_St_vsc0=res_pf0.St_vsc,
                                              acopf_If_vsc0=res_pf0.If_vsc,
                                              acopf_pf_converged=bool(res_pf0.converged))
    res = gce.nonlinear_opf(grid, opf_options=options_opf)

    # ------------------------------------------------------------------------------------------------------------------
    # 3. Power flow with the OPF results as controls
    # ------------------------------------------------------------------------------------------------------------------
    # Signed DC voltages: positive pole (Va = 0), negative pole (Va = pi). Bus order: Bus1 ... Bus8
    Vdc = res.Vm * np.cos(res.Va)

    g1.Vset = res.Vm[0]
    g8.Vset = res.Vm[7]

    vsc1.control1_val = Vdc[1]
    vsc2.control1_val = Vdc[3]
    vsc3.control1_val = res.vsc_Pf[2] * Sb
    vsc1.control2_val = res.vsc_Qt[0] * Sb
    vsc2.control2_val = res.vsc_Qt[1] * Sb
    vsc3.control2_val = res.vsc_Qt[2] * Sb
    if case["vsc4"] > 0:
        vsc4.control1_val = res.vsc_Pf[3] * Sb
        vsc4.control2_val = res.vsc_Qt[3] * Sb

    res_pf = gce.power_flow(grid, options=options_pf)

    # Maximum differences: generation and DC line powers (MW), voltages of all the buses (p.u.)
    diff_p = max(np.max(np.abs(res_pf.gen_p - res.Pg * Sb)), np.max(np.abs(res_pf.Sf.real - res.Sf.real * Sb)))
    diff_v = np.max(np.abs(res_pf.voltage - res.Vm * np.exp(1j * res.Va)))

    # ------------------------------------------------------------------------------------------------------------------
    # Results
    # ------------------------------------------------------------------------------------------------------------------
    # DC currents (kA), in absolute value: I = (Vf - Vt) / r
    I_pos = abs(Vdc[1] - Vdc[2]) / r * Ib
    I_neg = abs(Vdc[3] - Vdc[4]) / r_neg * Ib
    I_dmr = abs(Vdc[5] - Vdc[6]) / r * Ib

    Pg1 = res.Pg[0] * Sb
    Pg8 = res.Pg[1] * Sb

    rows.append({"I max (kA)": case["I_max"], "Case": case["name"],
                 "I + (kA)": I_pos, "I - (kA)": I_neg, "I DMR (kA)": I_dmr,
                 "g1 (MW)": Pg1, "g8 (MW)": Pg8,
                 "Objective (EUR/h)": Cost_g1 * Pg1 + Cost_g8 * Pg8,
                 "OPF conv.": bool(res.converged),
                 "PF = OPF": bool(res_pf.converged) and diff_p < tol_pf and diff_v < tol_v})


# ----------------------------------------------------------------------------------------------------------------------
# Table
# ----------------------------------------------------------------------------------------------------------------------
# I DMR is the unbalance current: the difference between the currents of the two poles returns through the DMR
# PF = OPF: the power flow run with the OPF results as controls gives the same generation, line powers and voltages
df = pd.DataFrame(rows)

print(f"\nBipolar grid, load of {P_load} MW")
print(df.to_string(index=False, float_format="%.2f"))
