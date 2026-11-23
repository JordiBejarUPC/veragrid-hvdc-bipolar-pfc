"""Export native ElmVscmono selector cases and RMS traces from PowerFactory 2024."""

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
    """Export one-selector variants from an isolated copy of the BESS project.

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
    report: dict[str, Any] = dict(cases=list())
    try:
        user: Any = app.GetCurrentUser()
        source: Any = next(project for project in user.GetContents('*.IntPrj')
                           if project.loc_name == 'VeraGrid DGS Fixtures bess 20261109')
        project: Any = user.AddCopy(source, 'VeraGrid ElmVscmono Modes 20261120')
        project.Activate()
        study_case: Any = project.GetContents('*.IntCase', 1)[0]
        study_case.Activate()
        definition_source: Any = next(folder for folder in user.GetContents('*.IntFolder')
                                      if folder.loc_name == 'VeraGrid DGS Dynamic Export 20261109')
        definition: Any = user.AddCopy(definition_source, 'VeraGrid ElmVscmono Modes Export 20261120')
        battery_monitor: Any = definition.CreateObject('IntMon', 'Battery data')
        battery_monitor.classnm = 'ElmBattery'
        battery_monitor.vars = list(('e:loc_name', 'e:fold_id', 'e:for_name', 'e:outserv',
                                     'e:Unom', 'e:uset', 'e:Ri', 'e:Li'))
        for monitor in definition.GetContents('*.IntMon'):
            if monitor.classnm == 'ElmVscmono':
                monitor.vars = list(monitor.vars) + list(('e:Rac', 'e:Lac', 'e:Rdc', 'e:Ldc'))
            else:
                pass
        converter: Any = next(device for device in app.GetCalcRelevantObjects('*.ElmVscmono')
                              if device.loc_name == 'Onduleur NIDEC GF')
        battery: Any = next(device for device in app.GetCalcRelevantObjects('*.ElmBattery')
                            if device.loc_name == 'Battery')
        dc_bus: Any = battery.bus1.GetParent()
        ac_bus: Any = converter.busac.GetParent()
        selectors: tuple[str, ...] = ('iVIsource', 'i_ctrl', 'i_mod', 'iVacMax', 'vsctype', 'i_acdc')
        original: dict[str, int] = dict((name, int(converter.GetAttribute(name))) for name in selectors)
        variants: tuple[tuple[str, str, int, int], ...] = (
            ('base_independent', '', 0, 1),
            ('coupled', '', 0, 0),
            ('internal_current_control', 'i_ctrl', 1, 1),
            ('modulation_one', 'i_mod', 1, 1),
            ('modulation_two', 'i_mod', 2, 1),
            ('modulation_limit', 'iVacMax', 1, 1),
            ('half_bridge', 'vsctype', 1, 1),
            ('full_bridge', 'vsctype', 2, 1),
            ('coupled_internal_current_control', 'i_ctrl', 1, 0),
            ('coupled_modulation_one', 'i_mod', 1, 0),
            ('coupled_modulation_two', 'i_mod', 2, 0),
            ('coupled_modulation_limit', 'iVacMax', 1, 0),
            ('coupled_half_bridge', 'vsctype', 1, 0),
            ('coupled_full_bridge', 'vsctype', 2, 0),
        )
        events: Any = app.GetFromStudyCase('IntEvt')
        for event in events.GetContents():
            event.Delete()
        step: Any = events.CreateObject('EvtParam', 'Battery voltage step')
        step.p_target = battery
        step.time = 0.1
        step.variable = 'uset'
        step.value = '1.02'
        for label, selector, selection, source_mode in variants:
            for name in selectors:
                converter.SetAttribute(name, original[name])
            converter.iVIsource = source_mode
            if selector:
                converter.SetAttribute(selector, selection)
            else:
                pass
            # PowerFactory may change i_acdc as a side effect of another menu
            # selection. Restore the baseline control mode for isolated cases.
            converter.i_acdc = original['i_acdc']
            record: dict[str, Any] = dict(label=label, selector=selector,
                                           selection=selection, values=dict(
                                               (name, int(converter.GetAttribute(name))) for name in selectors),
                                           source_impedances=dict(
                                               (name, float(converter.GetAttribute(name)))
                                               for name in ('Rac', 'Lac', 'Rdc', 'Ldc')))
            report['cases'].append(record)
            result: Any = app.GetFromStudyCase('ElmRes')
            result.Clear()
            signals: tuple[tuple[str, Any, str], ...] = (
                ('dc_voltage_pu', dc_bus, 'm:u'),
                ('ac_voltage_pu', ac_bus, 'm:u'),
                ('battery_current_ka', battery, 'm:I:bus1'),
                ('battery_power_mw', battery, 'm:P:bus1'),
                ('converter_ac_power_mw', converter, 'm:P:busac'),
                ('converter_ac_reactive_mvar', converter, 'm:Q:busac'),
                ('converter_dc_power_mw', converter, 'm:P:busdc'),
                ('converter_dc_current_ka', converter, 'm:I:busdc'),
            )
            for signal_name, device, variable in signals:
                result.AddVariable(device, variable)
            load_flow: Any = app.GetFromStudyCase('ComLdf')
            load_flow.iopt_net = 1
            record['load_flow_code'] = load_flow.Execute()
            initializer: Any = app.GetFromStudyCase('ComInc')
            initializer.iopt_sim = 'rms'
            initializer.iopt_net = 'rst'
            initializer.tstart = 0.0
            initializer.dtgrd = 0.001
            initializer.p_resvar = result
            if record['load_flow_code'] == 0:
                record['initialization_code'] = initializer.Execute()
            else:
                record['initialization_code'] = None
            if record['initialization_code'] == 0:
                simulation: Any = app.GetFromStudyCase('ComSim')
                simulation.tstop = 0.2
                record['simulation_code'] = simulation.Execute()
            else:
                record['simulation_code'] = None
            if record['simulation_code'] == 0:
                app.ResLoadData(result)
                indices: list[int] = [app.ResGetIndex(result, device, variable)
                                      for signal_name, device, variable in signals]
                record['indices'] = indices
                count: int = app.ResGetValueCount(result, 0)
                record['samples'] = count
                csv_path: Path = output / (label + '_powerfactory.csv')
                with csv_path.open('w', newline='') as stream:
                    writer: Any = csv.writer(stream)
                    writer.writerow(('time_s',) + tuple(signal_name for signal_name, device, variable in signals))
                    for index in range(count):
                        values: list[Any] = list((app.ResGetData(result, index, -1)[1],))
                        for column in indices:
                            if column >= 0:
                                values.append(app.ResGetData(result, index, column)[1])
                            else:
                                values.append(None)
                        writer.writerow(values)
                record['csv_sha256'] = hashlib.sha256(csv_path.read_bytes()).hexdigest()
                app.ResReleaseData(result)
            else:
                pass
            exporter: Any = app.GetFromStudyCase('ComExport')
            exporter.dgsVer = 'V7.00'
            exporter.dgsFormat = 'ASCII File'
            exporter.pPer = definition
            exporter.addoptions = '/external'
            dgs_path: Path = output / (label + '.dgs')
            exporter.fFile = str(dgs_path.resolve())
            record['export_code'] = exporter.Execute()
            if record['export_code'] == 0:
                record['dgs_sha256'] = hashlib.sha256(dgs_path.read_bytes()).hexdigest()
                record['dgs_bytes'] = dgs_path.stat().st_size
            else:
                pass
            record['messages'] = app.GetOutputWindow().GetContent()
        for name in selectors:
            converter.SetAttribute(name, original[name])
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
        library_directory.close()


if __name__ == '__main__':
    main()
else:
    pass
