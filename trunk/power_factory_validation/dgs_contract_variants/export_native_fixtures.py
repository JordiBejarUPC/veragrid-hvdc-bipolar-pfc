"""Run with PowerFactory 2024's Python 3.12 on the licensed Windows host.

Uses isolated project copies and restores every changed option. Output files are
native ComExport results; this script never edits DGS text. See README.md.
"""
import argparse
import json
import os
from pathlib import Path
import sys


# Resolve the installation before loading the native binding.
_binding_parser = argparse.ArgumentParser(add_help=False)
_binding_parser.add_argument('--install', type=Path, default=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024'))
_binding_args, _binding_unknown = _binding_parser.parse_known_args()
PF_DLL_DIRECTORY = os.add_dll_directory(str(_binding_args.install))
sys.path.insert(0, str(_binding_args.install / 'Python' / '3.12'))
import powerfactory


CASES = [('02-', 'classical'), ('03-', 'standard'),
         ('04-', 'avr_amplidyne'), ('08-', 'avr_pss')]
OPTIONS = [('i_ctrl', 1, 'current_controller_on'),
           ('iVIsource', 0, 'coupled_converter'),
           ('i_mod', 1, 'modulation_1'),
           ('iVacMax', 1, 'modulation_limit_on')]


def unique_named(objects, name):
    matches = [obj for obj in objects if obj.loc_name == name]
    if len(matches) != 1:
        raise RuntimeError(f'Expected one {name!r}; found {len(matches)}')
    return matches[0]


def export_native_case(app, definition, output, project, provenance, filename, variant):
    """Export one case and record the exact native source context."""
    command = app.GetFromStudyCase('ComExport')
    command.dgsVer = 'V7.00'
    command.dgsFormat = 'ASCII File'
    command.pPer = definition
    command.addoptions = '/external'
    command.fFile = str((output / filename).resolve())
    app.GetOutputWindow().Clear()
    code = command.Execute()
    messages = app.GetOutputWindow().GetContent()
    provenance['exports'].append({
        'file': filename, 'project': project.loc_name,
        'study_case': app.GetActiveStudyCase().loc_name, 'variant': variant, 'code': code,
        'errors': [message for message in messages if 'err ' in message.lower()],
        'warnings': [message for message in messages if 'EXPORT_' in message],
        'model_counts': {cls: len(app.GetCalcRelevantObjects('*.' + cls))
                         for cls in ['ElmSym', 'ElmVscmono', 'ElmDsl', 'ElmComp']},
    })
    print(filename, code, flush=True)
    if code != 0:
        raise RuntimeError('Native export failed: ' + filename)


def run(args):
    root = args.install

    app = powerfactory.GetApplicationExt()
    provenance = {'exports': [], 'definitions': {}, 'ok': False}
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        user = app.GetCurrentUser()
        definition_name = 'VeraGrid DGS Dynamic Export ' + args.tag
        folders = user.GetContents('*.IntFolder')
        matches = [obj for obj in folders if obj.loc_name == definition_name]
        if matches:
            definition = unique_named(matches, definition_name)
        else:
            standard_name = 'DGS Export Definitions 7'
            if not any(obj.loc_name == standard_name for obj in folders):
                command = user.CreateObject('CompfdImport', 'VeraGrid DGS definitions import')
                try:
                    command.SetAttribute('e:g_file', str(root / 'Dgs' / 'V7.X' / (standard_name + '.pfd')))
                    command.g_target = user
                    if command.Execute() != 0:
                        raise RuntimeError('Could not import bundled DGS definitions')
                finally:
                    command.Delete()
            standard = unique_named(user.GetContents('*.IntFolder'), standard_name)
            definition = user.AddCopy(standard, definition_name)

        schema = json.loads(args.definition.read_text(encoding='utf-8'))
        monitors = {monitor.classnm: monitor for monitor in definition.GetContents('*.IntMon')}
        for class_name, variables in schema.items():
            monitor = monitors.get(class_name)
            if monitor is None:
                monitor = definition.CreateObject('IntMon', class_name)
                monitor.classnm = class_name
                monitor.iopt_all = 1
            # A vector attribute exports its size and all cells automatically.
            # Requesting its numbered cells as well creates duplicate headers.
            cleaned = [var for var in variables
                       if not (len(var.split(':')) > 2 and ':'.join(var.split(':')[:2]) in variables)]
            monitor.vars = list(dict.fromkeys(cleaned))
        provenance['definitions'] = {m.classnm: list(m.vars) for m in definition.GetContents('*.IntMon')}

        for short, original in [('nine_bus', 'Nine-bus System'),
                                ('bess', 'BESS_GridFormingNidec_AD9K_mod')]:
            copy_name = f'VeraGrid DGS Fixtures {short} {args.tag}'
            projects = user.GetContents('*.IntPrj')
            copies = [p for p in projects if p.loc_name == copy_name]
            project = (unique_named(copies, copy_name) if copies
                       else user.AddCopy(unique_named(projects, original), copy_name))
            if project.Activate() != 0:
                raise RuntimeError(f'Could not activate {copy_name}')

            if short == 'nine_bus':
                cases = project.GetContents('*.IntCase', 1)
                for prefix, name in CASES:
                    matches = [case for case in cases if case.loc_name.startswith(prefix)]
                    if len(matches) != 1 or matches[0].Activate() != 0:
                        raise RuntimeError(f'Ambiguous or unavailable study case {prefix}')
                    export_native_case(app, definition, args.output, project, provenance, f'nine_bus_{name}.dgs', 'native study case')
            else:
                export_native_case(app, definition, args.output, project, provenance, 'bess_base.dgs', 'baseline')
                targets = app.GetCalcRelevantObjects('*.ElmVscmono')
                if len(targets) != 1:
                    raise RuntimeError('Expected exactly one active monopolar converter')
                target = targets[0]
                for field, value, name in OPTIONS:
                    old = target.GetAttribute(field)
                    try:
                        target.SetAttribute(field, value)
                        export_native_case(app, definition, args.output, project, provenance, f'bess_{name}.dgs', {
                            'attribute': field, 'before': old,
                            'after': target.GetAttribute(field), 'target': target.GetFullName()})
                    finally:
                        target.SetAttribute(field, old)
                candidates = [obj for obj in app.GetCalcRelevantObjects('*.ElmDsl')
                              if 'va_mode' in ','.join(obj.parameterNames).split(',')]
                if len(candidates) != 1:
                    raise RuntimeError('Expected exactly one active va_mode DSL instance')
                target = candidates[0]
                old = list(target.params)
                index = ','.join(target.parameterNames).split(',').index('va_mode')
                values = old.copy()
                values[index] = 1.0
                try:
                    target.params = values
                    export_native_case(app, definition, args.output, project, provenance, 'bess_virtual_admittance_dynamic.dgs', {
                        'attribute': f'params:{index}', 'parameter': 'va_mode',
                        'before': old[index], 'after': values[index], 'target': target.GetFullName()})
                finally:
                    target.params = old
        provenance['ok'] = True
    finally:
        (args.output / 'provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
        del app
        PF_DLL_DIRECTORY.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', type=Path, default=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024'))
    parser.add_argument('--definition', type=Path, default=Path(__file__).with_name('export_definition.json'))
    parser.add_argument('--output', type=Path, default=Path('output'))
    parser.add_argument('--tag', default='20261109')
    run(parser.parse_args())
