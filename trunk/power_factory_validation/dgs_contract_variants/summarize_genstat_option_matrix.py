"""Summarize native option provenance, startup and waveform errors separately."""
import argparse
import json
from pathlib import Path
import numpy as np
from compare_genstat_trajectories import read_trace

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
args = parser.parse_args()
root = args.directory
computed_directory = 'veragrid_fixed' if (root/'veragrid_fixed/comparison_0.001.json').exists() else 'veragrid'
manifest = json.loads((root/'native/trajectory_manifest.json').read_text())
computed = json.loads((root/computed_directory/'comparison_0.001.json').read_text())
by_label = {c['label']: c for c in computed['cases']}
rows = []
for native in manifest['cases']:
    row = by_label.get(native['label'], {})
    result = {'label': native['label'], 'options': native.get('options', {}),
              'native_complete': len(native['runs']) == 2 and all(r.get('simulation_code') == 0 for r in native['runs']),
              'veragrid_complete': len(row.get('runs', [])) == 2 and all(r.get('passed') for r in row['runs']),
              'error': row.get('error', native.get('error')), 'metrics': row.get('metrics', {})}
    if result['native_complete'] and result['veragrid_complete']:
        metrics = result['metrics']['mode_reference_pu']
        result['reference_initial_offset'] = metrics['initial_offset']
        native_traces = {run['mode']: read_trace(root/'native'/run['file']) for run in native['runs']}
        vg_traces = {run['mode']: read_trace(root/computed_directory/run['file']) for run in row['runs']}
        nstep = native_traces['disturbance']['mode_reference_pu'][-1] - native_traces['baseline']['mode_reference_pu'][-1]
        vstep = vg_traces['disturbance']['mode_reference_pu'][-1] - vg_traces['baseline']['mode_reference_pu'][-1]
        times = vg_traces['disturbance']['time_s']
        n_response = np.interp(times, native_traces['disturbance']['time_s'], native_traces['disturbance']['generator_q_mvar']) - np.interp(times, native_traces['baseline']['time_s'], native_traces['baseline']['generator_q_mvar'])
        v_response = vg_traces['disturbance']['generator_q_mvar'] - vg_traces['baseline']['generator_q_mvar']
        if abs(vstep) > 1e-12:
            normalized_error = v_response * nstep / vstep - n_response
            result['reference_step_diagnostic'] = {'native_increment': float(nstep), 'veragrid_increment': float(vstep),
                'normalized_q_final_error_mvar': float(normalized_error[-1]),
                'normalized_q_response_rmse_mvar': float(np.sqrt(np.mean(normalized_error[times > .1 + 1e-9]**2)))}

    rows.append(result)
# Compare the delay toggle within each tool, preserving the pre-fix run.
delay_checks = []
for mode in range(4):
    check = {'MODO_Q': mode}
    for tool, folder, source_manifest in [
        ('native', 'native', manifest),
        ('before', 'veragrid', json.loads((root/'veragrid/comparison_0.001.json').read_text())),
        ('fixed', computed_directory, computed),
    ]:
        traces = []
        for delay in [0, 1]:
            label = f'ppc_mode{mode}_source1_delay{delay}_vq1'
            case = next(c for c in source_manifest['cases'] if c['label'] == label)
            run = next((r for r in case['runs'] if r['mode'] == 'disturbance'), None)
            if run and run.get('file'):
                traces.append(read_trace(root/folder/run['file']))
        if len(traces) == 2:
            check[tool] = {key: float(np.max(abs(traces[0][key]-traces[1][key])))
                           for key in ['generator_p_mw', 'generator_q_mvar']}
    delay_checks.append(check)
(root/'delay_pair_checks.json').write_text(json.dumps(delay_checks, indent=2)+'\n')
(root/'coverage.json').write_text(json.dumps({'native_job_id': manifest['native_job_id'], 'cases': rows}, indent=2)+'\n')
lines = ['# Genstat / exported PPC option matrix', '',
         'Native reference: PowerFactory 2024, exact DGS exports. Numerical completion and waveform agreement are separate results.', '',
         '| Case | Native | VeraGrid | Q response RMSE (Mvar) | Q final difference (Mvar) |',
         '|---|---|---|---:|---:|']
for row in rows:
    metric = row['metrics'].get('generator_q_mvar', {})
    rmse = f"{metric['response_rmse']:.6g}" if metric else '—'
    final = f"{metric['veragrid_final']-metric['native_final']:.6g}" if metric else '—'
    lines.append(f"| {row['label']} | {'complete' if row['native_complete'] else 'failed'} | {'complete' if row['veragrid_complete'] else 'failed'} | {rmse} | {final} |")
lines += ['', '## Reference-step diagnostic', '', 'Both tools receive the same absolute final reference. Different initial operating points therefore produce different increments. The JSON also reports gain-normalized response errors as a separate diagnostic; it does not replace the raw comparison.', '', '## Cases requiring investigation', '']
for row in rows:
    if row['error']:
        lines.append(f"- `{row['label']}`: {row['error']}")
(root/'RESULTS.md').write_text('\n'.join(lines)+'\n')