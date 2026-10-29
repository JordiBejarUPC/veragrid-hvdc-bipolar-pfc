import numpy as np
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.PowerFlow3ph.Formulations.pf_basic_formulation_3ph import (PfBasicFormulation3Ph,
    PowerFlowOptions, expand3ph, expandVoltage3ph)
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from tests.ThreePhasePowerFlow.test_3ph_pf_driver import ieee_13_bus_feeder_driver


def test_3ph_jacobian():
    """
    Test to check equivalence of the 3-phase analytic Jacobian VS the Autodiff one
    :return:
    """
    grid = ieee_13_bus_feeder_driver()
    nc = compile_numerical_circuit_at(circuit=grid, t_idx=None, fill_three_phase=True)

    V0: np.ndarray = expandVoltage3ph(nc.bus_data.Vbus)
    rng: np.random.Generator = np.random.default_rng(17)
    # Exercise the derivatives away from the balanced flat start; zero neutral voltages stay zero.
    V0 *= (1.0 + rng.uniform(-0.02, 0.02, V0.size)) * np.exp(1j * rng.uniform(-0.02, 0.02, V0.size))
    S0 = expand3ph(nc.get_power_injections_pu())
    Qmax, Qmin = nc.get_reactive_power_limits()
    # Qmax = expand3ph(Qmax)
    # Qmin = expand3ph(Qmin)

    options = PowerFlowOptions()
    logger = Logger()

    problem = PfBasicFormulation3Ph(
        V0=V0,
        S0=S0,
        Qmin=Qmin,
        Qmax=Qmax,
        nc=nc,
        options=options,
        logger=logger
    )
    # x = problem.var2x()
    # error, converged, _, f = problem.update(x, update_controls=False)

    J_autodiff = problem.Jacobian(autodiff=True)
    J_analytic = problem.Jacobian(autodiff=False)

    # J_autodiff2 = np.nan_to_num(J_autodiff.toarray())
    J_autodiff2 = J_autodiff.toarray()
    J_analytic2 = J_analytic.toarray()

    # The reference uses a one-sided 1e-8 step, so near-zero entries carry roundoff.
    assert np.allclose(J_autodiff2, J_analytic2, atol=1e-7)
