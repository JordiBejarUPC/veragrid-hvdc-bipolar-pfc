"""Plot a saved 20 ms direct-PWM run with time-weighted carrier means."""
from pathlib import Path
import argparse
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

base = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--duration-ms', type=float, default=20.)
parser.add_argument('--trapezoidal', action='store_true')
args = parser.parse_args()
suffix = '_trap_restart' if args.trapezoidal else ''
stem = f'switched_converter_aligned_{args.duration_ms:g}ms_1us{suffix}'
p = np.load(base / f'startup_phase_-90_{args.duration_ms:g}ms_1us_x0.32{suffix}.npz')
t, y, x0 = p['t'], p['y'], p['x0']
indices = dict(zip(p['names'], p['indices']))
period = 1e-4
edges = np.arange(round(args.duration_ms * 10) + 1) * period
centers = (edges[:-1] + edges[1:]) / 2
fig, axs = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
summary = {}
for ax, name in zip(axs, ['i_q', 'i_d', 'v_dc']):
    values = y[:, indices[name]]
    initial = float(x0[indices[name]])
    means = []
    for left, right in zip(edges[:-1], edges[1:]):
        inside = (t > left) & (t < right)
        tx = np.r_[left, t[inside], right]
        vx = np.r_[np.interp(left, t, values), values[inside], np.interp(right, t, values)]
        means.append(np.trapezoid(vx, tx) / period)
    means = np.array(means)
    ax.plot(t * 1000, values, color='#91c6eb', lw=.6, label='Instantaneous')
    ax.plot(centers * 1000, means, color='#0075ae', lw=2, label='Carrier-cycle mean')
    ax.axhline(initial, color='black', ls='--', lw=1, label='Initial operating point')
    ax.set_ylabel(f'{name} [pu]')
    ax.grid(alpha=.25)
    summary[name] = dict(initial=initial, final_cycle_mean=float(means[-1]),
                         max_mean_deviation=float(np.max(abs(means-initial))),
                         first_cycle_mean=float(means[0]),
                         last_5ms_mean=float(np.mean(means[-50:])),
                         electrical_cycle_means=[float(np.mean(means[k:k+200])) for k in range(0, len(means), 200)],
                         last_5ms_cycle_mean_range=[float(min(means[-50:])), float(max(means[-50:]))])
axs[0].legend(loc='upper right', ncol=3)
axs[-1].set_xlabel('Time [ms]')
method = 'trapezoidal with event restart' if args.trapezoidal else 'backward Euler'
fig.suptitle(f'Corrected direct-PWM startup: {args.duration_ms:g} ms\n10 kHz PWM · 1 µs {method} · filter X = 0.32 pu')
fig.tight_layout()
fig.savefig(base / f'{stem}.png', dpi=170)
(base / f'{stem}_summary.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
