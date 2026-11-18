"""Record native balanced and unbalanced BESS startup, including diagnostics."""
import json
import os
from pathlib import Path
import sys
import traceback

PF_ROOT = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL_DIRECTORY = os.add_dll_directory(str(PF_ROOT))
sys.path.insert(0, str(PF_ROOT / 'Python' / '3.12'))
import powerfactory


def snapshot(objects):
    records = []
    for obj in objects:
        if obj.loc_name not in ('Synchronization Loop', 'Capability_block_all', 'IEC_VSC Measurements'):
            continue
        record = {'name': obj.loc_name, 'values': {}}
        for field in ('s:w2', 's:xw', 's:xt', 's:ang', 's:u2d', 's:u2q', 's:V2pcc'):
            try:
                record['values'][field] = obj.GetAttribute(field)
            except BaseException as error:
                record['values'][field] = {'unavailable': str(error)}
        records.append(record)
    return records


def run():
    app = powerfactory.GetApplicationExt()
    result = {'ok': False, 'runs': []}
    target = None
    command = None
    old_selector = None
    old_mode = None
    load_flow = None
    old_load_flow_mode = None
    try:
        project = next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj')
                       if obj.loc_name == 'VeraGrid DGS Fixtures bess 20261109')
        assert project.Activate() == 0
        target = next(obj for obj in app.GetCalcRelevantObjects('*.ElmVscmono')
                      if obj.loc_name == 'Onduleur NIDEC GF')
        old_selector = target.iVIsource
        target.iVIsource = 0
        command = app.GetFromStudyCase('ComInc')
        old_mode = command.iopt_net
        load_flow = app.GetFromStudyCase('ComLdf')
        old_load_flow_mode = load_flow.iopt_net
        result['project'] = project.loc_name
        result['selectors'] = {name: target.GetAttribute(name) for name in ('i_ctrl', 'iVIsource', 'i_mod')}
        for mode in ('sym', 'rst'):
            command.iopt_net = mode
            load_flow.iopt_net = 0 if mode == 'sym' else 1
            app.GetOutputWindow().Clear()
            code = command.Execute()
            result['runs'].append({'network_mode': mode, 'initialization_code': code,
                                   'messages': app.GetOutputWindow().GetContent(),
                                   'models': snapshot(app.GetCalcRelevantObjects('*.ElmDsl'))})
        result['ok'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    finally:
        if target is not None and old_selector is not None:
            target.iVIsource = old_selector
        if command is not None and old_mode is not None:
            command.iopt_net = old_mode
        if load_flow is not None and old_load_flow_mode is not None:
            load_flow.iopt_net = old_load_flow_mode
        del app
        DLL_DIRECTORY.close()
        output = Path('output')
        output.mkdir(exist_ok=True)
        (output/'bess_balanced_startup_oracle.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__':
    run()
