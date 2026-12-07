"""
Bipolar OPF vs bipolar power flow (CaseStudy1_Bipolar)
- Runs the power flow of CaseStudy1_Bipolar (src/trunk/Paper_CaseStudies) and then the AC OPF with the bipolar
  formulation (NonlinearBipolarOPFProblem built and solved directly, without ac_opf_worker), imposing exactly the
  constraints that define the power flow operating point:
    * AC buses Bus1 and Bus8: Vm fixed to the generator set point (Vmin = Vmax = vset), slack angle 0
    * VSC control modes (Vm_dc, Pdc, Qac) imposed as equalities (acopf_fix_vsc_controls)
- Every other OPF limit is made non-binding, because the power flow does not enforce it and the operating point
  violates the default values (Vm of Bus3 / Bus5 > 1.1, g1 absorbs power, VSC_1 / VSC_2 rate of 30 MVA).
- With those constraints the feasible set is the power flow solution itself, so the OPF must return it whatever
  the generator costs are.
- Marked xfail until phase 4: the bipolar formulation does not support the negative pole / DMR yet (phases 1-3) and
  the fixed VSC controls option (acopf_fix_vsc_controls) does not exist yet. pytest still runs it: XFAIL while it
  fails, XPASS as soon as it passes (then remove the marker).
"""

import math

import numpy as np
import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ConverterControlType
from VeraGridEngine.Simulations.OPF.Formulations.acdc_bipolar_opf_formulation import NonlinearBipolarOPFProblem
from VeraGridEngine.Simulations.OPF.NumericalMethods.newton_raphson_ips_fx import interior_point_solver


@pytest.mark.xfail(reason="Bipolar OPF not implemented yet (phases 1-3) and acopf_fix_vsc_controls missing (phase 4)",
                   strict=False)
