"""Export native single-field equipment variants from dedicated fixture projects.

Windows PowerFactory 2024 / Python 3.12. Inputs are a JSON configuration and the
previously validated export_definition.json. Does not run load flow or dynamics.
"""
from contextlib import contextmanager
import argparse
import json
import math
import os
from pathlib import Path
import sys


# PowerFactory's binding requires the installation paths before its import.
PF_INSTALL = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
PF_DLL_DIRECTORY = os.add_dll_directory(str(PF_INSTALL))
sys.path.insert(0, str(PF_INSTALL / 'Python' / '3.12'))
import powerfactory


@contextmanager
def baseline_settings(target, settings):
    """Restore the fixture's original topology even when an export fails."""
    original = {field: target.GetAttribute(field) for field in settings}
    try:
        for field, value in settings.items():
            target.SetAttribute(field, value)
        yield
    finally:
        for field, value in original.items():
            target.SetAttribute(field, value)


def export_native(app, definition, output, metadata, exports, filename, change=None):
    """Export one native state and record its result."""
    command = app.GetFromStudyCase('ComExport')
    command.dgsVer = 'V7.00'
    command.dgsFormat = 'ASCII File'
    command.pPer = definition
    command.addoptions = '/external'
    command.fFile = str((output / filename).resolve())
    app.GetOutputWindow().Clear()
    code = command.Execute()
    messages = app.GetOutputWindow().GetContent()
    record = dict(metadata)
    record.update(file=filename, change=change, code=code,
                  errors=[message for message in messages if 'err ' in message.lower()],
                  warnings=[message for message in messages if 'EXPORT_' in message])
    exports.append(record)
    print(filename, code, flush=True)
    if code != 0:
        raise RuntimeError('Native export failed: ' + filename)


def run(config_path, output):
    config = json.loads(config_path.read_text(encoding='utf-8'))
    output.mkdir(parents=True, exist_ok=True)
    app = powerfactory.GetApplicationExt()
    result = {'exports': [], 'ok': False}
    try:
        user = app.GetCurrentUser()
        source_definition = next(obj for obj in user.GetContents('*.IntFolder')
                                 if obj.loc_name == 'VeraGrid DGS Dynamic Export 20261109')
        definition_name = 'VeraGrid Equipment Options Export 20261110'
        found = [obj for obj in user.GetContents('*.IntFolder') if obj.loc_name == definition_name]
        definition = found[0] if len(found) == 1 else user.AddCopy(source_definition, definition_name)
        for class_name, fields in config.get('monitor_extensions', {}).items():
            matches = [monitor for monitor in definition.GetContents('*.IntMon') if monitor.classnm == class_name]
            if len(matches) != 1:
                raise ValueError('Expected one native export monitor: ' + class_name)
            monitor = matches[0]
            monitor.vars = list(dict.fromkeys(list(monitor.vars) + ['e:' + field for field in fields]))
        for case in config['cases']:
            if not case['project'].startswith('VeraGrid '):
                raise ValueError('Only dedicated VeraGrid fixture projects may be modified')
            matches = [obj for obj in user.GetContents('*.IntPrj')
                       if obj.loc_name in (case['project'], case['project'][:40])]
            if len(matches) != 1:
                raise ValueError('Project not unique; available: ' + repr([obj.loc_name for obj in user.GetContents('*.IntPrj')]))
            project = matches[0]
            assert project.Activate() == 0
            targets = [obj for obj in app.GetCalcRelevantObjects('*.' + case['class'])
                       if obj.loc_name == case['target']]
            if len(targets) != 1:
                raise ValueError('Expected one exact active target: ' + case['target'])
            target = targets[0]
            with baseline_settings(target, case.get('base_settings', {})):
                monitors = [obj for obj in definition.GetContents('*.IntMon') if obj.classnm == case['class']]
                if monitors:
                    monitor = monitors[0]
                else:
                    monitor = definition.CreateObject('IntMon', case['class'])
                    monitor.classnm = case['class']
                    monitor.iopt_all = 1
                    monitor.vars = [field if ':' in field else 'e:' + field
                                    for field in case['export_fields'] if target.HasAttribute(field)]
                fields = set(case['fields']) | {variant['attribute'] for variant in case['variants']}
                attributes = {}
                variables = list(monitor.vars)
                for field in sorted(fields):
                    if not target.HasAttribute(field):
                        if field in {variant['attribute'] for variant in case['variants']}:
                            raise ValueError('Missing native toggle attribute: ' + field)
                        attributes[field] = {'available': False}
                        continue
                    attributes[field] = {'value': target.GetAttribute(field),
                                         'description': target.GetAttributeDescription(field)}
                    if 'e:' + field not in variables:
                        variables.append('e:' + field)
                monitor.vars = variables

                metadata = {
                    'baseline': case['baseline'], 'project': project.loc_name,
                    'study_case': app.GetActiveStudyCase().loc_name,
                    'class': case['class'], 'target': target.loc_name,
                    'target_path': target.GetFullName(), 'attributes': attributes,
                }
                export_native(app, definition, output, metadata, result['exports'], case['baseline'])
                for variant in case['variants']:
                    field = variant['attribute']
                    old = target.GetAttribute(field)
                    if old == variant['value']:
                        continue  # The baseline already covers this native selection.
                    try:
                        target.SetAttribute(field, variant['value'])
                        actual = target.GetAttribute(field)
                        if not math.isclose(actual, variant['value'], rel_tol=1e-6, abs_tol=1e-12):
                            raise ValueError('PowerFactory did not retain the requested value')
                        export_native(app, definition, output, metadata, result['exports'], variant['file'], {'attribute': field, 'before': old, 'after': actual})
                    finally:
                        target.SetAttribute(field, old)
        result['definitions'] = {monitor.classnm: list(monitor.vars)
                                 for monitor in definition.GetContents('*.IntMon')}
        result['ok'] = True
    except Exception as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        print(result['error'], flush=True)
    finally:
        (output / 'provenance.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        del app
        PF_DLL_DIRECTORY.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path(__file__).with_name('equipment_options.json'))
    parser.add_argument('--output', type=Path, default=Path('output'))
    args = parser.parse_args()
    run(args.config, args.output)
