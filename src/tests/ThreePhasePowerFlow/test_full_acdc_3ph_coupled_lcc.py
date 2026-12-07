"""Mixed three-phase AC/DC LCC Newton equations."""

import numpy as np
import pytest
from scipy.sparse.linalg import spsolve
import VeraGridEngine.api as gce
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Devices.Branches.lcc import LCC
from VeraGridEngine.enumerations import LccControlType, LccOperatingMode, LccPole
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.PowerFlow3ph.Formulations.pf_full_acdc_3ph import (
    CoupledLccAcDc3Ph, CoupledVscAcDc3Ph, DcCurrentBalance3Ph, PfFullAcDc3Ph, expand3ph, expandVoltage3ph,
    compile_coupled_acdc_3ph, solve_coupled_acdc_3ph)


@pytest.mark.parametrize("pole", [LccPole.Positive, LccPole.Negative])
@pytest.mark.parametrize("unbalanced", [False, True])
def test_two_station_lcc_link(pole: LccPole, unbalanced: bool) -> None:
    """Solve bridge and control equations with either pole and match balanced PF.

    :param pole: DC pole polarity.
    :param unbalanced: Add unequal phase loads at the inverter AC bus.
    """
    grid: gce.MultiCircuit = gce.MultiCircuit(Sbase=100.0)
    ac1: gce.Bus = grid.add_bus(gce.Bus(name="AC1", Vnom=200.0, is_slack=True))
    ac2: gce.Bus = grid.add_bus(gce.Bus(name="AC2", Vnom=200.0))
    dc1: gce.Bus = grid.add_bus(gce.Bus(name="DC1", Vnom=500.0, is_dc=True))
    dc2: gce.Bus = grid.add_bus(gce.Bus(name="DC2", Vnom=500.0, is_dc=True))
    grid.add_line(gce.Line(bus_from=ac1, bus_to=ac2, r=0.001, x=0.01))
    if unbalanced:
        grid.add_load(ac2, gce.Load(P=18.0, Q=6.0, P1=10.0, P2=5.0, P3=3.0,
                                     Q1=3.0, Q2=2.0, Q3=1.0))
    else:
        pass
    grid.add_dc_line(gce.DcLine(bus_from=dc1, bus_to=dc2, r=0.018))
    grid.add_lcc(LCC(bus_from=dc1, bus_to=ac1, pole=pole, commutation_reactance=12.0,
                     lcc_control=LccControlType.DcPower, control_setpoint=200.0))
    grid.add_lcc(LCC(bus_from=dc2, bus_to=ac2, pole=pole, commutation_reactance=12.0,
                     operating_mode=LccOperatingMode.Inverter, lcc_control=LccControlType.DcVoltage,
                     control_setpoint=500.0 if pole == LccPole.Positive else -500.0))
    options: gce.PowerFlowOptions = gce.PowerFlowOptions(tolerance=1e-9, control_q=False,
                                                         retry_with_other_methods=False, max_iter=100)
    positive: gce.PowerFlowResults = gce.power_flow(grid, options)
    assert positive.converged
    nc: NumericalCircuit = compile_numerical_circuit_at(grid, fill_three_phase=True)
    ac_nc: NumericalCircuit = nc.get_island(np.array([0, 1]), logger=Logger())
    qmax, qmin = ac_nc.get_reactive_power_limits()
    ac: PfFullAcDc3Ph = PfFullAcDc3Ph(V0=expandVoltage3ph(ac_nc.bus_data.Vbus),
        S0=expand3ph(ac_nc.get_power_injections_pu()), Qmin=qmin, Qmax=qmax, nc=ac_nc,
        options=options, logger=Logger(), converter_buses=np.array([0, 1]))
    dc: DcCurrentBalance3Ph = DcCurrentBalance3Ph(nc)
    sign: float = 1.0 if pole == LccPole.Positive else -1.0
    base: CoupledVscAcDc3Ph = CoupledVscAcDc3Ph(
        ac=ac, dc=dc, ac_buses=np.array([0, 1]), dc_free=np.array([0, 1]),
        voltage_dc=np.full(2, sign), power_dc=np.zeros(2), current_dc=np.zeros(2),
        reactive_ac=np.array([0.6, 0.6]), loss_constant=np.zeros(2), loss_linear=np.zeros(2),
        loss_quadratic=np.zeros(2), voltage_control=np.zeros(2, dtype=bool), control_target=np.zeros(2),
        converter_current=sign * np.array([-2.0, 2.0]), active_ac=np.array([2.0, -2.0]))
    coupled: CoupledLccAcDc3Ph = CoupledLccAcDc3Ph(base, nc)
    x: np.ndarray = coupled.var2x()
    analytic: np.ndarray = coupled.jacobian(x).toarray()
    finite: np.ndarray = np.empty_like(analytic)
    for column in range(len(x)):
        dx: np.ndarray = np.zeros_like(x)
        dx[column] = 1e-6
        finite[:, column] = (coupled.update(x + dx) - coupled.update(x - dx)) / 2e-6
    np.testing.assert_allclose(analytic, finite, atol=2e-6)
    for iteration in range(25):
        residual: np.ndarray = coupled.update(x)
        if np.max(np.abs(residual)) < 1e-9:
            break
        else:
            x -= spsolve(coupled.jacobian(x), residual)
    assert np.max(np.abs(coupled.update(x))) < 1e-8
    if not unbalanced:
        np.testing.assert_allclose(base.voltage_dc, positive.voltage[dc.bus_indices].real, atol=2e-7)
        np.testing.assert_allclose(base.active_ac, positive.St_vsc.real / nc.Sbase, atol=2e-7)
        np.testing.assert_allclose(base.reactive_ac, positive.St_vsc.imag / nc.Sbase, atol=2e-7)
    else:
        phases: np.ndarray = ac.bus_lookup[4 + np.arange(1, 4)]
        assert abs(abs(ac.V[phases[0]]) - abs(ac.V[phases[1]])) > 1e-5


