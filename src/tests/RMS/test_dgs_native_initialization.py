"""Native AVR projection and rectangular Newton correction accuracy."""
from pathlib import Path
import numpy as np
import scipy.sparse as sp
from VeraGridEngine.Simulations.Rms.initialization_rms import solve_rms_newton_correction


def test_rectangular_correction_retains_small_constraints_and_minimum_norm():
    matrix=sp.csc_matrix([[1e-8,0.,0.,0.],[0.,1.,1.,0.],[0.,0.,0.,1e8]])
    residual=-np.array([1e-8,2.,3e8])
    correction=solve_rms_newton_correction(matrix,residual,reference_column=None)
    np.testing.assert_allclose(correction,[1.,1.,1.,3.],rtol=1e-10,atol=1e-10)


def test_native_avr_initialization_projection_converges():
    import importlib.util
    root=Path(__file__).resolve().parents[3]
    spec=importlib.util.spec_from_file_location('native_avr_probe',root/'trunk/power_factory_validation/dgs_contract_variants/check_avr_runtime.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    result=module.check(root/'src/tests/data/grids/DGS/native_options_pf2024/nine_bus_avr_pss.dgs',run_step=True)
    assert result['load_flow_converged'] and result['initial_finite']
    assert result['projection_converged'],result['largest_residuals']
    assert result['projection_residual']<1e-6

    assert result['first_step']=={'initialized':True,'converged':True,'finite':True,'samples':2}
