"""Record native RMS traces for four ElmBattery variants."""
import csv
import importlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def main() -> None:
    """Run load flow, initialization, and time simulation on a project copy.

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
        source: Any = next(item for item in user.GetContents('*.IntPrj') if item.loc_name == 'VeraGrid DGS Fixtures bess 20261109')
        project: Any = user.AddCopy(source, 'VeraGrid ElmBattery RMS Trace 20261120')
        project.Activate()
        case: Any = project.GetContents('*.IntCase', 1)[0]
        case.Activate()
        battery: Any = next(item for item in app.GetCalcRelevantObjects('*.ElmBattery') if item.loc_name == 'Battery')
        dc_bus: Any = battery.bus1.GetParent()
        vsc: Any = app.GetCalcRelevantObjects('*.ElmVscmono')[0]
        ac_bus: Any = vsc.busac.GetParent()
        events: Any = app.GetFromStudyCase('IntEvt')
        for old_event in events.GetContents():
            old_event.Delete()
        for instant, setpoint in ((0.1, '1.02'), (0.2, '1.0')):
            event: Any = events.CreateObject('EvtParam', 'Battery voltage step')
            event.p_target = battery
            event.time = instant
            event.variable = 'uset'
            event.value = setpoint
        resistance: float = float(battery.Ri)
        inductance: float = float(battery.Li)
        variants: tuple[tuple[str, float, float], ...] = (('battery_rl', resistance, inductance), ('battery_ideal', 0.0, 0.0), ('battery_pure_inductance', 0.0, inductance), ('battery_resistive', resistance, 0.0))
        for label, r_value, l_value in variants:
            battery.Ri = r_value
            battery.Li = l_value
            row: dict[str, Any] = dict(label=label, Ri=r_value, Li=l_value)
            report['cases'].append(row)
            result: Any = app.GetFromStudyCase('ElmRes')
            result.Clear()
            signals: tuple[tuple[str, Any, str], ...] = (('dc_voltage_pu', dc_bus, 'm:u'), ('ac_voltage_pu', ac_bus, 'm:u'), ('battery_current_ka', battery, 'm:I:bus1'), ('battery_power_mw', battery, 'm:P:bus1'))
            for name, obj, variable in signals:
                result.AddVariable(obj, variable)
            load_flow: Any = app.GetFromStudyCase('ComLdf')
            load_flow.iopt_net = 1
            row['lf_code'] = load_flow.Execute()
            init: Any = app.GetFromStudyCase('ComInc')
            init.iopt_sim = 'rms'
            init.iopt_net = 'rst'
            init.tstart = 0.0
            init.dtgrd = 0.001
            init.p_resvar = result
            row['inc_code'] = init.Execute() if row['lf_code'] == 0 else None
            if row['inc_code'] == 0:
                sim: Any = app.GetFromStudyCase('ComSim')
                sim.tstop = 0.4
                row['sim_code'] = sim.Execute()
                if row['sim_code'] == 0:
                    app.ResLoadData(result)
                    indices: list[int] = [app.ResGetIndex(result, obj, variable) for name, obj, variable in signals]
                    row['indices'] = indices
                    count: int = app.ResGetValueCount(result, 0)
                    row['samples'] = count
                    with (output / (label + '_powerfactory.csv')).open('w', newline='') as stream:
                        writer: Any = csv.writer(stream)
                        writer.writerow(('time_s', 'dc_voltage_pu', 'ac_voltage_pu', 'battery_current_ka', 'battery_power_mw'))
                        for index in range(count):
                            values: list[Any] = [app.ResGetData(result, index, -1)[1]]
                            for column in indices:
                                values.append(app.ResGetData(result, index, column)[1] if column >= 0 else None)
                            writer.writerow(values)
                    app.ResReleaseData(result)
                else:
                    pass
            else:
                pass
            row['messages'] = app.GetOutputWindow().GetContent()
        battery.Ri = resistance
        battery.Li = inductance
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
