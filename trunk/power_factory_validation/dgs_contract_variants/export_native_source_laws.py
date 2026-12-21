"""Export new standalone native source laws on a changed operating point/reactor."""
import os,sys,json,hashlib
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
app=powerfactory.GetApplicationExt();report={'files':[],'ok':False,'powerfactory_version':'24.0.2.0','dgs_version':'7.0'}
try:
 user=app.GetCurrentUser();original_project=app.GetActiveProject();original_case=app.GetActiveStudyCase()
 name='VeraGrid DGS Source Laws 20261110'
 found=[p for p in user.GetContents('*.IntPrj') if p.loc_name==name]
 project=found[0] if found else user.AddCopy(next(p for p in user.GetContents('*.IntPrj') if p.loc_name.startswith('VeraGrid Genstat Protection Bench')),name)
 project.Activate()
 case=project.GetContents('*.IntCase',1)[0];case.Activate()
 source=app.GetCalcRelevantObjects('*.ElmGenstat')[0]
 source.sgn=40.;source.pgini=12.;source.qgini=-3.;source.ngnum=1;source.uk=15.;source.Pcu=50.;source.umin=.15;source.uonthr=.25;source.Tondelay=.02;source.iDelay=0
 app.GetCalcRelevantObjects('*.ElmXnet')[0].usetp=.97
 definition=next(f for f in user.GetContents('*.IntFolder') if f.loc_name=='VeraGrid Genstat Bench Export')
 for model,label in [(0,'automatic'),(1,'current'),(2,'voltage'),(3,'impedance'),(4,'power')]:
  source.iSimModel=model;filename='source_law_'+label+'.dgs';print(filename,flush=True)
  app.GetOutputWindow().Clear();lf=app.GetFromStudyCase('ComLdf').Execute();lf_messages=app.GetOutputWindow().GetContent()
  app.GetOutputWindow().Clear();inc=app.GetFromStudyCase('ComInc').Execute() if lf==0 else None;inc_messages=app.GetOutputWindow().GetContent()
  command=app.GetFromStudyCase('ComExport');command.dgsVer='V7.00';command.dgsFormat='ASCII File';command.pPer=definition;command.addoptions='/external';command.fFile=str((out/filename).resolve())
  app.GetOutputWindow().Clear();code=command.Execute();messages=app.GetOutputWindow().GetContent()
  record={'file':filename,'project':project.loc_name,'study_case':case.loc_name,'iSimModel':model,'code':code,
          'native_load_flow_code':lf,'native_initialization_code':inc,'native_load_flow_messages':lf_messages,
          'native_initialization_messages':inc_messages,'errors':[m for m in messages if 'err ' in m.lower()],
          'warnings':[m for m in messages if 'warn' in m.lower() or 'EXPORT_' in m]}
  if code==0:record['sha256']=hashlib.sha256((out/filename).read_bytes()).hexdigest()
  report['files'].append(record)
  if code!=0:raise RuntimeError('Native export failed')
 report['ok']=True
except Exception as e:
 report['error']=type(e).__name__+': '+str(e);print(report['error'],flush=True)
finally:
 if 'original_project' in locals() and original_project:
  original_project.Activate()
  if original_case:original_case.Activate()
 (out/'manifest.json').write_text(json.dumps(report,indent=2));del app
