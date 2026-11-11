"""Create a dedicated two-bus native Genstat protection validation project."""
import os,sys,json
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
print('Starting engine',flush=True)
app=powerfactory.GetApplicationExt();report={}
print('Engine ready',flush=True)
try:
 user=app.GetCurrentUser();name='VeraGrid Genstat Protection Bench 20261110'
 found=[p for p in user.GetContents('*.IntPrj') if p.loc_name==name[:40]]
 project=found[0] if found else user.CreateObject('IntPrj',name)
 print('Project ready',project.loc_name,flush=True)
 project.Activate()
 print('Project active',flush=True)
 study=app.GetProjectFolder('study');cases=study.GetContents('*.IntCase');case=cases[0] if cases else study.CreateObject('IntCase','Genstat protection')
 print('Case ready',flush=True)
 case.Activate();netdata=app.GetProjectFolder('netdat');nets=netdata.GetContents('*.ElmNet');net=nets[0] if nets else netdata.CreateObject('ElmNet','Bench')
 net.Activate()
 def obj(parent,cls,name):
  old=parent.GetContents(name+'.'+cls)
  return old[0] if old else parent.CreateObject(cls,name)
 b1=obj(net,'ElmTerm','Grid bus');b2=obj(net,'ElmTerm','Generator bus');b1.uknom=110.;b2.uknom=110.
 def cubic(bus,name):return obj(bus,'StaCubic',name)
 grid=obj(net,'ElmXnet','Grid');grid.bus1=cubic(b1,'grid');grid.usetp=1.;grid.snss=10000.;grid.snssmin=10000.
 typ=obj(app.GetProjectFolder('equip'),'TypLne','Bench line');typ.uline=110.;typ.sline=1.;typ.rline=.1;typ.xline=1.;typ.bline=0.
 line=obj(net,'ElmLne','Line');line.bus1=cubic(b1,'line');line.bus2=cubic(b2,'line');line.typ_id=typ;line.dline=10.
 gen=obj(net,'ElmGenstat','Generator');gen.bus1=cubic(b2,'generator');gen.sgn=25.;gen.ngnum=1;gen.pgini=5.;gen.qgini=1.;gen.av_mode='constq';gen.umin=.2;gen.uonthr=.3;gen.Tondelay=.1;gen.uk=10.;gen.Pcu=0.;gen.iDelay=0
 events=app.GetFromStudyCase('IntEvt')
 for e in events.GetContents():e.Delete()
 for time,kind in [(.05,0),(.1,4),(.15,0),(.17,4)]:
  event=events.CreateObject('EvtShc','Fault '+str(time));event.p_target=b2;event.time=time;event.i_shc=kind
  if kind==0:event.R_f=0.;event.X_f=0.
 results=app.GetFromStudyCase('ElmRes');results.Clear()
 signals=[(gen,'m:P:bus1'),(gen,'m:Q:bus1'),(b2,'m:u'),(gen,'m:I:bus1')]
 for o,var in signals:results.AddVariable(o,var)
 print('Network and events ready',flush=True)
 definition_name='VeraGrid Genstat Bench Export'
 found=[folder for folder in user.GetContents('*.IntFolder') if folder.loc_name==definition_name]
 definition=found[0] if found else user.AddCopy(next(folder for folder in user.GetContents('*.IntFolder') if folder.loc_name=='VeraGrid DGS Dynamic Export 20261109'),definition_name)
 monitor=next(m for m in definition.GetContents('*.IntMon') if m.classnm=='ElmGenstat')
 monitor.vars=list(dict.fromkeys(list(monitor.vars)+['e:'+f for f in ['iSimModel','iDelay','Tdelay','umin','uonthr','Tondelay','uk','Pcu','bus1']]))
 for model in [1,2,4]:
  print('Model',model,flush=True)
  gen.iSimModel=model;app.GetOutputWindow().Clear()
  ldf=app.GetFromStudyCase('ComLdf').Execute()
  export=app.GetFromStudyCase('ComExport');export.dgsVer='V7.00';export.dgsFormat='ASCII File';export.pPer=definition;export.addoptions='/external';export.fFile=str((out/('genstat_bench_model_'+str(model)+'.dgs')).resolve())
  export_code=export.Execute()

  inc=app.GetFromStudyCase('ComInc');inc.iopt_sim='rms';inc.tstart=0.;inc.dtgrd=.001;inc.p_resvar=results
  print('Load flow',ldf,flush=True)
  init=inc.Execute();print('Initialized',init,flush=True);sim=app.GetFromStudyCase('ComSim');sim.tstop=.32;code=sim.Execute() if init==0 else None
  record={'model':model,'export_code':export_code,'load_flow_code':ldf,'initialization_code':init,'simulation_code':code,'messages':app.GetOutputWindow().GetContent()}
  if code==0:
   app.ResLoadData(results)
   columns=[app.ResGetIndex(results,o,var) for o,var in signals]
   rows=app.ResGetValueCount(results,0)
   record['columns']=['time','P_MW','Q_Mvar','voltage_pu','current_kA']
   record['samples']=[[app.ResGetData(results,i,-1)[1]]+[app.ResGetData(results,i,col)[1] for col in columns] for i in range(rows)]
  report[str(model)]=record
except Exception as e:
 report['error']=type(e).__name__+': '+str(e)
finally:
 (out/'genstat_dynamic_reference.json').write_text(json.dumps(report,indent=2));del app
