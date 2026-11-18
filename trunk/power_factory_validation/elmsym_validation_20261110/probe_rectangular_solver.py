"""Diagnostic only: compare dense rank-revealing corrections with runtime LSQR."""
import importlib.util
import json
from pathlib import Path
import numpy as np
import scipy.linalg
from VeraGridEngine.Simulations.Rms.numerical import back_euler_fx
import inspect

root=Path(__file__).parent
spec=importlib.util.spec_from_file_location('elmsym_probe',root/'validate_elmsym.py')
validation=importlib.util.module_from_spec(spec);spec.loader.exec_module(validation)
original=back_euler_fx.solve_rms_newton_correction
statistics={'calls':0,'ranks':[],'largest_linear_residual':0.,'largest_correction':0.,'first_corrections':[]}
def dense_correction(jacobian,residual,reference_column,**kwargs):
    if jacobian.shape[0]==jacobian.shape[1] or jacobian.shape[0]+1==jacobian.shape[1]:
        return original(jacobian,residual,reference_column,**kwargs)
    matrix=jacobian.toarray()
    scale=np.max(abs(matrix),axis=1);scale[scale<1e-14]=1.
    correction,_,rank,_=scipy.linalg.lstsq(matrix/scale[:,None],-residual/scale,cond=1e-14,lapack_driver='gelsd')
    statistics['calls']+=1
    statistics['largest_correction']=max(statistics['largest_correction'],float(np.max(abs(correction))))
    if statistics['calls']<=5:
        problem=inspect.currentframe().f_back.f_locals['self'].problem
        variables=[*problem._state_vars,*problem._algebraic_vars]
        i=int(np.argmax(abs(correction)))
        statistics['first_corrections'].append({'maximum':float(correction[i]),'variable':variables[i].name,'norm_rhs':float(np.max(abs(residual)))})
    if rank not in statistics['ranks']:statistics['ranks'].append(int(rank))
    statistics['largest_linear_residual']=max(statistics['largest_linear_residual'],float(np.max(abs(matrix@correction+residual))))
    return correction
back_euler_fx.solve_rms_newton_correction=dense_correction
out=root/'solver_diagnostic';out.mkdir(exist_ok=True)
result=validation.run(validation.DATA/'native_options_pf2024/nine_bus_avr_pss.dgs','mechanical_step',.001,out)
result['linear_diagnostic']=statistics
(out/'dense_correction.json').write_text(json.dumps(result,indent=2)+'\n')
print(result['passed'],result.get('error'),statistics)