@pytest.mark.parametrize("pole", [LccPole.Positive, LccPole.Negative])
def test_compile_lcc_link(pole: LccPole) -> None:
    """Compile a two-station LCC link and solve from its flat start.

    :param pole: DC pole polarity.
    """
    grid: gce.MultiCircuit = gce.MultiCircuit(Sbase=100.0)
    ac1: gce.Bus = grid.add_bus(gce.Bus(name="AC1", Vnom=200.0, is_slack=True))
    ac2: gce.Bus = grid.add_bus(gce.Bus(name="AC2", Vnom=200.0))
    dc1: gce.Bus = grid.add_bus(gce.Bus(name="DC1", Vnom=500.0, is_dc=True))
    dc2: gce.Bus = grid.add_bus(gce.Bus(name="DC2", Vnom=500.0, is_dc=True))
    grid.add_line(gce.Line(bus_from=ac1, bus_to=ac2, r=0.001, x=0.01))
    grid.add_dc_line(gce.DcLine(bus_from=dc1, bus_to=dc2, r=0.018))
    grid.add_lcc(LCC(bus_from=dc1, bus_to=ac1, pole=pole, commutation_reactance=12.0,
                     lcc_control=LccControlType.DcPower, control_setpoint=200.0))
    grid.add_lcc(LCC(bus_from=dc2, bus_to=ac2, pole=pole, commutation_reactance=12.0,
                     operating_mode=LccOperatingMode.Inverter, lcc_control=LccControlType.DcVoltage,
                     control_setpoint=500.0 if pole == LccPole.Positive else -500.0))
    options: gce.PowerFlowOptions = gce.PowerFlowOptions(tolerance=1e-9, control_q=False,
                                                         retry_with_other_methods=False, max_iter=100)
    expected: gce.PowerFlowResults = gce.power_flow(grid, options)
    assert expected.converged
    nc: NumericalCircuit = compile_numerical_circuit_at(grid, fill_three_phase=True)
    coupled = compile_coupled_acdc_3ph(nc, options, Logger())
    assert isinstance(coupled, CoupledLccAcDc3Ph)
    converged, error, iterations = solve_coupled_acdc_3ph(coupled, options, Logger())
    assert converged and error < 1e-9 and iterations > 0
    np.testing.assert_allclose(coupled.base.voltage_dc, expected.voltage[coupled.base.dc.bus_indices].real, atol=2e-7)
    np.testing.assert_allclose(coupled.base.active_ac, expected.St_vsc.real / nc.Sbase, atol=2e-7)
    driver: gce.PowerFlowDriver3Ph = gce.PowerFlowDriver3Ph(grid, options)
    driver.run()
    assert driver.results.converged
    np.testing.assert_allclose(driver.results.voltage_dc[coupled.base.dc.bus_indices],
                               expected.voltage[coupled.base.dc.bus_indices].real, atol=2e-7)
    np.testing.assert_allclose(driver.results.St_vsc_A + driver.results.St_vsc_B + driver.results.St_vsc_C,
                               expected.St_vsc, atol=2e-5)
    assert np.all(np.isfinite(driver.results.lcc_firing_angle))

