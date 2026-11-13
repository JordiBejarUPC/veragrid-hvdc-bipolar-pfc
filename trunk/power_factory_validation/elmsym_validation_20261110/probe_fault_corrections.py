"""Record production Newton corrections without changing solver behavior."""
import importlib.util
import inspect
import json
from pathlib import Path
import numpy as np
from VeraGridEngine.Simulations.Rms.numerical import back_euler_fx
root=Path(__file__).parent
spec=importlib.util.spec_from_file_location('elmsym_fault_probe',root/'validate_elmsym.py')
validation=importlib.util.module_from_spec(spec);spec.loader.exec_module(validation)
original=back_euler_fx.solve_rms_newton_correction
statistics={'calls':0,'corrections_exceeding_global_cap':0,'largest_correction':None,'first_large':[]}
def record_correction(jacobian,residual,reference_column,**kwargs):
    delta=original(jacobian,residual,reference_column,**kwargs)
    statistics['calls']+=1
    maximum=float(np.max(abs(delta)))
    if maximum>1:
        statistics['corrections_exceeding_global_cap']+=1
        problem=inspect.currentframe().f_back.f_locals['self'].problem
        variables=[*problem._state_vars,*problem._algebraic_vars]
        i=int(np.argmax(abs(delta)))
        item={'maximum':maximum,'variable':variables[i].name,'rhs_norm':float(np.max(abs(residual)))}
        if len(statistics['first_large'])<5:statistics['first_large'].append(item)
        if statistics['largest_correction'] is None or maximum>statistics['largest_correction']['maximum']:
            statistics['largest_correction']=item
    return delta
back_euler_fx.solve_rms_newton_correction=record_correction
out=root/'fault_solver_probe';out.mkdir(exist_ok=True)
result=validation.run(validation.DATA/'native_options_pf2024/nine_bus_avr_pss.dgs','cleared_fault',.001,out)
result['correction_statistics']=statistics
(out/'corrections.json').write_text(json.dumps(result,indent=2)+'\n')
print(result['passed'],statistics)
