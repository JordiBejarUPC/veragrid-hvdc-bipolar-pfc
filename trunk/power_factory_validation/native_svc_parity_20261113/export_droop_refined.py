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


def record_case(app: Any, machine: Any, label: str, definition: Any, output: Path) -> dict[str, Any]:
    """Save the exact input and corresponding native RMS outputs.

    :param app: Native PowerFactory application.
    :param machine: Physical machine being measured.
    :param label: Unique evidence name.
    :param definition: Native export monitor definition.
    :param output: Job output directory.
    :return: Native calculation and trace evidence.
    """
    row: dict[str, Any] = dict(label=label, runs=list())
    bus: Any
    terminal: str
    if machine.GetClassName() == 'ElmVscmono':
        bus = machine.busac.GetParent()
        terminal = 'busac'
    else:
        bus = machine.bus1.GetParent()
        terminal = 'bus1'
    events: Any = app.GetFromStudyCase('IntEvt')
    signals: tuple = (('p_mw', machine, 'm:P:' + terminal), ('q_mvar', machine, 'm:Q:' + terminal), ('voltage_pu', bus, 'm:u'))
    for disturbed in (False, True):
        # Use the same physical fault impedance in both simulators.
        for old_event in events.GetContents():
            old_event.Delete()
        if disturbed:
            for instant, fault_kind in ((.1, 0), (.2, 4)):
                event: Any = events.CreateObject('EvtShc', 'Comparison fault')
                event.p_target = bus
                event.time = instant
                event.i_shc = fault_kind
                if fault_kind == 0:
                    event.R_f = 0.
                    event.X_f = 50.
                else:
                    pass
        else:
            pass
        result: Any = app.GetFromStudyCase('ElmRes')
        result.Clear()
        for signal_name, obj, variable in signals:
            result.AddVariable(obj, variable)
        inc: Any = app.GetFromStudyCase('ComInc')
        inc.iopt_sim = 'rms'
        inc.iopt_net = 'rst' if machine.GetClassName() == 'ElmVscmono' else 'sym'
        inc.tstart = 0.
        inc.dtgrd = .001
        inc.p_resvar = result
        app.GetOutputWindow().Clear()
        run: dict[str, Any] = dict(disturbance=disturbed, bus=bus.loc_name, fault_x_ohm=50., network_mode=inc.iopt_net)
        row['runs'].append(run)
        load_flow: Any = app.GetFromStudyCase('ComLdf')
        load_flow.iopt_net = 1 if machine.GetClassName() == 'ElmVscmono' else 0
        run['native_tolerances'] = dict()
        for field in ('errlf', 'erreq'):
            if load_flow.HasAttribute(field):
                load_flow.SetAttribute(field, 1.e-10)
                run['native_tolerances'][field] = load_flow.GetAttribute(field)
            else:
                pass
        run['lf_code'] = load_flow.Execute()
        run['inc_code'] = inc.Execute() if run['lf_code'] == 0 else None
        if run['inc_code'] == 0:
            if not disturbed:
                export: Any = app.GetFromStudyCase('ComExport')
                export.dgsVer = 'V7.00'
                export.dgsFormat = 'ASCII File'
                export.pPer = definition
                export.addoptions = '/external'
                export.fFile = str((output / (label + '.dgs')).resolve())
                row['export_code'] = export.Execute()
                row['sha256'] = hashlib.sha256((output / (label + '.dgs')).read_bytes()).hexdigest()
                dgs_text: str = (output / (label + '.dgs')).read_text()
                if machine.GetClassName() == 'ElmSvs':
                    header: str = next(line for line in dgs_text.splitlines() if line.startswith('$$ElmSvs;'))
                    row['exported_svs_header'] = header
                    for field in ('i_ctrl', 'i_droop', 'uset_mode', 'qsetp', 'nncap', 'tcrqact'):
                        if field + '(' in header:
                            pass
                        else:
                            raise ValueError('Required native selector missing from DGS: ' + field)
                else:
                    pass
            else:
                pass
            sim: Any = app.GetFromStudyCase('ComSim')
            sim.tstop = .4
            run['sim_code'] = sim.Execute()
            if run['sim_code'] == 0:
                app.ResLoadData(result)
                indices: list[int] = list(app.ResGetIndex(result, obj, variable) for signal_name, obj, variable in signals)
                if min(indices) >= 0:
                    filename: str = label + ('_fault' if disturbed else '_baseline') + '_powerfactory.csv'
                    count: int = app.ResGetValueCount(result, 0)
                    with (output / filename).open('w', newline='') as stream:
                        writer: Any = csv.writer(stream)
                        writer.writerow(('time_s', 'p_mw', 'q_mvar', 'voltage_pu'))
                        for index in range(count):
                            writer.writerow((app.ResGetData(result, index, -1)[1], app.ResGetData(result, index, indices[0])[1], app.ResGetData(result, index, indices[1])[1], app.ResGetData(result, index, indices[2])[1]))
                    run['trace'] = filename
                    run['samples'] = count
                else:
                    run['missing_result_indices'] = indices
                app.ResReleaseData(result)
            else:
                pass
        else:
            pass
        run['messages'] = app.GetOutputWindow().GetContent()
    return row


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
        source: Any = next(p for p in projects if p.loc_name == 'VeraGrid New SVC Benchmark 20261113')
        project: Any = user.AddCopy(source, 'VeraGrid Unused SVC Contracts 20261113')
        project.Activate()
        project.GetContents('*.IntCase', 1)[0].Activate()
        original_definition: Any = next(f for f in user.GetContents('*.IntFolder') if f.loc_name == 'VeraGrid ASM Contracts Export 20261113')
        definition: Any = user.AddCopy(original_definition, 'VeraGrid SVC Contracts Export 20261113')
        machine: Any = app.GetCalcRelevantObjects('*.ElmSvs')[0]
        monitors: list = list(m for m in definition.GetContents('*.IntMon') if m.classnm == 'ElmSvs')
        monitor: Any = monitors[0] if len(monitors) > 0 else definition.CreateObject('IntMon', 'ElmSvs')
        for duplicate in monitors[1:]:
            duplicate.Delete()
        monitor.classnm = 'ElmSvs'
        monitor.iopt_all = 1
        fields: tuple[str, ...] = ('loc_name', 'fold_id', 'outserv', 'qmin', 'qmax', 'tcrmax', 'nxcap', 'nncap', 'nfixcap', 'Qfixcap', 'tcrqact', 'qsetp', 'usetp', 'i_ctrl', 'i_droop', 'Srated', 'ddroop', 'uset_mode', 'cpCtrlNode', 'iAstabint', 'iconn', 'ivcop')
        monitor.vars = list('e:' + field for field in fields if machine.HasAttribute(field))
        report['source_project'] = project.loc_name
        report['scope'] = 'Built-in ElmSvs control menus with held native RMS input; no private BESS or DSL controllers'
        for label, control, droop, setpoint_mode, fixed_count, integration in (
            ('svc_droop', 1, 1, 0, 0, 0),
        ):
            machine.qmin = -20.
            machine.qmax = 20.
            machine.tcrmax = 20.
            machine.nxcap = 1
            machine.nncap = 1
            machine.nfixcap = fixed_count
            machine.Qfixcap = -3.
            machine.tcrqact = 15.
            machine.Srated = 40.
            machine.ddroop = 3.
            machine.usetp = .975
            machine.bus1.GetParent().vtarget = .978
            machine.qsetp = -5.
            machine.i_ctrl = control
            machine.i_droop = droop
            machine.uset_mode = setpoint_mode
            machine.iAstabint = integration
            row: dict[str, Any] = record_case(app, machine, label, definition, output)
            row['settings'] = dict((field, machine.GetAttribute(field)) for field in fields if machine.HasAttribute(field) and field not in ('fold_id', 'cpCtrlNode'))
            report['cases'].append(row)
            (output / 'manifest.json').write_text(json.dumps(report, indent=2))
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
