from pathlib import Path
import numpy as np
import pandas as pd
p = Path('/home/santi/Git/eRoots/VeraGrid/benchmarks/andes_rms/NPCC140/event')
a = pd.read_csv(p/'ANDES/state_trajectory.csv')
v = pd.read_csv(p/'VeraGrid/algebraic_trajectory.csv')
f = str(Path(__file__).resolve().parent.parent / 'npcc.xlsx')
e = pd.read_excel(f,sheet_name='IEEEX1')
g = pd.read_excel(f,sheet_name='GENROU')
b = pd.read_excel(f,sheet_name='Bus')
bmap = {str(x):i+1 for i,x in enumerate(b['idx'])}
gb = {str(row['idx']):bmap[str(row['bus'])] for _,row in g.iterrows()}
rows = []
for i,row in e.iterrows():
    n = i+1
    bus = gb[str(row['syn'])]
    for an,vn in [(f'LS_y IEEEX1 {n}',f'Vm{bus}'),(f'LL_x IEEEX1 {n}',f'vi{n}')]:
        d = v[vn].to_numpy()-a[an].to_numpy()
        rows.append((an,vn,float(np.max(np.abs(d))),float(np.sqrt(np.mean(d*d)))))
df = pd.DataFrame(rows,columns=['andes_variable','veragrid_variable','max_abs_error','rmse'])
df.to_csv(p/'algebraic_cross_mapping_metrics.csv',index=False)
print(df.groupby(df.andes_variable.str.replace(r' \d+$','',regex=True)).max(numeric_only=True))
print(df.sort_values('max_abs_error',ascending=False).head(4).to_string(index=False))
