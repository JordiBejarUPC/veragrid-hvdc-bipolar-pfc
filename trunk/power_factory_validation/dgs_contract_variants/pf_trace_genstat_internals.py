"""Record native Genstat baselines and disturbances on copied study cases.

Only dedicated VeraGrid fixture cases are copied. Source cases and model
parameters remain unchanged. Results, exact DGS inputs, and event metadata are
written to output/ for download through the compute API.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

root = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
out = Path('output'); out.mkdir(exist_ok=True)
dll = os.add_dll_directory(str(root))
sys.path.insert(0, str(root / 'Python' / '3.12'))
import powerfactory

app = powerfactory.GetApplicationExt()
original_project, original_case = app.GetActiveProject(), app.GetActiveStudyCase()
report = {'powerfactory_version': '24.0.2.0', 'step_s': .001, 'stop_s': 1., 'cases': []}
try:
    user = app.GetCurrentUser()
    project = next(p for p in user.GetContents('*.IntPrj')
                   if p.loc_name == 'VeraGrid DGS Genstat Options 20261110')
    project.Activate()
    definition = next(folder for folder in user.GetContents('*.IntFolder')
                      if folder.loc_name == 'VeraGrid DGS Complete Graph Export')
    source_cases = project.GetContents('*.IntCase', 1)
    configurations = [
        ('voltage_dip', 'CtrlVQ_Pmax_ascendente', 'fault'),
    ]
    for label, source_name, kind in configurations:
        row = {'label': label, 'source_case': source_name, 'runs': []}
        report['cases'].append(row)
        try:
            source_case = next(c for c in source_cases if c.loc_name == source_name)
            source_case.Activate()
            case = source_case.GetParent().AddCopy(source_case, 'VG trajectory ' + label + ' 20261110')
            case.Activate(); row['copied_case'] = case.loc_name
            events = app.GetFromStudyCase('IntEvt')
            for event in events.GetContents():
                event.Delete()
            generator = next(g for g in app.GetCalcRelevantObjects('*.ElmGenstat')
                             if g.loc_name == 'AMD_PV_Converter_CT_EQ')
            poi = next(b for b in app.GetCalcRelevantObjects('*.ElmTerm')
                       if b.loc_name == 'PC_AMD_34.5')
            generator_bus = generator.bus1.GetParent()
            controller = next(d for d in app.GetCalcRelevantObjects('*.ElmDsl')
                              if d.loc_name == 'Common_Model_ PPC_FINAL')
            pq_meter = next(m for m in app.GetCalcRelevantObjects('*.StaPqmea')
                            if m.loc_name == 'medicion POI')
            inc = app.GetFromStudyCase('ComInc')
            inc.iopt_sim = 'rms'; inc.tstart = 0.; inc.dtgrd = .001
            row['initialization_settings'] = {}
            for name in ['iopt_sim', 'iopt_net', 'dtgrd', 'dtmin', 'dtmax', 'iopt_adapt']:
                try:
                    row['initialization_settings'][name] = inc.GetAttribute(name)
                except Exception:
                    pass
            signals = [
                ('generator_p_mw', generator, 'm:P:bus1'),
                ('generator_q_mvar', generator, 'm:Q:bus1'),
                ('generator_voltage_pu', generator_bus, 'm:u'),
                ('poi_voltage_pu', poi, 'm:u'),
                ('poi_p_pu', pq_meter, 's:p'),
                ('poi_q_pu', pq_meter, 's:q'),
                ('q_reference_pu', controller, 's:SP_QPID'),
                ('v_reference_pu', controller, 's:SP_VPID'),
                ('plant_q_command_pu', controller, 's:QTOT_INV'),
                ('plant_p_command_pu', controller, 's:PTOT_INV'),
            ]
            for objname, names in [
                ('Common_Model_ PPC_FINAL', ['MX_V','MX_V_FILT','E_V','E_Q','SP_VPID','SP_VPID_LIM','QTOT_INV1','QTOT_INV2','QTOT_INV3','QTOT_INV4','QTOT_INV_RAW','xv','xq']),
                ('idq_lim', ['u_meas','ux1','id','iq','id_ref','iq_ref','VRT_Flag','VRT_Flag1','diq_VRT','LVRT_FLAG','VRT_FLAG_0','u_Freeze','up','set_fl','reset_fl']),
                ('PQ_ctrl', ['u_meas','id','iq','P_meas','Q_meas','Pref','Qref']),
            ]:
                obj = next(d for d in app.GetCalcRelevantObjects('*.ElmDsl') if d.loc_name == objname)
                for name in names:
                    try:
                        signals.append((objname + '__' + name, obj, 's:' + name))
                    except Exception:
                        pass
            row['signals'] = [{'name': name, 'object': obj.GetFullName(), 'variable': var}
                              for name, obj, var in signals]
            row['event'] = ({'kind': 'parameter', 'time_s': .1, 'variable': 'SP_QPID', 'value': .14,
                             'object': controller.loc_name}
                            if kind == 'reference' else
                            {'kind': 'three_phase_fault', 'time_s': .1, 'clear_s': .2,
                             'r_ohm': 0., 'x_ohm': 8., 'bus': poi.loc_name,
                             'bus_kv': poi.uknom})
            for mode in ['baseline', 'disturbance']:
                for event in events.GetContents():
                    event.Delete()
                if mode == 'disturbance':
                    if kind == 'reference':
                        event = events.CreateObject('EvtParam', 'VG Q reference step')
                        event.p_target = controller; event.time = .1
                        event.variable = 'SP_QPID'; event.value = '0.14'
                    else:
                        for time, fault_kind in [(.1, 0), (.2, 4)]:
                            event = events.CreateObject('EvtShc', 'VG fault ' + str(time))
                            event.p_target = poi; event.time = time; event.i_shc = fault_kind
                            if fault_kind == 0:
                                event.R_f = 0.; event.X_f = 8.
                result = app.GetFromStudyCase('ElmRes'); result.Clear()
                for _, obj, var in signals:
                    result.AddVariable(obj, var)
                inc.p_resvar = result
                app.GetOutputWindow().Clear()
                lf = app.GetFromStudyCase('ComLdf').Execute()
                initialization = inc.Execute() if lf == 0 else None
                run = {'mode': mode, 'load_flow_code': lf, 'initialization_code': initialization}
                row['runs'].append(run)
                if lf != 0 or initialization != 0:
                    raise RuntimeError('Native load flow/initialization failed')
                if mode == 'baseline':
                    export = app.GetFromStudyCase('ComExport')
                    export.dgsVer = 'V7.00'; export.dgsFormat = 'ASCII File'
                    export.pPer = definition; export.addoptions = '/external'
                    filename = label + '.dgs'; export.fFile = str((out / filename).resolve())
                    code = export.Execute(); row['export_code'] = code; row['dgs_file'] = filename
                    if code != 0:
                        raise RuntimeError('Native DGS export failed')
                    row['sha256'] = hashlib.sha256((out / filename).read_bytes()).hexdigest()
                sim = app.GetFromStudyCase('ComSim'); sim.tstop = 1.
                code = sim.Execute(); run['simulation_code'] = code
                run['messages'] = app.GetOutputWindow().GetContent()
                if code != 0:
                    raise RuntimeError('Native simulation failed')
                app.ResLoadData(result)
                indices = [app.ResGetIndex(result, obj, var) for _, obj, var in signals]
                valid = [i for i, index in enumerate(indices) if index >= 0]
                selected_signals = [signals[i] for i in valid]
                indices = [indices[i] for i in valid]
                count = app.ResGetValueCount(result, 0)
                filename = label + '_' + mode + '_powerfactory.csv'
                with (out / filename).open('w', newline='') as stream:
                    writer = csv.writer(stream); writer.writerow(['time_s'] + [name for name, _, _ in selected_signals])
                    for index in range(count):
                        values = [app.ResGetData(result, index, -1)[1]]
                        values.extend(app.ResGetData(result, index, column)[1] for column in indices)
                        writer.writerow(values)
                run.update(file=filename, samples=count)
                print(label, mode, 'samples', count, flush=True)
                app.ResReleaseData(result)
        except Exception as error:
            row.update(error=str(error), traceback=traceback.format_exc())
            print(label, 'ERROR', error, flush=True)
except Exception as error:
    report.update(error=str(error), traceback=traceback.format_exc())
finally:
    if original_project:
        original_project.Activate()
        if original_case:
            original_case.Activate()
    (out / 'internal_manifest.json').write_text(json.dumps(report, indent=2))
    del app
