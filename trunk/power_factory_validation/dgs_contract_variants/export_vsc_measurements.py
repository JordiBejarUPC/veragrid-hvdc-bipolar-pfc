"""Export complete native VSC measurement references without changing the network."""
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
    output = Path('output')
    output.mkdir(exist_ok=True)
    result = {'ok': False, 'measurements': []}
    definition = None
    command = None
    original_export = {}
    try:
        user = app.GetCurrentUser()
        project = next(obj for obj in user.GetContents('*.IntPrj')
                       if obj.loc_name == 'VeraGrid Native HVDC_Offshore_Wind 20261')
        assert project.Activate() == 0
        schema = json.loads(Path(__file__).with_name('vsc_measurement_definition.json').read_text())
        definition = user.CreateObject('IntFolder', 'VeraGrid VSC Measurement Export 20261110')
        for class_name, variables in schema.items():
            monitor = definition.CreateObject('IntMon', class_name)
            monitor.classnm = class_name
            monitor.iopt_all = 1
            monitor.vars = variables
        for cls in ('ElmPhi__pll', 'StaPqmea'):
            for obj in app.GetCalcRelevantObjects('*.' + cls):
                record = {'name': obj.loc_name, 'class': obj.GetClassName(), 'fields': {}}
                for variable in schema[cls]:
                    field = variable.removeprefix('e:')
                    if obj.HasAttribute(field):
                        value = obj.GetAttribute(field)
                        record['fields'][field] = (value if isinstance(value, (str,int,float,list))
                                                    else str(value))
                result['measurements'].append(record)
        command = app.GetFromStudyCase('ComExport')
        original_export = {field: command.GetAttribute(field)
                           for field in ('dgsVer', 'dgsFormat', 'pPer', 'addoptions', 'fFile')}
        command.dgsVer = 'V7.00'
        command.dgsFormat = 'ASCII File'
        command.pPer = definition
        command.addoptions = '/external'
        command.fFile = str((output / 'vsc_complete_measurements.dgs').resolve())
        app.GetOutputWindow().Clear()
        result['code'] = command.Execute()
        result['messages'] = app.GetOutputWindow().GetContent()
        result['project'] = project.loc_name
        result['study_case'] = app.GetActiveStudyCase().loc_name
        result['definitions'] = schema
        result['ok'] = result['code'] == 0
    except BaseException:
        result['error'] = traceback.format_exc()
    finally:
        if command is not None:
            for field, value in original_export.items():
                command.SetAttribute(field, value)
        if definition is not None:
            definition.Delete()
        del app
        DLL_DIRECTORY.close()
        (output / 'vsc_measurement_export.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__':
    run()
