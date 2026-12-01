"""Run the existing two-bus JMarti demo with Explicit init and no events."""
from pathlib import Path
import sys
import json
import numpy as np
import plot_gfm_vsc_island as ex
sys.path.insert(0,str(ex.REPO_ROOT))
from trunk.dynamics_emt.support import jmarti_demo_support as demo


def main():
    grid,line,bus,load,fit=demo.build_demo_line_case_grid(demo.EmtLineTypes.J_Marti)
    grid.emt_events.clear()
    pf=demo.PowerFlowDriver3Ph(grid,demo.get_demo_pf_options())
    pf.run()
    options=ex.EmtOptions(time_step=5e-6,simulation_time=.06,tolerance=1e-8,
        solver_type=ex.EmtSolverTypes.Symbolic,
        initialization_method=ex.EmtInitializationMethod.Explicit,
        integration_method=ex.DynamicIntegrationMethod.DaeTrapezoidal,verbose=0)
    problem=ex.EmtProblemDae(grid=grid,options=options,pf_results=None,pf_results_3ph=pf.results,
        jmarti_models=None if fit is None else {line.idtag: fit})
    solver=ex.JitSymbolicSolver(problem=problem,t0=0,t_end=.06,h=5e-6,
        method=options.integration_method,verbose=False)
    time,states,derivatives,converged,*_=solver.simulate(boundary_updater=problem)
    voltage=states[:,problem.get_var_idx(bus.emt_model.external_mapping[demo.VarPowerFlowReferenceType.v_A])]
    current=states[:,problem.get_var_idx(load.emt_model.external_mapping[demo.VarPowerFlowReferenceType.i_A])]
    report={'grid':'existing two-bus JMarti demo','initialization':'Explicit','events':len(grid.emt_events),
        'converged':bool(converged),'finite':bool(np.isfinite(states).all()),'final_time_s':float(time[-1]),
        'voltage_last_two_cycles_max_difference_pu':float(np.max(abs(voltage[-4000:]-voltage[-8000:-4000]))),
        'current_last_two_cycles_max_difference_pu':float(np.max(abs(current[-4000:]-current[-8000:-4000])))}
    out=Path(__file__).parent/'results/jmarti_runtime_fixed';out.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(out/'existing_grid.npz',time=time,voltage=voltage,current=current)
    (out/'existing_grid.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
    if not (report['converged'] and report['finite'] and np.isclose(time[-1],.06)):
        raise RuntimeError('Existing grid simulation did not complete')

if __name__=='__main__':main()
