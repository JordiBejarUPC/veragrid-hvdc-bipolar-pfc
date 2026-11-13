"""Compare VSC event trajectories numerically at two time steps."""
import argparse
import json
from pathlib import Path

import numpy as np


def compare(coarse: Path, fine: Path, output: Path) -> dict:
    baseline = np.genfromtxt(coarse/'baseline.csv',delimiter=',',names=True,deletechars='')
    pulse = np.genfromtxt(coarse/'pulse.csv',delimiter=',',names=True,deletechars='')
    refined = np.genfromtxt(fine/'pulse.csv',delimiter=',',names=True,deletechars='')
    t = pulse['time_s']
    assert np.array_equal(t,baseline['time_s'])
    report = {'duration_s':float(t[-1]), 'coarse_step_s':.001,'fine_step_s':.0005,
              'source_fixture':'hvdc_vsc_v1_complete_static_dynamic.dgs','converter':'Slave_PWM_nl',
              'channels':{}}
    for name in ('Pac','Qac','Vdc','Vm'):
        scale = -100. if name in ('Pac','Qac') else 1.
        label = {'Pac':'AC injection (MW)','Qac':'Reactive injection (MVAr)',
                 'Vdc':'DC voltage (pu)','Vm':'AC voltage (pu)'}[name]
        b,p,f = baseline[name]*scale,pulse[name]*scale,refined[name]*scale
        aligned = np.interp(t,refined['time_s'],f)
        before,after = t <= .1,t > .1
        report['channels'][name] = {
            'unit':label, 'baseline_max_drift':float(np.max(np.abs(b-b[0]))),
            'pre_event_pair_max_difference':float(np.max(np.abs(p[before]-b[before]))),
            'peak_event_response':float(np.max(np.abs(p[after]-b[after]))),
            'final_pair_difference':float(p[-1]-b[-1]),
            'max_time_step_difference':float(np.max(np.abs(p-aligned))),
        }
    output.mkdir(parents=True,exist_ok=True)
    (output/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('coarse',type=Path)
    parser.add_argument('fine',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    print(json.dumps(compare(args.coarse,args.fine,args.output),indent=2))
