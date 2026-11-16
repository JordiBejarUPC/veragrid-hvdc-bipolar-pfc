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


def main() -> None:
    """Export actual native command and feedback wires and a parameter step.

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
    report: dict = dict(runs=list())
    try:
        user: Any = app.GetCurrentUser()
        source: Any = next(p for p in user.GetContents('*.IntPrj') if p.loc_name == 'VeraGrid Native ElmAsm 20261113')
        project: Any = user.AddCopy(source, 'VeraGrid ASM Torque Controlled 20261113')
        project.Activate()
        project.GetContents('*.IntCase', 1)[0].Activate()
        machine: Any = app.GetCalcRelevantObjects('*.ElmAsm')[0]
        machine.i_mot = 1
        machine.idfig = 0
        machine.pmode = 0
        machine.ngnum = 1
        machine.pgini = 5.
        machine.typ_id.i_cage = 0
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
        p0: float = float(machine.GetAttribute('s:xmt'))
        w0: float = float(machine.GetAttribute('s:xspeed'))
        library: Any = project.GetContents('*.IntPrjfolder', 1)
        parent: Any = machine.typ_id.GetParent()
        controller_type: Any = parent.CreateObject('BlkDef', 'VG power droop equations')
        controller_type.sInput = ['speed']
        controller_type.sOutput = ['xmdm']
        controller_type.sParams = ['p0,dp,K,w0']
        controller_type.sAddEquat = ['xmdm=p0+dp-K*(speed-w0)', 'inc(xmdm)=p0', 'inc(speed)=w0']
        frame: Any = parent.CreateObject('BlkDef', 'VG ASM control frame')
        frame.sInput = []
        frame.sOutput = []
        machine_slot: Any = frame.CreateObject('BlkSlot', 'Induction machine')
        machine_slot.sInput = ['xmdm']
        machine_slot.sOutput = ['xspeed']
        machine_slot.filtmod = 'ElmAsm*'
        control_slot: Any = frame.CreateObject('BlkSlot', 'Power droop')
        control_slot.sInput = ['speed']
        control_slot.sOutput = ['xmdm']
        control_slot.filtmod = 'ElmDsl*'
        for name, upstream, downstream in (('xmdm', control_slot, machine_slot), ('xspeed', machine_slot, control_slot)):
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
        controller.params = [p0, 0., 1., w0]
        composite.pelm = [machine, controller]
        report['pblk'] = list(str(x) for x in composite.pblk)
        report['pelm'] = list(str(x) for x in composite.pelm)
        definition: Any = next(folder for folder in user.GetContents('*.IntFolder') if folder.loc_name == 'VeraGrid ASM Physics Export 20261113')
        asm_monitor: Any = next(m for m in definition.GetContents('*.IntMon') if m.classnm == 'ElmAsm')
        asm_fields: list[str] = list(asm_monitor.vars)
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
                event.value = '.01'
            else:
                pass
            result: Any = app.GetFromStudyCase('ElmRes')
            result.Clear()
            bus: Any = machine.bus1.GetParent()
            signals: tuple = (('p_mw', machine, 'm:P:bus1'), ('q_mvar', machine, 'm:Q:bus1'), ('voltage_pu', bus, 'm:u'), ('speed', machine, 's:xspeed'), ('pt', machine, 's:xmdm'), ('controller_pt', controller, 's:xmdm'), ('controller_speed', controller, 's:speed'))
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
                    command.fFile = str((output / 'asm_controlled.dgs').resolve())
                    report['export_code'] = command.Execute()
                    report['sha256'] = hashlib.sha256((output / 'asm_controlled.dgs').read_bytes()).hexdigest()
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
                        filename: str = 'controlled_' + ('step' if disturbed else 'baseline') + '_powerfactory.csv'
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
