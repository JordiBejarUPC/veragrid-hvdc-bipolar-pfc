from pathlib import Path
import math
import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from VeraGridEngine.Templates.Rms.governors.tgov1 import build_tgov1_template
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory

b = build_tgov1_template(VarFactory()).block
variables = {v.name:v for v in b.state_vars + b.algebraic_vars + b.in_vars + list(b.event_dict)}
values = {v.uid:float(c.value) for v,c in b.event_dict.items()}
values[variables['OmegaPu_TGOV1'].uid] = 1.0
values[variables['SpeedErrorPu_TGOV1'].uid] = 0.0
values[variables['PRefPu_TGOV1'].uid] = 2.0
values[variables['Vmax_TGOV1'].uid] = 1.0
values[variables['T1_TGOV1'].uid] = 0.1
values[variables['ValveCommandPu_TGOV1'].uid] = 0.0
command_eq = next(e for e in b.algebraic_eqs if variables['ValveCommandPu_TGOV1'] in e.get_vars())
command = -float(command_eq.eval_uid(values))
values[variables['ValveCommandPu_TGOV1'].uid] = command
valve_eq = b.state_eqs[0]
def rhs(t: float, x: np.ndarray) -> np.ndarray:
    values[variables['ValvePu_TGOV1'].uid] = float(x[0])
    return np.array([valve_eq.eval_uid(values)], dtype=float)

times = np.linspace(0.0,0.5,501)
solution = solve_ivp(rhs,(0.0,0.5),np.array([0.5]),t_eval=times,rtol=1e-11,atol=1e-13)
if not solution.success:
    raise RuntimeError(solution.message)
initial_slope = rhs(0.0,np.array([0.5]))[0]
assert abs(initial_slope-5.0) < 1e-10
crossing = 0.1*math.log(1.5)
reference = np.minimum(2.0-1.5*np.exp(-times/0.1),1.0)
expected = 1.0-0.5*np.exp(-times/0.1)
assert np.max(np.abs(solution.y[0]-expected)) < 1e-9
out = Path('/home/santi/Git/eRoots/VeraGrid/benchmarks/andes_rms/TGOV1_limit')
pd.DataFrame({'time_s':times,'veragrid_valve':solution.y[0],'andes_equation_valve':reference}).to_csv(out/'valve_response.csv',index=False)
fig, ax = plt.subplots(figsize=(8,4.5))
ax.plot(times,solution.y[0],label='VeraGrid symbolic equation')
ax.plot(times,reference,label='ANDES equation reference',linestyle='--')
ax.axvline(crossing,color='gray',linestyle=':',label='reference reaches limit')
ax.set(xlabel='Time (s)',ylabel='Valve position (pu)',title='TGOV1 valve response to an over-limit command')
ax.legend()
fig.tight_layout()
fig.savefig(out/'valve_response.png',dpi=160)
plt.close(fig)
print('command',command,'initial derivative',initial_slope,'reference derivative',15.0,'crossing',crossing,'max difference',float(np.max(np.abs(reference-solution.y[0]))))
