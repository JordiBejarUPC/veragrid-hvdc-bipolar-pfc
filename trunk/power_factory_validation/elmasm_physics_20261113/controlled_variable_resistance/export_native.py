"""Build a native two-way ElmComp/ElmAsm controller fixture on a dedicated copy."""
import csv
import hashlib
import importlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def record_case(app: Any, user: Any, project: Any, motor: int, cage: int, displacement: int, label: str, output: Path) -> dict:
    """Export a native resistance command through an actual composite graph.

    :param app: Native application.
    :param user: Native user owning the dedicated export profile.
    :param project: Dedicated copied project.
    :param motor: Motor or generator orientation.
    :param cage: Double-cage selector.
    :param displacement: Current-displacement selector.
    :param label: Unique case prefix.
    :param output: Job artifact directory.
    :return: Native calculation and signal evidence.
    """
    report: dict = dict(label=label, runs=list())
    machine: Any = app.GetCalcRelevantObjects('*.ElmAsm')[0]
    machine.i_mot = motor
    machine.idfig = 2
    machine.iopt_slip = 0
    machine.slipset = 2.0
    machine.pmode = 0
    machine.ngnum = 1
    machine.pgini = 5.
    machine.typ_id.i_cage = cage
    machine.typ_id.i_cdisp = displacement
    machine.typ_id.i_sat = 0
    inc: Any = app.GetFromStudyCase('ComInc')
    inc.iopt_sim = 'rms'
    inc.iopt_net = 'sym'
    inc.tstart = 0.
    inc.dtgrd = .000125
    load_flow: Any = app.GetFromStudyCase('ComLdf')
    load_flow.iopt_net = 0
    report['initial_lf'] = load_flow.Execute()
    report['initial_inc'] = inc.Execute()
    report['initial_signals'] = dict()
    for field in ('s:pt', 's:xspeed', 's:speed', 's:xmt', 's:xme'):
        try:
            report['initial_signals'][field] = machine.GetAttribute(field)
        except Exception as error:
            report['initial_signals'][field] = str(error)
    report['parameters'] = dict()
    for field in ('slipset', 'slip', 'ssetp', 'iopt_slip', 'sOperSpeed', 'cOperSpeed', 'speed', 'rradd', 'idfig'):
        if machine.HasAttribute(field):
            report['parameters'][field] = dict(value=str(machine.GetAttribute(field)), description=machine.GetAttributeDescription(field), unit=machine.GetAttributeUnit(field))
        else:
            pass
    p0: float = float(machine.GetAttribute('s:rradd'))
    w0: float = float(machine.GetAttribute('s:xspeed'))
    library: Any = project.GetContents('*.IntPrjfolder', 1)
    parent: Any = machine.typ_id.GetParent()
    controller_type: Any = parent.CreateObject('BlkDef', 'VG power droop equations')
    controller_type.sInput = ['speed']
    controller_type.sOutput = ['rradd']
    controller_type.sParams = ['p0,dp,K,w0']
    controller_type.sAddEquat = ['rradd=p0+dp-K*(speed-w0)', 'inc(rradd)=p0', 'inc(speed)=w0']
    frame: Any = parent.CreateObject('BlkDef', 'VG ASM control frame')
    frame.sInput = []
    frame.sOutput = []
    machine_slot: Any = frame.CreateObject('BlkSlot', 'Induction machine')
    machine_slot.sInput = ['rradd']
    machine_slot.sOutput = ['xspeed']
    machine_slot.filtmod = 'ElmAsm*'
    control_slot: Any = frame.CreateObject('BlkSlot', 'Power droop')
    control_slot.sInput = ['speed']
    control_slot.sOutput = ['rradd']
    control_slot.filtmod = 'ElmDsl*'
    for name, upstream, downstream in (('rradd', control_slot, machine_slot), ('xspeed', machine_slot, control_slot)):
        cable: Any = frame.CreateObject('BlkSig', name)
        cable.pnodfrom = upstream
        cable.pnodto = downstream
        cable.inodfrom = 0
        cable.inodto = 0
        cable.iconfrom = 2
        cable.iconto = 1
    composite: Any = machine.GetParent().CreateObject('ElmComp', 'Controlled native ASM')
    composite.typ_id = frame
    controller: Any = composite.CreateObject('ElmDsl', 'Power droop')
    controller.typ_id = controller_type
    controller.params = [p0, 0., 0., w0]
    composite.pelm = [machine, controller]
    report['pblk'] = list(str(x) for x in composite.pblk)
    report['pelm'] = list(str(x) for x in composite.pelm)
    definition: Any = next(folder for folder in user.GetContents('*.IntFolder') if folder.loc_name == 'VeraGrid ASM Physics Export 20261113')
    asm_monitor: Any = next(m for m in definition.GetContents('*.IntMon') if m.classnm == 'ElmAsm')
    asm_fields: list[str] = list(asm_monitor.vars)
    if 'e:slipset' not in asm_fields:
        asm_fields.append('e:slipset')
        asm_monitor.vars = asm_fields
    else:
        pass
    if 'e:c_pmod' not in asm_fields:
        asm_fields.append('e:c_pmod')
        asm_monitor.vars = asm_fields
    else:
        pass
    for disturbed in (False, True):
        events: Any = app.GetFromStudyCase('IntEvt')
        for old in events.GetContents():
            old.Delete()
        if disturbed:
            event: Any = events.CreateObject('EvtParam', 'Mechanical reference step')
            event.p_target = controller
            event.time = .1
            event.variable = 'dp'
            event.value = '.005'
        else:
            pass
        result: Any = app.GetFromStudyCase('ElmRes')
        result.Clear()
        bus: Any = machine.bus1.GetParent()
        signals: tuple = (('p_mw', machine, 'm:P:bus1'), ('q_mvar', machine, 'm:Q:bus1'), ('voltage_pu', bus, 'm:u'), ('speed', machine, 's:xspeed'), ('rradd', machine, 's:rradd'), ('controller_rradd', controller, 's:rradd'), ('controller_speed', controller, 's:speed'))
        for name, obj, variable in signals:
            result.AddVariable(obj, variable)
        inc.p_resvar = result
        app.GetOutputWindow().Clear()
        run: dict = dict(disturbance=disturbed, lf=load_flow.Execute())
        run['inc'] = inc.Execute()
        if run['inc'] == 0:
            if not disturbed:
                command: Any = app.GetFromStudyCase('ComExport')
                command.dgsVer = 'V7.00'
                command.dgsFormat = 'ASCII File'
                command.pPer = definition
                command.addoptions = '/external'
                command.fFile = str((output / (label + '.dgs')).resolve())
                report['export_code'] = command.Execute()
                report['sha256'] = hashlib.sha256((output / (label + '.dgs')).read_bytes()).hexdigest()
            else:
                pass
            simulation: Any = app.GetFromStudyCase('ComSim')
            simulation.tstop = .4
            run['sim'] = simulation.Execute()
            if run['sim'] == 0:
                app.ResLoadData(result)
                indices: list[int] = list(app.ResGetIndex(result, obj, variable) for name, obj, variable in signals)
                run['indices'] = indices
                if min(indices) >= 0:
                    filename: str = label + '_' + ('step' if disturbed else 'baseline') + '_powerfactory.csv'
                    with (output / filename).open('w', newline='') as stream:
                        writer: Any = csv.writer(stream)
                        writer.writerow(['time_s'] + list(name for name, obj, variable in signals))
                        for index in range(app.ResGetValueCount(result, 0)):
                            writer.writerow([app.ResGetData(result, index, -1)[1]] + list(app.ResGetData(result, index, column)[1] for column in indices))
                    run['trace'] = filename
                else:
                    pass
                app.ResReleaseData(result)
            else:
                pass
        else:
            pass
        run['messages'] = app.GetOutputWindow().GetContent()
        report['runs'].append(run)
    return report