def test_bipolar_opf_reproduces_power_flow():
    """
    OPF with the power flow constraints imposed returns the power flow operating point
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

    #VSC Control Parameters
    Vdc = 1.1 #p.u.
    Pdc_vsc3 = -1000 #MW
    Pdc_vsc4 = -750 #MW

    #Non-binding OPF limits (not enforced by the power flow)
    Vmax_dc = 1.2 #p.u.
    P_limit = 9999 #MW
    vsc_rate = 9999 #MVA

    #Tolerances
    tol_v = 1e-6 #p.u.
    tol_p = 1e-4 #MW, MVAr

    grid = gce.MultiCircuit(name="Bipolar_system", Sbase=Sb)

    bus1 = gce.Bus(name="Bus1", Vnom=Ub, is_slack=True, vmin=1.0, vmax=1.0)
    grid.add_bus(bus1)

    #DC buses
    bus2 = gce.Bus(name="Bus2", Vnom=Ub, is_dc=True, vmax=Vmax_dc)
    grid.add_bus(bus2)

    bus3 = gce.Bus(name="Bus3", Vnom=Ub, is_dc=True, vmax=Vmax_dc)
    grid.add_bus(bus3)

    bus4 = gce.Bus(name="Bus4", Vnom=Ub, is_dc=True, vmax=Vmax_dc, Vm0=0.000000001, Va0=0.000000001)
    grid.add_bus(bus4)

    bus5 = gce.Bus(name="Bus5", Vnom=Ub, is_dc=True, vmax=Vmax_dc, Vm0=0.000000001, Va0=0.000000001)
    grid.add_bus(bus5)

    bus6 = gce.Bus(name="Bus6", Vnom=Ub, is_dc=True, is_grounded=True, Vm0=1.0, Va0=math.pi)
    grid.add_bus(bus6)

    bus7 = gce.Bus(name="Bus7", Vnom=Ub, is_dc=True, Vm0=1.0, Va0=math.pi)
    grid.add_bus(bus7)

    bus8 = gce.Bus(name="Bus8", Vnom=Ub, is_slack=True, vmin=1.0, vmax=1.0)
    grid.add_bus(bus8)

    #Generators
    grid.add_generator(bus1, gce.Generator(name='g1', vset=1.0, Pmin=-P_limit, Pmax=P_limit))
    grid.add_generator(bus8, gce.Generator(name='g8', vset=1.0, Pmin=-P_limit, Pmax=P_limit))

    #DC_lines
    grid.add_dc_line(gce.DcLine(name="dc_line_23", bus_from=bus2, bus_to=bus3, r=r))
    grid.add_dc_line(gce.DcLine(name="dc_line_45", bus_from=bus4, bus_to=bus5, r=r))
    grid.add_dc_line(gce.DcLine(name="dc_line_0", bus_from=bus6, bus_to=bus7, r=r))

    #VSC
    grid.add_vsc(gce.VSC(name="VSC_1", bus_to=bus1, bus_from=bus2, bus_dc_n=bus6, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Vm_dc, control1_val=Vdc,
                         control2=ConverterControlType.Qac, control2_val=0.0))

    grid.add_vsc(gce.VSC(name="VSC_2", bus_to=bus1, bus_from=bus4, bus_dc_n=bus6, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Vm_dc, control1_val=-Vdc,
                         control2=ConverterControlType.Qac, control2_val=0.0))

    grid.add_vsc(gce.VSC(name="VSC_3", bus_from=bus3, bus_to=bus8, bus_dc_n=bus7, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Pdc, control1_val=Pdc_vsc3,
                         control2=ConverterControlType.Qac, control2_val=0.0))

    grid.add_vsc(gce.VSC(name="VSC_4", bus_from=bus5, bus_to=bus8, bus_dc_n=bus7, rate=vsc_rate,
                         alpha1=a, alpha2=b, alpha3=c,
                         control1=ConverterControlType.Pdc, control1_val=Pdc_vsc4,
                         control2=ConverterControlType.Qac, control2_val=0.0))

    #Power flow
    options_pf = gce.PowerFlowOptions(retry_with_other_methods=False,
                                      tolerance=1e-8,
                                      use_stored_guess=False)
    res_pf = gce.power_flow(grid, options=options_pf)
    assert res_pf.converged

    #OPF with the power flow constraints
    #Phase 4: add acopf_fix_vsc_controls=True so the VSC control modes become equalities
    options_opf = gce.OptimalPowerFlowOptions(solver=gce.SolverType.NONLINEAR_OPF,
                                              ips_tolerance=1e-8,
                                              ips_iterations=300,
                                              ips_trust_radius=1.0,
                                              ips_init_with_pf=False,
                                              acopf_mode=gce.AcOpfMode.ACOPFstd)

    #Bipolar formulation built and solved directly (same interior point settings as ac_opf_worker with VSCs)
    nc = compile_numerical_circuit_at(grid, t_idx=None)
    island = nc.split_into_islands(ignore_single_node_islands=True, consider_hvdc_as_island_links=True)[0]
    problem = NonlinearBipolarOPFProblem(nc=island,
                                         options=options_opf,
                                         logger=Logger(),
                                         pf_init=options_opf.ips_init_with_pf,
                                         Sbus_pf=nc.bus_data.installed_power[island.bus_data.original_idx],
                                         voltage_pf=nc.bus_data.Vbus[island.bus_data.original_idx])
    ips = interior_point_solver(problem=problem,
                                max_iter=options_opf.ips_iterations,
                                tol=options_opf.ips_tolerance,
                                pf_init=False,
                                trust=options_opf.ips_trust_radius,
                                verbose=0,
                                step_control=False,
                                xi=0.995)
    res_opf = problem.get_solution(ips_results=ips, verbose=0)
    assert res_opf.converged

    #Bus voltages (complex: the angle carries the sign of the DC voltage, pi on the negative pole)
    V_opf = res_opf.Vm * np.exp(1j * res_opf.Va)
    assert np.max(np.abs(V_opf - res_pf.voltage[island.bus_data.original_idx])) < tol_v

    #Generators (no loads: the generator power is the bus injection of the power flow)
    gen_bus_idx = [0, 7] #Bus1, Bus8
    assert np.max(np.abs(res_opf.Pg * Sb - res_pf.Sbus.real[gen_bus_idx])) < tol_p
    assert np.max(np.abs(res_opf.Qg * Sb - res_pf.Sbus.imag[gen_bus_idx])) < tol_p

    #DC line flows
    assert np.max(np.abs(res_opf.Sf.real * Sb - res_pf.Sf.real[island.passive_branch_data.original_idx])) < tol_p
