"""Independent frozen-operating-point PWM ripple estimate; no DAE solver used.

Use initial modulation and voltage gain, analytically integrate each rectangular
bridge pulse through the total series inductance, then apply the initial Park
transform. Neglect R, fundamental rotation and control/DC changes over one 100us
period. Compare existing BE results at two time steps, without fitting amplitude.
"""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FSW = 10000.
OMEGA = 2 * np.pi * 50
X_TOTAL = .4 + .1 + .32  # generator, transformer, converter; common 100 MVA base


def main():
    data = np.load(HERE / 'startup_phase_-90_0.5ms_1us_x0.32.npz')
    def initial(name):
        idx = np.flatnonzero(data['all_names'] == name)
        assert len(idx) == 1, name
        return float(data['x0'][idx[0]])
    m = np.array([initial('m_' + p) for p in 'abc'])
    gain = initial('k_v_conv_nom') * initial('v_dc')
    period = 1 / FSW
    rise = (1 + m) * period / 4
    fall = period - rise
    edges = np.sort(np.r_[0., rise, fall, period])
    theta = initial('theta_pll')
    angles = theta + np.array([0., -2*np.pi/3, 2*np.pi/3])
    park_q = -2/3 * np.cos(angles)
    park_d = 2/3 * np.sin(angles)
    average_v = gain * (m - m.mean())
    slopes = []
    for a,b in zip(edges[:-1], edges[1:]):
        mid = (a+b)/2
        gates = ((mid < rise) | (mid > fall)).astype(float)
        voltage = 2 * gain * (gates - gates.mean())
        slopes.append(OMEGA / X_TOTAL * (average_v - voltage))
    slopes = np.array(slopes)
    at_edges = np.vstack([np.zeros(3), np.cumsum(np.diff(edges)[:,None]*slopes, axis=0)])
    assert np.max(abs(at_edges[-1])) < 1e-14
    def predict(t):
        abc = np.array([np.interp(t, edges, at_edges[:,j]) for j in range(3)]).T
        return abc @ park_q, abc @ park_d
    fine = np.linspace(0, period, 10001)
    pq,pd = predict(fine)
    metrics = {'assumptions': 'Frozen initial modulation, DC voltage and Park angle; neglect resistance and fundamental/control evolution for one carrier period.',
               'total_series_X_pu':X_TOTAL, 'frequency_Hz':FSW,
               'analytic_iq_peak_to_peak_pu':float(np.ptp(at_edges@park_q)),
               'analytic_id_peak_to_peak_pu':float(np.ptp(at_edges@park_d)), 'simulations':[]}
    fig, axes = plt.subplots(2,1,figsize=(10,6),sharex=True)
    axes[0].plot(fine*1e6,pq,label='Independent pulse integral',color='black',lw=2)
    axes[1].plot(fine*1e6,pd,label='Independent pulse integral',color='black',lw=2)
    for step in [1.,.5]:
        d=np.load(HERE/f'startup_phase_-90_0.5ms_{step:g}us_x0.32.npz')
        ix=dict(zip(d['names'],d['indices']))
        mask=d['t'] <= period+1e-12
        t=d['t'][mask]
        q=d['y'][mask,ix['i_q']]
        delta_d=d['y'][mask,ix['i_d']]-d['x0'][ix['i_d']]
        expected_q,expected_d=predict(t)
        reference_ptp=np.ptp(expected_q)
        metrics['simulations'].append(dict(step_us=step,iq_peak_to_peak_pu=float(np.ptp(q)),
            analytic_iq_same_samples_peak_to_peak_pu=float(reference_ptp),
            iq_amplitude_error_percent=float(100*(np.ptp(q)/reference_ptp-1)),
            iq_waveform_rmse_pu=float(np.sqrt(np.mean((q-expected_q)**2))),
            id_peak_to_peak_pu=float(np.ptp(delta_d)),
            iq_time_mean_pu=float(np.trapezoid(q,t)/(t[-1]-t[0]))))
        axes[0].plot(t*1e6,q,'--',label=f'BE {step:g} µs')
        axes[1].plot(t*1e6,delta_d,'--',label=f'BE {step:g} µs')
    for ax in axes:
        ax.grid(alpha=.25); ax.legend()
    axes[0].set_ylabel('i_q [pu]')
    axes[1].set_ylabel('i_d − i_d(0) [pu]')
    axes[1].set_xlabel('Time [µs]')
    fig.suptitle('First PWM cycle: independent ripple amplitude validation\n10 kHz; X_total = 0.82 pu; no amplitude fitting')
    fig.tight_layout()
    fig.savefig(HERE/'switched_converter_ripple_amplitude_validation.png',dpi=180)
    (HERE/'switched_converter_ripple_amplitude_validation.json').write_text(json.dumps(metrics,indent=2))
    print(json.dumps(metrics,indent=2))

if __name__ == '__main__':
    main()