def main() -> None:
    """Collect native contracts on copies and restore the previously active project.

    :return: None.
    """
    root: Path = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
    dll: Any = os.add_dll_directory(str(root))
    sys.path.insert(0, str(root / 'Python/3.12'))
    pf: Any = importlib.import_module('powerfactory')
    app: Any = pf.GetApplicationExt('PC')
    original: Any = app.GetActiveProject()
    original_case: Any = app.GetActiveStudyCase()
    output: Path = Path('output')
    output.mkdir(exist_ok=True)
    report: dict = dict(cases=list())
    try:
        user: Any = app.GetCurrentUser()
        source: Any = next(p for p in user.GetContents('*.IntPrj') if p.loc_name == 'VeraGrid Native ElmAsm 20261113')
        for motor in (0, 1):
            for cage in (0,):
                for displacement in (0,):
                    label: str = 'rradd_var_m' + str(motor) + '_c' + str(cage) + '_d' + str(displacement)
                    project: Any = user.AddCopy(source, 'VG resistance ' + label)
                    project.Activate()
                    project.GetContents('*.IntCase', 1)[0].Activate()
                    report['cases'].append(record_case(app, user, project, motor, cage, displacement, label, output))
                    (output / 'manifest.json').write_text(json.dumps(report, indent=2))
    except Exception as error:
        report['error'] = str(error)
        report['traceback'] = traceback.format_exc()
        report['messages'] = app.GetOutputWindow().GetContent()
    finally:
        if original is not None:
            original.Activate()
            if original_case is not None:
                original_case.Activate()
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
