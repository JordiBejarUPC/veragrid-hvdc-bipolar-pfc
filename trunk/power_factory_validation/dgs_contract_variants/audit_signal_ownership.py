"""Audit held-versus-solved signal ownership across native DGS fixtures.

The legacy pass replays the former meter promotion helper on the current import
graph, sampling conflicts immediately before final ownership cleanup. It is a
structural exposure audit, not a replay of an entire historical code revision.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import traceback

from VeraGridEngine.IO.dgs import dgs_rms_measurement_binding as binding
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Var


def conflicts(model):
    blocks=model.get_all_blocks(); producers={}
    for block in blocks:
        for variable in block.state_vars:
            producers.setdefault(variable.uid,[]).append({'block':block.name,'kind':'state'})
        for equation in block.algebraic_eqs:
            if isinstance(equation,BinOp) and equation.op=='-' and isinstance(equation.left,Var):
                producers.setdefault(equation.left.uid,[]).append({'block':block.name,'kind':'algebraic','equation':str(equation)})
    found=[]
    for block in blocks:
        for variable,expression in block.event_dict.items():
            if variable.uid in producers:
                found.append({'signal':variable.name,'held_by':block.name,'held_expression':str(expression),
                              'producers':producers[variable.uid]})
    return found


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--legacy-promoter',action='store_true')
    args=parser.parse_args()
    root=Path('src/tests/data/grids/DGS')
    paths=sorted(path for directory in root.glob('native_*') if directory.is_dir() for path in directory.rglob('*.dgs'))
    paths += sorted(root.glob('hvdc_vsc_v*_complete_static_dynamic.dgs'))
    report={'scope':__doc__,'legacy_promoter':args.legacy_promoter,'files':[]}
    original=binding._promote_meter_dependent_startup_inputs
    if args.legacy_promoter:
        source=subprocess.check_output(['git','show','HEAD:src/VeraGridEngine/IO/dgs/dgs_rms_measurement_binding.py'],text=True)
        tree=ast.parse(source)
        node=next(item for item in tree.body if isinstance(item,ast.FunctionDef) and item.name==original.__name__)
        function_source=ast.get_source_segment(source,node)
        report['legacy_helper_sha256']=hashlib.sha256(function_source.encode()).hexdigest()
        namespace=dict(binding.__dict__)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<legacy meter promotion helper>','exec'),namespace)
        binding._promote_meter_dependent_startup_inputs=namespace[original.__name__]
    # This marker identifies the last point before the canonical cleanup mutates
    # any held declarations. A missing/changed marker aborts rather than guessing.
    text=Path(binding.__file__).read_text().splitlines()
    boundary=next(i+1 for i,line in enumerate(text) if line.strip()=='for model in finalized_models.values():')
    current=[]; captured_models=set()
    def local_trace(frame,event,arg):
        if event=='line' and frame.f_lineno==boundary:
            for model in frame.f_locals['finalized_models'].values():
                if id(model) not in captured_models:
                    captured_models.add(id(model))
                    current.extend(dict(root=model.name,**item) for item in conflicts(model))
        return local_trace
    def global_trace(frame,event,arg):
        if frame.f_code.co_filename==binding.__file__ and frame.f_code.co_name=='bind_dgs_rms_measurements':
            return local_trace
        return None
    try:
        for path in paths:
            current=[];captured_models=set();logger=Logger();row={'file':str(path)}
            try:
                sys.settrace(global_trace)
                grid=dgs_to_circuit(str(path),use_dynamic_information=True,dynamic_simulation_mode=DynamicSimulationMode.RMS,logger_=logger)
                sys.settrace(None)
                row['before_final_cleanup']=current
                devices=[device for device in grid.get_all_elements_iter()
                         if hasattr(device,'rms_model') and not device.rms_model.empty()]
                row['after_final_cleanup']=[dict(device=device.name,**item) for device in devices for item in conflicts(device.rms_model)]
                row['dynamic_devices']=len(devices)
                row['import_gaps']=sorted(set(entry.msg for entry in logger.entries
                     if any(word in entry.msg.lower() for word in ['could not','unsupported','unavailable','unresolved'])))
            except Exception as error:
                sys.settrace(None);row.update(error=str(error),traceback=traceback.format_exc(limit=3))
            report['files'].append(row)
            print(path.name,'before',len(row.get('before_final_cleanup',[])),'after',len(row.get('after_final_cleanup',[])),row.get('error',''),flush=True)
    finally:
        sys.settrace(None);binding._promote_meter_dependent_startup_inputs=original
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
