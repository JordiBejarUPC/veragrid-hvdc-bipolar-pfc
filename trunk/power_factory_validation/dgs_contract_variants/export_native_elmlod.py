"""Export and simulate isolated native ElmLod/TypLod variants in PowerFactory 2024.

Only the dedicated copied VeraGrid ElmLod bench is changed. Original project
and study case are restored. No original project models are edited.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

root = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
dll = os.add_dll_directory(str(root))
sys.path.insert(0, str(root/'Python/3.12'))
import powerfactory
out = Path('output'); out.mkdir(exist_ok=True)
app = powerfactory.GetApplicationExt('PC')
original_project, original_case = app.GetActiveProject(), app.GetActiveStudyCase()
report = {'powerfactory_version':'24.0.2.0', 'files':[]}
try:
    user = app.GetCurrentUser()
    project = next(p for p in user.GetContents('*.IntPrj') if p.loc_name == 'VeraGrid ElmLod Bench 20261110')
    project.Activate(); case = project.GetContents('*.IntCase',1)[0]; case.Activate()
    load = app.GetCalcRelevantObjects('*.ElmLod')[0]; typ = load.typ_id
    bus = load.bus1.GetParent()
    load.plini = 10.; load.qlini = 3.; load.scale0 = 1.
    net = load.GetParent()
    sources = app.GetCalcRelevantObjects('*.ElmVac')
    if not sources:
        ext = app.GetCalcRelevantObjects('*.ElmXnet')[0]; sourcebus = ext.bus1.GetParent()
        source = net.CreateObject('ElmVac', 'Voltage source')
        source.bus1 = sourcebus.CreateObject('StaCubic','Voltage source cubicle')
        source.itype = 0; source.usetp = .97; source.R1 = 0.; source.X1 = 0.
        ext.Delete()
    else: source = sources[0]
    source.Unom = source.bus1.GetParent().uknom
    definition_name = 'VeraGrid ElmLod Export 20261110'
    found = [f for f in user.GetContents('*.IntFolder') if f.loc_name == definition_name]
    definition = found[0] if found else user.AddCopy(next(f for f in user.GetContents('*.IntFolder') if f.loc_name == 'VeraGrid Genstat Bench Export'), definition_name)
    fields = ['lodst','loddy','i_nln','systp','phtech','t1','tpu','tqu','tpf','tqf','kpf','kqf','udmin','udmax','aP','bP','kpu0','kpu1','kpu','aQ','bQ','kqu0','kqu1','kqu']
    monitor_fields = {
        'TypLod': fields,
        'ElmLod':['loc_name','fold_id','typ_id','outserv','plini','qlini','scale0','phtech','i_sym','mode_inp'],
        'ElmVac':['loc_name','fold_id','outserv','itype','Unom','usetp','phisetp','R1','X1','f0'],
    }
    for cls, attrs in monitor_fields.items():
        matches = [m for m in definition.GetContents('*.IntMon') if m.classnm == cls]
        mon = matches[0] if matches else definition.CreateObject('IntMon',cls)
        mon.classnm=cls; mon.iopt_all=1
        target = typ if cls=='TypLod' else load if cls=='ElmLod' else source
        mon.vars = ['e:'+f for f in attrs if target.HasAttribute(f)]
    for mon in definition.GetContents('*.IntMon'):
        if mon.classnm=='ElmLne': mon.vars=[v for v in mon.vars if not v.startswith('c:')]
    base = dict(lodst=0,i_nln=1,t1=0.,tpu=0.,tqu=0.,tpf=0.,tqf=0.,kpf=0.,kqf=0.,udmin=.8,udmax=1.2,
                aP=0.,bP=0.,kpu0=0.,kpu1=1.,kpu=0.,aQ=0.,bQ=0.,kqu0=0.,kqu1=1.,kqu=0.)
    configs = [
        ('typeless',None), ('static_typed',dict(lodst=100)),
        ('constant_power',{}), ('constant_current',dict(kpu=1.,kqu=1.)),
        ('constant_impedance',dict(kpu=2.,kqu=2.)),
        ('mixed_zip',dict(aP=.2,bP=.3,kpu0=2.,kpu1=1.,aQ=.4,bQ=.1,kqu0=2.,kqu1=1.)),
        ('split_pq',dict(kpu=1.3,kqu=2.7)),
        ('mixed_static_dynamic',dict(lodst=40,kpu=0.,kqu=1.)),
        ('linear',dict(i_nln=0,kpu=1.3,kqu=2.7)),
        ('linear_delay',dict(i_nln=0,kpu=1.3,kqu=2.7,t1=.05)),
        ('linear_lead_lag',dict(i_nln=0,kpu=1.3,kqu=2.7,t1=.05,tpu=.02,tqu=.03)),
        ('nonlinear_delay',dict(i_nln=1,kpu=1.3,kqu=2.7,t1=.05)),
        ('nonlinear_lead_lag',dict(i_nln=1,kpu=1.3,kqu=2.7,t1=.05,tpu=.02,tqu=.03)),
        ('nonlinear_frequency',dict(i_nln=2,kpu=1.3,kqu=2.7,kpf=1.2,kqf=-.8,t1=.05,tpf=.02,tqf=.01)),
        ('regulated',dict(i_nln=3,t1=.1)),
        ('low_voltage',dict(udmin=.95)), ('high_voltage',dict(udmax=1.05)),
    ]
    report['selector_description'] = typ.GetAttributeDescription('i_nln')
    events = app.GetFromStudyCase('IntEvt')
    for label, settings in configs:
        row = {'file':'load_'+label+'.dgs','label':label}; report['files'].append(row)
        try:
            load.typ_id = typ if settings is not None else None
            for f,v in base.items(): typ.SetAttribute(f,v)
            for f,v in (settings or {}).items():typ.SetAttribute(f,v)
            row['parameters'] = {f:typ.GetAttribute(f) for f in fields} if settings is not None else None
            for event in events.GetContents(): event.Delete()
            for instant, kind in [(.1,0),(.2,4)]:
                event = events.CreateObject('EvtShc','Fault '+str(instant))
                event.p_target=bus; event.time=instant; event.i_shc=kind
                if kind==0: event.R_f=0.; event.X_f=50.
            row['event'] = {'kind':'three_phase_fault','time_s':.1,'clear_s':.2,'r_ohm':0.,'x_ohm':50.,'bus':bus.loc_name}
            result = app.GetFromStudyCase('ElmRes');result.Clear()
            signals=[('load_p_mw',load,'m:P:bus1'),('load_q_mvar',load,'m:Q:bus1'),('voltage_pu',bus,'m:u')]
            for _,obj,var in signals:result.AddVariable(obj,var)
            inc=app.GetFromStudyCase('ComInc');inc.iopt_sim='rms';inc.tstart=0.;inc.dtgrd=.001;inc.iopt_adapt=0;inc.p_resvar=result
            app.GetOutputWindow().Clear()
            row['native_load_flow_code']=app.GetFromStudyCase('ComLdf').Execute()
            row['native_initialization_code']=inc.Execute() if row['native_load_flow_code']==0 else None
            row['initialization_messages']=app.GetOutputWindow().GetContent()
            if row['native_initialization_code']!=0: raise RuntimeError('Native initialization failed')
            command=app.GetFromStudyCase('ComExport');command.dgsVer='V7.00';command.dgsFormat='ASCII File';command.pPer=definition;command.addoptions='/external';command.fFile=str((out/row['file']).resolve())
            app.GetOutputWindow().Clear();row['code']=command.Execute();row['export_messages']=app.GetOutputWindow().GetContent()
            if row['code']!=0:raise RuntimeError('Native export failed')
            row['sha256']=hashlib.sha256((out/row['file']).read_bytes()).hexdigest()
            app.GetOutputWindow().Clear()
            sim=app.GetFromStudyCase('ComSim');sim.tstop=.4;row['simulation_code']=sim.Execute();row['simulation_messages']=app.GetOutputWindow().GetContent()
            if row['simulation_code']!=0:raise RuntimeError('Native simulation failed')
            app.ResLoadData(result);columns=[app.ResGetIndex(result,obj,var) for _,obj,var in signals]
            if min(columns)<0:raise RuntimeError('Missing native result channels')
            row['trace']='load_'+label+'.csv'
            with (out/row['trace']).open('w',newline='') as stream:
                writer=csv.writer(stream);writer.writerow(['time_s']+[n for n,_,_ in signals])
                for i in range(app.ResGetValueCount(result,0)):
                    writer.writerow([app.ResGetData(result,i,-1)[1]]+[app.ResGetData(result,i,j)[1] for j in columns])
            app.ResReleaseData(result)
            with (out/row['trace']).open(newline='') as stream:
                voltage=[float(r['voltage_pu']) for r in csv.DictReader(stream)]
            row['voltage_excursion_pu']=max(voltage)-min(voltage)
            if row['voltage_excursion_pu'] < .02:
                raise RuntimeError('Native disturbance had no measurable voltage effect')
            print(label,'OK',flush=True)
        except Exception as e:
            row.update(error=str(e),traceback=traceback.format_exc());print(label,'ERROR',str(e),flush=True)
        (out/'manifest.json').write_text(json.dumps(report,indent=2))
except Exception as e:report.update(error=str(e),traceback=traceback.format_exc())
finally:
    if original_project:
        original_project.Activate()
        if original_case:original_case.Activate()
    (out/'manifest.json').write_text(json.dumps(report,indent=2));del app
