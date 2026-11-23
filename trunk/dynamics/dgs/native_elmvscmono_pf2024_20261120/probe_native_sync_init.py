"""Read native synchronization signals after PowerFactory RMS initialization."""

import importlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def main() -> None:
    """Probe named DSL signals on an isolated copy of the BESS project.

    :return: None.
    """
    installation: Path = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
    library_directory: Any = os.add_dll_directory(str(installation))
    sys.path.insert(0, str(installation / 'Python/3.12'))
    powerfactory: Any = importlib.import_module('powerfactory')
    app: Any = powerfactory.GetApplicationExt('PC')
    previous_project: Any = app.GetActiveProject()
    previous_case: Any = app.GetActiveStudyCase()
    output: Path = Path('output')
    output.mkdir(exist_ok=True)
    report: dict[str, Any] = dict(elements=list())
    try:
        user: Any = app.GetCurrentUser()
        source: Any = next(project for project in user.GetContents('*.IntPrj')
                           if project.loc_name == 'VeraGrid DGS Fixtures bess 20261109')
        project: Any = user.AddCopy(source, 'VeraGrid ElmVscmono Sync Probe 20261120')
        project.Activate()
        study_case: Any = project.GetContents('*.IntCase', 1)[0]
        study_case.Activate()
        load_flow: Any = app.GetFromStudyCase('ComLdf')
        load_flow.iopt_net = 1
        report['load_flow_code'] = load_flow.Execute()
        initializer: Any = app.GetFromStudyCase('ComInc')
        initializer.iopt_sim = 'rms'
        initializer.iopt_net = 'rst'
        initializer.tstart = 0.0
        if report['load_flow_code'] == 0:
            report['initialization_code'] = initializer.Execute()
        else:
            report['initialization_code'] = None
        candidates: tuple[str, ...] = ('s:w2', 's:xw', 's:Dw3', 's:Dw2', 's:wref',
                                       's:wpcc', 's:f1', 's:DP', 'm:w2', 'm:xw',
                                       'c:w2', 'c:xw')
        for element in app.GetCalcRelevantObjects('*.ElmDsl'):
            if 'syn' in element.loc_name.lower() or '1/2hs' in element.loc_name.lower():
                record: dict[str, Any] = dict(name=element.loc_name, values=dict())
                report['elements'].append(record)
                for attribute in candidates:
                    try:
                        value: Any = element.GetAttribute(attribute)
                        record['values'][attribute] = value
                    except Exception as error:
                        record['values'][attribute] = str(error)
            else:
                pass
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
        (output / 'sync_initialization.json').write_text(json.dumps(report, indent=2, default=str))
        del app
        library_directory.close()


if __name__ == '__main__':
    main()
else:
    pass
