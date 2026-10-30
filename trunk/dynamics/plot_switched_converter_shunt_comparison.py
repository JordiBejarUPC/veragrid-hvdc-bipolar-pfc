"""Compare direct PWM startup with and without a 5 MVAr AC shunt capacitor."""
import argparse
from pathlib import Path
import numpy as np
from plot_switched_converter_created_voltages import run_case, plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duration-ms', type=float, default=1.0)
    parser.add_argument('--time-step-us', type=float, default=1.0)
    parser.add_argument('--cap-mvar', type=float, default=5.0)
    args = parser.parse_args()
    if min(args.duration_ms, args.time_step_us, args.cap_mvar) <= 0:
        parser.error('duration, timestep and capacitor rating must be positive')
    fig, axes = plt.subplots(4, 1, figsize=(12, 9), sharex=True)
    saved = {}
    for cap in (0.0, args.cap_mvar):
        t, data = run_case(cap, args.duration_ms, args.time_step_us)
        label = 'No shunt' if cap == 0 else f'{cap:g} MVAr capacitor'
        saved[f'time_{cap:g}'] = t
        for ax, name in zip(axes, ('v_A', 'v_dc', 'i_d', 'i_q')):
            ax.plot(t * 1000, data[name], label=label, lw=0.9)
            ax.set_ylabel(name + ' (pu)')
            ax.grid(alpha=0.3)
            saved[f'{name}_{cap:g}'] = data[name]
            print(f'{label}: {name}: initial={data[name][0]:.9g}, final={data[name][-1]:.9g}, range={np.ptp(data[name]):.9g}', flush=True)
    axes[0].legend()
    axes[-1].set_xlabel('Time (ms)')
    fig.suptitle(f'Direct PWM: 10 kHz, dt={args.time_step_us:g} µs, filter X=0.32 pu')
    fig.tight_layout()
    path = Path(__file__).with_suffix('.png')
    fig.savefig(path, dpi=160)
    np.savez(path.with_suffix('.npz'), **saved)
    print(f'plot={path}', flush=True)


if __name__ == '__main__':
    main()
