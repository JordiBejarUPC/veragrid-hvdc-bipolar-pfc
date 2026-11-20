"""Export native battery R/L variants from a dedicated PowerFactory project copy."""
import importlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def main() -> None:
    """Produce exact DGS evidence for supported and missing battery topologies.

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
    report: dict[str, Any] = dict(cases=list())
    try:
        user: Any = app.GetCurrentUser()
        projects: list[Any] = user.GetContents('*.IntPrj')
        source: Any = next(project for project in projects if project.loc_name == 'VeraGrid DGS Fixtures bess 20261109')
        project: Any = user.AddCopy(source, 'VeraGrid ElmBattery R L Matrix 20261120')
        project.Activate()
        study_case: Any = project.GetContents('*.IntCase', 1)[0]
        study_case.Activate()
        definition_source: Any = next(folder for folder in user.GetContents('*.IntFolder') if folder.loc_name == 'VeraGrid DGS Dynamic Export 20261109')
        definition: Any = user.AddCopy(definition_source, 'VeraGrid ElmBattery R L Export 20261120')
        battery_monitor: Any = definition.CreateObject('IntMon', 'Battery data')
        battery_monitor.classnm = 'ElmBattery'
        battery_monitor.vars = list(('e:loc_name', 'e:fold_id', 'e:for_name', 'e:outserv', 'e:Unom', 'e:uset', 'e:Ri', 'e:Li'))
        battery: Any = next(element for element in app.GetCalcRelevantObjects('*.ElmBattery') if element.loc_name == 'Battery')
        original_resistance: float = float(battery.Ri)
        original_inductance: float = float(battery.Li)
        cases: tuple[tuple[str, float, float], ...] = (
            ('battery_rl', original_resistance, original_inductance),
            ('battery_ideal', 0.0, 0.0),
            ('battery_pure_inductance', 0.0, original_inductance),
            ('battery_resistive', original_resistance, 0.0),
        )
        for label, resistance, inductance in cases:
            battery.Ri = resistance
            battery.Li = inductance
            record: dict[str, Any] = dict(label=label, Ri=float(battery.Ri), Li=float(battery.Li))
            report['cases'].append(record)
            load_flow: Any = app.GetFromStudyCase('ComLdf')
            record['lf_code'] = load_flow.Execute()
            if record['lf_code'] == 0:
                initializer: Any = app.GetFromStudyCase('ComInc')
                initializer.iopt_sim = 'rms'
                initializer.iopt_net = 'rst'
                initializer.tstart = 0.0
                record['inc_code'] = initializer.Execute()
            else:
                record['inc_code'] = None
            exporter: Any = app.GetFromStudyCase('ComExport')
            exporter.dgsVer = 'V7.00'
            exporter.dgsFormat = 'ASCII File'
            exporter.pPer = definition
            exporter.addoptions = '/external'
            exporter.fFile = str((output / (label + '.dgs')).resolve())
            record['export_code'] = exporter.Execute()
            record['size'] = (output / (label + '.dgs')).stat().st_size if record['export_code'] == 0 else None
        battery.Ri = original_resistance
        battery.Li = original_inductance
        report['project_copy'] = project.loc_name
        report['export_copy'] = definition.loc_name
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
