"""Export native fixture inputs and record baseline/fault RMS references on copied projects."""
import csv
import hashlib
import importlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def main() -> None:
    """Work on dedicated copies and restore the previously active project.

    :return: None.
    """
    root: Path = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
    dll: Any = os.add_dll_directory(str(root))
    sys.path.insert(0, str(root / 'Python/3.12'))
    powerfactory: Any = importlib.import_module('powerfactory')
    app: Any = powerfactory.GetApplicationExt('PC')
    previous_project: Any = app.GetActiveProject()
    previous_case: Any = app.GetActiveStudyCase()
    output: Path = Path('output')
    output.mkdir(exist_ok=True)
    report: dict[str, Any] = dict(cases=list(), step_s=.001, stop_s=.4)
    try:
        user: Any = app.GetCurrentUser()
        projects: list = user.GetContents('*.IntPrj')
        source: Any = next(p for p in projects if p.loc_name == 'VeraGrid DGS Fixtures nine_bus 20261109')
        project: Any = user.AddCopy(source, 'VeraGrid Synchronous Parity 20261113')
        project.Activate()
        cases: list = project.GetContents('*.IntCase', 1)
        definition: Any = next(f for f in user.GetContents('*.IntFolder') if f.loc_name == 'VeraGrid DGS Dynamic Export 20261109')
        for prefix, label in (('02-', 'classical'), ('03-', 'standard')):
            case: Any = next(c for c in cases if c.loc_name.startswith(prefix))
            case.Activate()
            row: dict[str, Any] = dict(label=label, machines=list())
            for machine in app.GetCalcRelevantObjects('*.ElmSym'):
                typ: Any = machine.typ_id
                attributes: dict[str, Any] = dict()
                for field in dir(typ):
                    if not field.startswith('_') and typ.HasAttribute(field):
                        try:
                            value: Any = typ.GetAttribute(field)
                            description: str = typ.GetAttributeDescription(field)
                            if isinstance(value, (int, str)) or any(word in field.lower() for word in ('model', 'class', 'order', 'rms')):
                                attributes[field] = dict(value=value, description=description)
                            else:
                                pass
                        except Exception as error:
                            attributes[field] = dict(error=str(error))
                    else:
                        pass
                row['machines'].append(dict(name=machine.loc_name, type_name=typ.loc_name, attributes=attributes))
            report['cases'].append(row)
    except Exception as error:
        report['error'] = str(error)
        report['traceback'] = traceback.format_exc()
    finally:
        if previous_project is not None:
            previous_project.Activate()
            if previous_case is not None:
                previous_case.Activate()
            else:
                pass
        else:
            pass
        (output / 'manifest.json').write_text(json.dumps(report, indent=2))
        del app
        dll.close()


if __name__ == '__main__':
    main()
else:
    pass
