"""Export complete native VSC topology/control toggles and native startup evidence."""
import json
import os
from pathlib import Path
import sys
import traceback

PF_ROOT = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL_DIRECTORY = os.add_dll_directory(str(PF_ROOT))
sys.path.insert(0, str(PF_ROOT / 'Python' / '3.12'))
import powerfactory

VARIANTS = [('baseline', None, None), ('two_level', 'vsctype', 0),
            ('full_bridge', 'vsctype', 2), ('current_controller', 'i_ctrl', 1),
            ('independent_sources', 'iVIsource', 1)]
EXPORT_FIELDS = ('dgsVer', 'dgsFormat', 'pPer', 'addoptions', 'fFile')


def run(variants=VARIANTS, baseline_settings=None, prefix="vsc"):
    app = powerfactory.GetApplicationExt()
    output = Path('output')
    output.mkdir(exist_ok=True)
    result = {'ok': False, 'exports': []}
    definition = None
    command = None
    original_export = {}
    target = None
    original_selectors = {}
    try:
        user = app.GetCurrentUser()
        project = next(obj for obj in user.GetContents('*.IntPrj')
                       if obj.loc_name == 'VeraGrid Native HVDC_Offshore_Wind 20261')
        assert project.Activate() == 0
        target = next(obj for obj in app.GetCalcRelevantObjects('*.ElmVsc') if obj.loc_name == 'Conv_Onshore')
        original_selectors = {field: target.GetAttribute(field) for field in ('vsctype', 'i_ctrl', 'iVIsource', 'i_mod', 'i_acdc')}
        schema = json.loads(Path(__file__).with_name('vsc_measurement_definition.json').read_text())
        definition = user.CreateObject('IntFolder', 'VeraGrid Complete VSC Toggles 20261110')
        for class_name, variables in schema.items():
            monitor = definition.CreateObject('IntMon', class_name)
            monitor.classnm, monitor.iopt_all, monitor.vars = class_name, 1, variables
        result['modulation_description'] = target.GetAttributeDescription('i_mod', 1)
        command = app.GetFromStudyCase('ComExport')
        original_export = {field: command.GetAttribute(field) for field in EXPORT_FIELDS}
        command.dgsVer, command.dgsFormat = 'V7.00', 'ASCII File'
        command.pPer, command.addoptions = definition, '/external'
        for label, field, value in variants:
            for name, original in original_selectors.items():
                target.SetAttribute(name, original)
            for name, baseline_value in (baseline_settings or {}).items():
                target.SetAttribute(name, baseline_value)
            if field is not None:
                target.SetAttribute(field, value)
            record = {'file': prefix + '_' + label + '.dgs', 'variant': label,
                      'change': None if field is None else {'field': field, 'before': (baseline_settings or {}).get(field, original_selectors[field]),
                                                           'after': target.GetAttribute(field)},
                      'selectors': {name: target.GetAttribute(name) for name in original_selectors}}
            app.GetOutputWindow().Clear()
            record['initialization_code'] = app.GetFromStudyCase('ComInc').Execute()
            record['initialization_messages'] = app.GetOutputWindow().GetContent()
            record['post_initialization_selectors'] = {name: target.GetAttribute(name)
                                                         for name in original_selectors}
            record['runtime_values'] = {}
            for name in ('s:mdc', 's:Pmd', 's:Pmq', 's:id_ref', 's:iq_ref', 's:yUcell'):
                try:
                    record['runtime_values'][name] = target.GetAttribute(name)
                except Exception as error:
                    record['runtime_values'][name] = {'unavailable': str(error)}
            command.fFile = str((output/record['file']).resolve())
            app.GetOutputWindow().Clear()
            record['export_code'] = command.Execute()
            record['export_messages'] = app.GetOutputWindow().GetContent()
            result['exports'].append(record)
        result.update(project=project.loc_name, study_case=app.GetActiveStudyCase().loc_name,
                      baseline_settings=baseline_settings or {},
                      definitions=schema, powerfactory_version='24.0.2.0', ok=True)
    except Exception:
        result['error'] = traceback.format_exc()
    finally:
        if target is not None:
            for field, value in original_selectors.items():
                target.SetAttribute(field, value)
        if command is not None:
            for field, value in original_export.items():
                command.SetAttribute(field, value)
        if definition is not None:
            definition.Delete()
        del app
        DLL_DIRECTORY.close()
        (output/'vsc_toggle_provenance.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__':
    run()
