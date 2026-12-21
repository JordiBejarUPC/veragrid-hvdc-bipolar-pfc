"""Export previously untested native study cases from dedicated fixture projects."""
import os,sys,json,hashlib
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
app=powerfactory.GetApplicationExt();report={'files':[],'ok':False,'powerfactory_version':'24.0.2.0','dgs_version':'7.0'}
try:
 user=app.GetCurrentUser();original_project=app.GetActiveProject();original_case=app.GetActiveStudyCase()
 definition_name='VeraGrid DGS Complete Graph Export'
 found=[o for o in user.GetContents('*.IntFolder') if o.loc_name==definition_name]
 source=next(o for o in user.GetContents('*.IntFolder') if o.loc_name=='VeraGrid DGS Validation Export')
 definition=found[0] if found else user.AddCopy(source,definition_name)
 additions={'ElmDsl':['matrix','matrix2'],'ElmGenstat':['iSimModel','iDelay','Tdelay','umin','uonthr','Tondelay','uk','Pcu','bus1']}
 for kind,fields in additions.items():
  mon=next(m for m in definition.GetContents('*.IntMon') if m.classnm==kind)
  mon.vars=list(dict.fromkeys(list(mon.vars)+['e:'+f for f in fields]))
 for kind,fields in {
  'BlkDiv':['loc_name','fold_id'],
  'BlkSwt':['loc_name','fold_id','iNeg'],
  'StaPqmea':['loc_name','fold_id','pcubic','outserv','i_mode','i_orient','Snom','nominalFreq'],
  'ElmPhi__pll':['loc_name','fold_id','pbusbar','outserv','Kp','Ki'],
 }.items():
  matches=[m for m in definition.GetContents('*.IntMon') if m.classnm==kind]
  mon=matches[0] if matches else definition.CreateObject('IntMon',kind)
  mon.classnm=kind;mon.vars=['e:'+field for field in fields]
 for kind,fields in {'ElmVac':['usetp','phisetp','R1','X1']}.items():
  mon=next(m for m in definition.GetContents('*.IntMon') if m.classnm==kind)
  mon.vars=list(dict.fromkeys(list(mon.vars)+['e:'+f for f in fields]))
 mon=next(m for m in definition.GetContents('*.IntMon') if m.classnm=='ElmGenstat')
 mon.vars=list(dict.fromkeys(list(mon.vars)+['m:P:bus1','m:Q:bus1']))
 cases=[
  ('VeraGrid DGS Genstat Options 20261110','CtrlQ_Pmed_ascendente','genstat_reactive_complete.dgs'),
  ('VeraGrid DGS Genstat Options 20261110','CtrlVQ_Pmax_ascendente','genstat_voltage_reactive_complete.dgs'),
 ]
 for project_name,case_name,filename in cases:
  project=next(o for o in user.GetContents('*.IntPrj') if o.loc_name==project_name)
  project.Activate();case=next(c for c in project.GetContents('*.IntCase',1) if c.loc_name==case_name);case.Activate()
  print('Exporting',filename,flush=True)
  app.GetOutputWindow().Clear();lf=app.GetFromStudyCase('ComLdf').Execute();lf_messages=app.GetOutputWindow().GetContent()
  app.GetOutputWindow().Clear();inc=app.GetFromStudyCase('ComInc').Execute() if lf==0 else None;inc_messages=app.GetOutputWindow().GetContent()
  command=app.GetFromStudyCase('ComExport');command.dgsVer='V7.00';command.dgsFormat='ASCII File';command.pPer=definition;command.addoptions='/external';command.fFile=str((out/filename).resolve())
  app.GetOutputWindow().Clear();code=command.Execute();messages=app.GetOutputWindow().GetContent()
  record={'file':filename,'native_meter_counts':{cls:len(app.GetCalcRelevantObjects('*.'+cls)) for cls in ['StaPqmea','StaVmea','ElmPhi__pll']},'project':project.loc_name,'study_case':case.loc_name,'code':code,'native_load_flow_code':lf,'native_initialization_code':inc,
    'native_load_flow_messages':lf_messages,'native_initialization_messages':inc_messages,
    'errors':[x for x in messages if 'err ' in x.lower()],
    'warnings':[x for x in messages if 'warn' in x.lower() or 'EXPORT_' in x],
    'equipment_counts':{cls:len(app.GetCalcRelevantObjects('*.'+cls)) for cls in ['ElmSym','ElmGenstat','ElmVsc','ElmVscmono','ElmSvs','ElmDsl','ElmComp']}}
  if code==0:record['sha256']=hashlib.sha256((out/filename).read_bytes()).hexdigest()
  report['files'].append(record)
  print(filename,'export',code,'native LF',lf,'native init',inc,flush=True)
  if code!=0:raise RuntimeError('Export failed: '+filename)
 report['export_definition']={m.classnm:list(m.vars) for m in definition.GetContents('*.IntMon')}
 report['ok']=True
except Exception as error:
 report['error']=type(error).__name__+': '+str(error)
 print(report['error'],flush=True)
finally:
 if 'original_project' in locals() and original_project:
  original_project.Activate()
  if original_case:original_case.Activate()
 (out/'manifest.json').write_text(json.dumps(report,indent=2));del app
