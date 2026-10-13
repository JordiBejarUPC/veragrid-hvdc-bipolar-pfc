"""Compare the static transformer pi stamp with its coupled-winding mapping.

This isolates circuit equivalence at nominal frequency, independently of PF
convergence, EMT integration, and initialization. Unit tap, balanced case.
"""
from pathlib import Path
import json
import numpy as np
import plot_gfm_vsc_island  # Set up the repository source path.
from VeraGridEngine.Devices.Dynamic.static_parameter_mapping_unified import compute_transformer_equivalent_circuit_values


def audit():
    r, x, frequency = .01, .1, 50.0
    omega = 2*np.pi*frequency
    reports = []
    for label,g,b in [('series only',0.,0.),('core loss only',.002,0.),
                      ('magnetizing only',0.,-.02),('both',.002,-.02)]:
        ys=1/(r+1j*x)
        target=np.array([[ys+(g+1j*b)/2,-ys],[-ys,ys+(g+1j*b)/2]])
        r1,r2,l1,l2,m,gcore=compute_transformer_equivalent_circuit_values(
            omega,r,x,g,b,1.,1.,1e-12)
        # Stable inversion, avoiding subtraction of two huge mutual terms.
        z1=r1+1j*omega*(l1-m)
        z2=r2+1j*omega*(l2-m)
        zm=1j*omega*m
        determinant=z1*z2+zm*(z1+z2)
        actual=np.array([[z2+zm,-zm],[-zm,z1+zm]])/determinant
        actual[0,0]+=gcore/2
        actual[1,1]+=gcore/2
        reports.append({'case':label,'maximum_Y_difference_pu':float(np.max(abs(actual-target))),
                        'Y_difference_real':(actual-target).real.tolist(),
                        'Y_difference_imag':(actual-target).imag.tolist()})
    # Even after moving G/2 to each end, an exact pi-to-winding conversion
    # generally requires real off-diagonal winding impedance.
    target_inductive=np.array([[ys-.01j,-ys],[-ys,ys-.01j]])
    required_z=np.linalg.inv(target_inductive)
    return {'R':r,'X':x,'frequency_hz':frequency,'cases':reports,
            'exact_winding_Z_after_symmetric_G_real':required_z.real.tolist(),
            'exact_winding_Z_after_symmetric_G_imag':required_z.imag.tolist()}

if __name__=='__main__':
    result=audit()
    out=Path(__file__).parent/'results/transformer_static_equivalence.json'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
