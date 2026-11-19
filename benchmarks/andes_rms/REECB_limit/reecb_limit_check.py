from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory

block = build_reecb_template(VarFactory()).block
keys = {'ctrl.iqCmdPu_REECB','ctrl.add1.y_REECB','ctrl.IqMin.y_REECB'}
eq = next(e for e in block.algebraic_eqs if keys.issubset({v.name for v in e.get_vars()}))
variables = {v.name:v for v in eq.get_vars()}
values = {variables['ctrl.iqCmdPu_REECB'].uid:0.0, variables['ctrl.IqMin.y_REECB'].uid:0.8, variables['ctrl.add1.y_REECB'].uid:0.0}
requests = np.linspace(-1.2,1.2,1201)
outputs = np.empty_like(requests)
for i, request in enumerate(requests):
    values[variables['ctrl.add1.y_REECB'].uid] = float(request)
    outputs[i] = -float(eq.eval_uid(values))
reference = np.clip(requests,-0.8,0.8)
assert abs(outputs[600] + 0.8) < 1e-12
assert reference[600] == 0
out = Path('/home/santi/Git/eRoots/VeraGrid/benchmarks/andes_rms/REECB_limit')
pd.DataFrame({'reactive_request_pu':requests,'veragrid_reactive_command_pu':outputs,'andes_limiter_reference_pu':reference}).to_csv(out/'reactive_limit.csv',index=False)
fig, ax = plt.subplots(figsize=(8,4.5))
ax.plot(requests,outputs,label='VeraGrid generated equation')
ax.plot(requests,reference,linestyle='--',label='ANDES limiter equation')
ax.set(xlabel='Reactive request (pu)',ylabel='Reactive command (pu)',title='REECB reactive-current limiter with capability 0.8 pu')
ax.grid(True)
ax.legend()
fig.tight_layout()
fig.savefig(out/'reactive_limit.png',dpi=160)
plt.close(fig)
print('zero request', outputs[600], 'max difference', np.max(np.abs(outputs-reference)))
