from pathlib import Path
import shutil
import sys
import pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_state_trajectories, align_rotor_angle_reference, calculate_per_state_frame, calculate_error_metrics, validate_numerical_configuration, load_key_value_table
root = Path('/home/santi/Git/eRoots/VeraGrid')
source = root / 'benchmarks/dynamics_andes/RMS/WECC179/results'
target = root / 'benchmarks/andes_rms/WECC179/event'
target.mkdir(parents=True,exist_ok=True)
for engine in ('ANDES','VeraGrid'):
    shutil.copytree(source / engine / 'event',target / engine,dirs_exist_ok=True)
a = target / 'ANDES'
v = target / 'VeraGrid'
print('validation',validate_numerical_configuration(load_key_value_table(a/'metadata.csv'),load_key_value_table(v/'metadata.csv')))
t,x,y,labels,ua,uv = align_state_trajectories(pd.read_csv(a/'state_trajectory.csv'),pd.read_csv(v/'state_trajectory.csv'))
y, offset = align_rotor_angle_reference(labels,x,y)
metrics = calculate_per_state_frame(labels,t,x,y)
metrics.to_csv(target/'per_state_metrics.csv',index=False)
pd.DataFrame({'ANDES_unpaired':pd.Series(ua),'VeraGrid_unpaired':pd.Series(uv)}).to_csv(target/'unpaired_states.csv',index=False)
coverage = pd.DataFrame({'andes_variable': pd.read_csv(a/'state_trajectory.csv', nrows=0).columns[1:]})
coverage = coverage.merge(metrics[['state', 'max_abs_error', 'rmse']],
                          left_on='andes_variable', right_on='state', how='left', validate='one_to_one')
coverage['method'] = coverage['state'].notna().map({True: 'coupled state', False: 'unaccounted'})
coverage['veragrid_source'] = coverage['state'].fillna('')
coverage.drop(columns=['state']).to_csv(target/'comparison_coverage.csv', index=False)
assert len(coverage) == len(labels) + len(ua)
maxerr, meanerr, rmse, normalized = calculate_error_metrics(x,y)
(target/'summary.md').write_text(f'# WECC179 event comparison\n\nMatched states: {len(labels)}; unpaired ANDES / VeraGrid: {len(ua)} / {len(uv)}. Samples: {len(t)}.\n\nAngle offset: {offset:.12g} rad; maximum absolute error: {maxerr:.12g}; combined RMSE: {rmse:.12g}.\n')
with (target/'summary.md').open('a') as summary:
    summary.write('\nANDES reported time-step convergence failure at the end; its raw convergence flag is false despite a complete saved grid. This is not a clean benchmark pass. The counts above describe the initial matcher; see comparison_coverage.csv for subsequent mappings.\n')
ranked = metrics.sort_values('max_abs_error',ascending=False)['state'].head(4).tolist()
fig, axes = plt.subplots(len(ranked),2,figsize=(12,11),squeeze=False)
for row,label in enumerate(ranked):
    index = labels.index(label)
    axes[row,0].plot(t,x[:,index],label='ANDES')
    axes[row,0].plot(t,y[:,index],linestyle='--',label='VeraGrid')
    axes[row,0].set_title(label)
    axes[row,0].legend()
    axes[row,0].set_xlabel('Time (s)')
    axes[row,1].plot(t,y[:,index]-x[:,index])
    axes[row,1].set_title('VeraGrid − ANDES')
    axes[row,1].set_xlabel('Time (s)')
fig.tight_layout()
fig.savefig(target/'largest_state_errors.png',dpi=160)
plt.close(fig)
print('matched',len(labels),'unpaired',len(ua),len(uv),'max',maxerr,'rmse',rmse,'offset',offset)
print('unpaired names',ua[:25])
print(metrics.sort_values('max_abs_error',ascending=False).head(4).to_string(index=False))
