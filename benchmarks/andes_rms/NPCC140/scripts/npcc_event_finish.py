from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
p = Path('/home/santi/Git/eRoots/VeraGrid/benchmarks/andes_rms/NPCC140/event')
a = pd.read_csv(p/'ANDES/state_trajectory.csv')
v = pd.read_csv(p/'VeraGrid/algebraic_trajectory.csv')
m = pd.read_csv(p/'algebraic_cross_mapping_metrics.csv')
fig, axes = plt.subplots(4,2,figsize=(12,11),squeeze=False)
for i,(_,row) in enumerate(m.sort_values('max_abs_error',ascending=False).head(4).iterrows()):
    x = a[row['andes_variable']].to_numpy()
    y = v[row['veragrid_variable']].to_numpy()
    axes[i,0].plot(a['time_s'],x,label='ANDES')
    axes[i,0].plot(a['time_s'],y,linestyle='--',label='VeraGrid')
    axes[i,0].set_title(str(row['andes_variable'])+' ↔ '+str(row['veragrid_variable']))
    axes[i,0].legend()
    axes[i,0].set_xlabel('Time (s)')
    axes[i,1].plot(a['time_s'],y-x)
    axes[i,1].set_title('VeraGrid − ANDES')
    axes[i,1].set_xlabel('Time (s)')
fig.tight_layout()
fig.savefig(p/'algebraic_cross_mapping.png',dpi=160)
plt.close(fig)
d = pd.read_csv(p/'per_state_metrics.csv')
rows = [(r['state'],'coupled state','same benchmark label',r['max_abs_error'],r['rmse']) for _,r in d.iterrows()]
rows.extend((r['andes_variable'],'saved algebraic',r['veragrid_variable'],r['max_abs_error'],r['rmse']) for _,r in m.iterrows())
c = pd.DataFrame(rows,columns=['andes_variable','method','veragrid_source','max_abs_error','rmse'])
assert not c['andes_variable'].duplicated().any()
assert set(c.andes_variable)==set(a.columns[1:])
c.sort_values('andes_variable').to_csv(p/'comparison_coverage.csv',index=False)
print('accounted',len(c),'unaccounted',len(set(a.columns[1:])-set(c.andes_variable)))
