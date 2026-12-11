"""
Bipolar OPF, unbalanced case (CaseStudy1_Bipolar with VSC_4 at half rating)
- Same grid and procedure as test_acdc_bipolar_opf_vs_pf.py, but VSC_4 (negative pole, receiving end) has half the
  rating of the other converters (500 MVA instead of 1000 MVA), so the bipole can not be operated balanced.
- Expected optimum: the cheap generator g1 still serves the whole load (positive pole 1000 MVA + negative pole 500 MVA
  is enough), so
    * g8 does not generate
    * VSC_4 is at its rating (It = rate / Sbase, the OPF converter current limit)
    * the positive pole carries more power than the negative pole: the difference returns through the DMR, so the DMR
      bus Bus7 has a non-zero voltage
- The OPF results are then used as the set points of the power flow controls, which must return the OPF operating
  point (as in the balanced test).
- The initialisation power flow sets VSC_4 at its rating (500 MW) and VSC_3 at the rest of the load (1000 MW). The OPF
  starts from the whole power flow operating point (voltages, generators and VSC flows): starting the VSCs at
  Pt = Qt = Ifp = 0 traps one pole at It = Pt = Qt = 0, where the curdef gradient vanishes.
"""

import math

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import ConverterControlType


def test_bipolar_opf_unbalanced_vsc_half_rating():
    """
    VSC_4 at half rating: the OPF serves the load from g1 with an unbalanced bipole, and the power flow with its
    controls set to the OPF results converges to the OPF operating point
    """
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
    vsc4_rate = vsc_rate / 2 #MVA, VSC_4 at half rating

    #Tolerances
    tol_v = 1e-6 #p.u.
    tol_p = 1e-4 #MW, MVAr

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
    grid.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=bus2, bus_to=bus3, r=r))
    grid.add_dc_line(gce.DcLine(name="dc_line_45", bus_from=bus4, bus_to=bus5, r=r))
    grid.add_dc_line(gce.DcLine(name="dc_line_0", bus_from=bus6, bus_to=bus7, r=r))

    #VSC (control modes of the paper case, used by the initialisation power flow; the OPF ignores them and the set
    #points are filled in after the OPF)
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
                   control1=ConverterControlType.Pdc, control1_val=P_load - vsc4_rate,
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc3)

    vsc4 = gce.VSC(name="VSC_4", bus_from=bus5, bus_to=bus8, bus_dc_n=bus7, rate=vsc4_rate,
                   alpha1=a, alpha2=b, alpha3=c,
                   control1=ConverterControlType.Pdc, control1_val=vsc4_rate,
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc4)

    #Power flow options
    options_pf = gce.PowerFlowOptions(retry_with_other_methods=False,
                                      tolerance=1e-8,
                                      use_stored_guess=False)

    #Initialisation power flow (gives the DC polarity to the OPF)
    res_pf0 = gce.power_flow(grid, options=options_pf)
    assert res_pf0.converged

    #OPF initialised with the power flow
    options_opf = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                              ips_tolerance=1e-8,
                                              ips_iterations=300,
                                              ips_trust_radius=1.0,
                                              ips_init_with_pf=True,
                                              acopf_mode=gce.AcOpfMode.ACOPFstd,
                                              acopf_v0=res_pf0.voltage,
                                              acopf_S0=res_pf0.Sbus,
                                              acopf_Sg0=res_pf0.gen_p + 1j * res_pf0.gen_q,
                                              acopf_St_vsc0=res_pf0.St_vsc,
                                              acopf_If_vsc0=res_pf0.If_vsc)
    res_opf = gce.nonlinear_opf(grid, opf_options=options_opf)
    assert res_opf.converged

    #OPF results (grid order)
    bus_names = [bus.name for bus in grid.buses]
    gen_names = [gen.name for gen in grid.generators]
    vsc_names = [vsc.name for vsc in grid.vsc_devices]
    V_opf = res_opf.Vm * np.exp(1j * res_opf.Va)
    Vdc_opf = res_opf.Vm * np.cos(res_opf.Va) # signed DC voltage: Va = 0 positive pole, Va = pi negative pole

    #Unbalanced optimum
    assert abs(res_opf.Pg[gen_names.index("g8")] * Sb) < tol_p
    assert abs(res_opf.vsc_It[vsc_names.index("VSC_4")] - vsc4_rate / Sb) < tol_v
    assert res_opf.vsc_Pf[vsc_names.index("VSC_3")] > res_opf.vsc_Pf[vsc_names.index("VSC_4")] + 100 / Sb
    assert abs(Vdc_opf[bus_names.index("Bus7")]) > tol_v

    #Power flow controls = OPF results
    g1.Vset = res_opf.Vm[bus_names.index("Bus1")]
    g8.Vset = res_opf.Vm[bus_names.index("Bus8")]

    vsc1.control1_val = Vdc_opf[bus_names.index("Bus2")]
    vsc2.control1_val = Vdc_opf[bus_names.index("Bus4")]
    vsc3.control1_val = res_opf.vsc_Pf[vsc_names.index("VSC_3")] * Sb
    vsc4.control1_val = res_opf.vsc_Pf[vsc_names.index("VSC_4")] * Sb

    vsc1.control2_val = res_opf.vsc_Qt[vsc_names.index("VSC_1")] * Sb
    vsc2.control2_val = res_opf.vsc_Qt[vsc_names.index("VSC_2")] * Sb
    vsc3.control2_val = res_opf.vsc_Qt[vsc_names.index("VSC_3")] * Sb
    vsc4.control2_val = res_opf.vsc_Qt[vsc_names.index("VSC_4")] * Sb

    #Power flow
    res_pf = gce.power_flow(grid, options=options_pf)
    assert res_pf.converged

    #Bus voltages (complex: the angle carries the sign of the DC voltage, pi on the negative pole)
    assert np.max(np.abs(res_pf.voltage - V_opf)) < tol_v

    #Generators
    assert np.max(np.abs(res_pf.gen_p - res_opf.Pg * Sb)) < tol_p
    assert np.max(np.abs(res_pf.gen_q - res_opf.Qg * Sb)) < tol_p

    #VSC AC side power
    assert np.max(np.abs(res_pf.St_vsc.real - res_opf.vsc_Pt * Sb)) < tol_p
    assert np.max(np.abs(res_pf.St_vsc.imag - res_opf.vsc_Qt * Sb)) < tol_p

    #VSC DC side power (power flow Pdc control convention: Pfp + Pfn)
    assert np.max(np.abs(res_pf.Pfp_vsc + res_pf.Pfn_vsc - res_opf.vsc_Pf * Sb)) < tol_p
