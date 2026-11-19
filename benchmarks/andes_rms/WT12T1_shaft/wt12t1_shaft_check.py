from pathlib import Path
import math
import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from VeraGridEngine.Templates.Rms.renewable_controls.wt12t1_drive_train import build_wt12t1_drive_train_template
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory

block = build_wt12t1_drive_train_template(VarFactory(),'audit').block
parameters = {v.uid:float(c.value) for v,c in block.event_dict.items()}
variables = {v.name:v for v in block.state_vars + block.in_vars}
base = 2*math.pi*50
stiffness = 2*2*2/4*(2*math.pi*2)**2
initial = np.array([0.8*base/stiffness,1.0,1.0,0.0])
def rhs_vg(t: float, state: np.ndarray) -> np.ndarray:
    values = parameters.copy()
    for var, value in zip(block.state_vars, state):
        values[var.uid] = float(value)
    values[variables['ElectricalTorquePu_audit'].uid] = 0.8/state[2]
    values[variables['MechanicalTorquePu_audit'].uid] = 0.9/state[1]
    return np.array([eq.eval_uid(values) for eq in block.state_eqs],dtype=float)

def rhs_andes_reference(t: float, state: np.ndarray) -> np.ndarray:
    wt, wg, torque = state
    damp = wt-wg
    return np.array([(0.9/wt-torque-damp)/4,(torque+damp-0.8/wg)/4,stiffness*(wt-wg)])

times = np.linspace(0,2,2001)
vg = solve_ivp(rhs_vg,(0,2),initial,t_eval=times,rtol=1e-10,atol=1e-12)
ref = solve_ivp(rhs_andes_reference,(0,2),np.array([1.0,1.0,0.8]),t_eval=times,rtol=1e-10,atol=1e-12)
if not vg.success or not ref.success:
    raise RuntimeError('integration failed')
actual = np.vstack((vg.y[1],vg.y[2],vg.y[0]*stiffness/base))
differences = actual-ref.y
assert np.max(np.abs(differences)) < 1e-8
out = Path('/home/santi/Git/eRoots/VeraGrid/benchmarks/andes_rms/WT12T1_shaft')
pd.DataFrame({'time_s':times,'vg_turbine_speed':actual[0],'andes_equation_turbine_speed':ref.y[0],'vg_generator_speed':actual[1],'andes_equation_generator_speed':ref.y[1],'vg_shaft_torque':actual[2],'andes_equation_shaft_torque':ref.y[2]}).to_csv(out/'shaft_response.csv',index=False)
fig, axes = plt.subplots(3,1,figsize=(9,8),sharex=True)
for i, title in enumerate(('Turbine speed (pu)','Generator speed (pu)','Shaft torque (pu)')):
    axes[i].plot(times,actual[i],label='VeraGrid symbolic')
    axes[i].plot(times,ref.y[i],linestyle='--',label='ANDES equation reference')
    axes[i].set_ylabel(title)
    axes[i].grid(True)
axes[0].legend()
axes[-1].set_xlabel('Time (s)')
fig.tight_layout()
fig.savefig(out/'shaft_response.png',dpi=160)
plt.close(fig)
print('maximum difference',np.max(np.abs(differences)),'stiffness',stiffness)
