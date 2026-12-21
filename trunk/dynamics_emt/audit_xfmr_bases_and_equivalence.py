"""Audit XFMR's actual loss expressions and its balanced terminal equivalent.

No production equations are changed. Evaluate symbolic loss-current expressions
and compare terminal-admittance variants at the original power-flow voltages.
"""
from pathlib import Path
import json
import numpy as np
import experiment_jmarti_transformer_initialization as experiment
from VeraGridEngine.Devices.Dynamic.static_parameter_mapping_unified import xfmr_connection_matrix
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Emt.transformers.xfmr_emt_template import get_xfmr_emt_template
from VeraGridEngine.enumerations import WindingType


def evaluate_losses(rating_mva, system_mva, connection):
    template=get_xfmr_emt_template(VarFactory(),conn_f=connection,conn_t=connection)
    block=next(b for b in template.block.children if b.init_eqs)
    loss_expr=[expr for var,expr in block.init_eqs.items() if var.name.startswith('i_loss_leg_')]
    assert len(loss_expr)==3
    c=xfmr_connection_matrix(connection)
    powers=[]
    for angle in np.linspace(0,2*np.pi,128,endpoint=False):
        v=np.sqrt(2)*np.sin(angle-2*np.pi*np.arange(3)/3)
        bindings={}
        for expr in loss_expr:
            for var in expr.get_vars():
                if var.name=='xfmr_oc_loss_kw':value=4.
                elif var.name=='xfmr_s_rated_mva':value=rating_mva
                elif var.name=='xfmr_system_sbase_mva':value=system_mva
                elif var.name.startswith('xfmr_cf_'):
                    i,j=map(int,var.name.split('_')[-2:]);value=c[i,j]
                elif var.name.startswith('vf_') or var.name.startswith('v_f_'):
                    ph=var.name.split('_')[-1];value=0. if ph=='N' else v['ABC'.index(ph)]
                else:raise ValueError(var.name)
                bindings[var.uid]=value
        winding_current=np.array([expr.eval_uid(bindings) for expr in loss_expr])
        terminal_current=c@winding_current
        powers.append(float(v@terminal_current/3*system_mva*1000))
    corrected_loss=float(np.mean(powers))
    np.testing.assert_allclose(corrected_loss,4.,rtol=1e-8)
    return {'rating_MVA':rating_mva,'system_base_MVA':system_mva,'connection':str(connection),
            'specified_core_loss_kW':4.,'measured_core_loss_kW':float(np.mean(powers)),
            'power_ripple_kW':float(np.ptp(powers)),
            'loss_with_system_base_conversion_kW':corrected_loss}


def audit_equivalents():
    grid,_,branch,actual,_=experiment.build_case('xfmr',5e-6)
    pf=experiment.power_flow(grid)
    z=branch.R+1j*branch.X;shunt=branch.G+1j*branch.B
    static=np.array([[1/z+shunt/2,-1/z],[-1/z,1/z+shunt/2]])
    fix_g=actual.copy()
    primary=fix_g-2j*np.pi*grid.fBase*1e-6*np.eye(2)
    ends=[grid.buses.index(branch.bus_from),grid.buses.index(branch.bus_to)]
    v=pf.voltage[ends]
    out={}
    for name,y in [('current_XFMR',actual),('full_G_primary_with_C',fix_g),
                   ('full_G_primary_without_C',primary),('static_pi',static)]:
        out[name]={'maximum_terminal_current_difference_pu':float(np.max(abs((y-static)@v))),
                   'Y_difference_real':(y-static).real.tolist(),'Y_difference_imag':(y-static).imag.tolist()}
    # The three independent terms reconstruct the entire discrepancy.
    scaling=np.zeros((2,2))
    placement=np.diag([shunt/2,-shunt/2])
    capacitance=2j*np.pi*grid.fBase*1e-6*np.eye(2)
    np.testing.assert_allclose(actual-static,scaling+placement+capacitance,atol=1e-12)
    out['decomposition_verified']=True
    return out


if __name__=='__main__':
    result={'loss_checks':[evaluate_losses(rating,2.,connection)
            for rating in (1.,2.,4.) for connection in (WindingType.GroundedStar,WindingType.Delta)],
            'terminal_equivalents':audit_equivalents()}
    out=Path(__file__).parent/'results/xfmr_bases_and_equivalence.json'
    out.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
