"""Record native VSC startup diagnostics without altering controller settings."""
import json
import os
from pathlib import Path
import sys
import traceback

PF_ROOT = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL_DIRECTORY = os.add_dll_directory(str(PF_ROOT))
sys.path.insert(0, str(PF_ROOT / 'Python' / '3.12'))
import powerfactory


def run():
    app = powerfactory.GetApplicationExt()
    result = {'ok': False, 'models': []}
    try:
        project = next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj')
                       if obj.loc_name == 'VeraGrid Native HVDC_Offshore_Wind 20261')
        assert project.Activate() == 0
        command = app.GetFromStudyCase('ComInc')
        result['project'] = project.loc_name
        result['study_case'] = app.GetActiveStudyCase().loc_name
        result['simulation_mode'] = command.iopt_sim
        result['network_mode'] = command.iopt_net
        app.GetOutputWindow().Clear()
        result['initialization_code'] = command.Execute()
        result['messages'] = app.GetOutputWindow().GetContent()
        for converter in app.GetCalcRelevantObjects('*.ElmVsc'):
            record = {'name': converter.loc_name, 'class': converter.GetClassName(), 'values': {}}
            for field in ('outserv', 'i_ctrl', 'iVIsource', 'i_acdc', 's:cosref', 's:sinref',
                          's:Pmd', 's:Pmq', 's:yUcell', 's:udc', 'm:P:busac', 'm:Q:busac'):
                try:
                    record['values'][field] = converter.GetAttribute(field)
                except BaseException as error:
                    record['values'][field] = {'unavailable': str(error)}
            result['models'].append(record)
        result['ok'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    finally:
        del app
        DLL_DIRECTORY.close()
        output = Path('output')
        output.mkdir(exist_ok=True)
        (output/'vsc_initialization_reference.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__':
    run()
