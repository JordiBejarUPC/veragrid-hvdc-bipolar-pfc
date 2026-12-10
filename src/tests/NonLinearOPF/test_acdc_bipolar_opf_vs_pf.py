"""
Bipolar OPF -> bipolar power flow (CaseStudy1_Bipolar)
- Solves the AC OPF of the CaseStudy1_Bipolar system (src/trunk/Paper_CaseStudies) with the bipolar formulation
  (NonlinearBipolarOPFProblem built and solved directly, without ac_opf_worker), initialised with a power flow that
  sets the DC polarity (Va = 0 positive pole, Va = pi negative pole).
- The OPF results are then used as the set points of the power flow controls:
    * Bus1 and Bus8 (slack): generator vset = OPF Vm
    * VSC_1 / VSC_2: Vm_dc = signed OPF DC voltage of their pole bus, Qac = OPF Qt
    * VSC_3 / VSC_4: Pdc = OPF DC power (Pfp + Pfn, the power flow Pdc convention), Qac = OPF Qt
- The power flow is more restrictive than the OPF (the operating point is fully defined by the controls), so the OPF
  solution must be a power flow solution: the power flow converges and returns the OPF operating point.
- Same grid as the paper case, plus a load at Bus8 and different generator costs so that power flows through the DC
  link. No auxiliary AC lines: Bus1 and Bus8 are only connected through VSCs.
"""

import math

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ConverterControlType
from VeraGridEngine.Simulations.OPF.Formulations.acdc_bipolar_opf_formulation import NonlinearBipolarOPFProblem
from VeraGridEngine.Simulations.OPF.NumericalMethods.newton_raphson_ips_fx import interior_point_solver


def test_bipolar_opf_solution_is_a_power_flow_solution():
    """
    The power flow with its controls set to the OPF results converges to the OPF operating point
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
                   control1=ConverterControlType.Pdc, control1_val=P_load / 2,
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc3)

    vsc4 = gce.VSC(name="VSC_4", bus_from=bus5, bus_to=bus8, bus_dc_n=bus7, rate=vsc_rate,
                   alpha1=a, alpha2=b, alpha3=c,
                   control1=ConverterControlType.Pdc, control1_val=P_load / 2,
                   control2=ConverterControlType.Qac, control2_val=0.0)
    grid.add_vsc(vsc4)

    #Power flow options
    options_pf = gce.PowerFlowOptions(retry_with_other_methods=False,
                                      tolerance=1e-8,
                                      use_stored_guess=False)

    #Initialisation power flow (gives the DC polarity to the OPF)
    res_pf0 = gce.power_flow(grid, options=options_pf)
    assert res_pf0.converged

    #OPF (bipolar formulation built and solved directly, same interior point settings as ac_opf_worker with VSCs and
    #a converged power flow seed). Grounded buses are considered, as in the power flow
    options_opf = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                              ips_tolerance=1e-8,
                                              ips_iterations=300,
                                              ips_trust_radius=1.0,
                                              ips_init_with_pf=True,
                                              acopf_mode=gce.AcOpfMode.ACOPFstd)
    nc = compile_numerical_circuit_at(grid, t_idx=None, consider_grounded_buses=True)
    island = nc.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)[0]
    problem = NonlinearBipolarOPFProblem(nc=island,
                                         options=options_opf,
                                         logger=Logger(),
                                         pf_init=options_opf.ips_init_with_pf,
                                         Sbus_pf=res_pf0.Sbus[island.bus_data.original_idx],
                                         voltage_pf=res_pf0.voltage[island.bus_data.original_idx])
    ips = interior_point_solver(problem=problem,
                                max_iter=options_opf.ips_iterations,
                                tol=options_opf.ips_tolerance,
                                pf_init=True,
                                trust=options_opf.ips_trust_radius,
                                verbose=0,
                                step_control=False,
                                xi=0.995)
    res_opf = problem.get_solution(ips_results=ips, verbose=0)
    assert res_opf.converged

    #OPF results in grid order (the island holds every bus, generator and VSC of this grid)
    bus_names = list(island.bus_data.names)
    gen_names = list(island.generator_data.names)
    vsc_names = list(island.vsc_data.names)
    V_opf = res_opf.Vm * np.exp(1j * res_opf.Va)
    Vdc_opf = res_opf.Vm * np.cos(res_opf.Va) # signed DC voltage: Va = 0 positive pole, Va = pi negative pole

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
    pf_bus_names = [bus.name for bus in grid.buses]
    V_pf = res_pf.voltage[[pf_bus_names.index(name) for name in bus_names]]
    assert np.max(np.abs(V_pf - V_opf)) < tol_v

    #Generators
    pf_gen_names = [gen.name for gen in grid.generators]
    gen_idx = [pf_gen_names.index(name) for name in gen_names]
    assert np.max(np.abs(res_pf.gen_p[gen_idx] - res_opf.Pg * Sb)) < tol_p
    assert np.max(np.abs(res_pf.gen_q[gen_idx] - res_opf.Qg * Sb)) < tol_p

    #VSC AC side power
    pf_vsc_names = [vsc.name for vsc in grid.vsc_devices]
    vsc_idx = [pf_vsc_names.index(name) for name in vsc_names]
    assert np.max(np.abs(res_pf.St_vsc[vsc_idx].real - res_opf.vsc_Pt * Sb)) < tol_p
    assert np.max(np.abs(res_pf.St_vsc[vsc_idx].imag - res_opf.vsc_Qt * Sb)) < tol_p

    #VSC DC side power (power flow Pdc control convention: Pfp + Pfn)
    assert np.max(np.abs(res_pf.Pfp_vsc[vsc_idx] + res_pf.Pfn_vsc[vsc_idx] - res_opf.vsc_Pf * Sb)) < tol_p
