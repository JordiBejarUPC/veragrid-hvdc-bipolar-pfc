import os,sys,json
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
app=powerfactory.GetApplicationExt();results=[]
try:
 user=app.GetCurrentUser(); project=next(p for p in user.GetContents('*.IntPrj') if p.loc_name.startswith('VeraGrid DGS Fixtures nine_bus 20261109'));assert project.Activate()==0
 original=app.GetActiveStudyCase()
 try:
  for prefix in ['04-','08-']:
   case=next(c for c in project.GetContents('*.IntCase',1) if c.loc_name.startswith(prefix));assert case.Activate()==0
   app.GetOutputWindow().Clear(); record={'case':case.loc_name}
   record['load_flow_code']=app.GetFromStudyCase('ComLdf').Execute()
   inc=app.GetFromStudyCase('ComInc');record['initialization_code']=inc.Execute()
   record['machines']=[]
   for obj in app.GetCalcRelevantObjects('*.ElmSym'):
    values={}
    for f in ['m:P:bus1','m:Q:bus1','s:pt','s:ve','s:xspeed','s:speed','s:phi','s:ut','s:te','s:xmdm']:
     if obj.HasAttribute(f):values[f]=obj.GetAttribute(f)
    record['machines'].append({'name':obj.loc_name,'values':values})
   record['messages']=app.GetOutputWindow().GetContent();results.append(record)
 finally:
  if original:original.Activate()
finally:
 (out/'avr_initialization_reference.json').write_text(json.dumps(results,indent=2));del app
