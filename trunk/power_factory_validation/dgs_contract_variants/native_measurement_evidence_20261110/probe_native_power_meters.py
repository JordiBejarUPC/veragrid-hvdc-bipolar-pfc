import os,sys,json,traceback
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
app=powerfactory.GetApplicationExt();r={};original=app.GetActiveProject();oldcase=app.GetActiveStudyCase()
try:
 user=app.GetCurrentUser();p=next(o for o in user.GetContents('*.IntPrj') if o.loc_name=='VeraGrid DGS Genstat Options 20261110');p.Activate();case=next(c for c in p.GetContents('*.IntCase',1) if c.loc_name=='CtrlQ_Pmed_ascendente');case.Activate()
 app.GetFromStudyCase('ComLdf').Execute();app.GetFromStudyCase('ComInc').Execute()
 r['meters']=[]
 for o in app.GetCalcRelevantObjects('*.StaPqmea'):
  row={'name':o.loc_name,'fields':{}}
  for f in ['i_mode','i_orient','Snom','pcubic','s:p','s:q','m:P','m:Q','c:p','c:q']:
   try:row['fields'][f]={'value':str(o.GetAttribute(f)),'description':o.GetAttributeDescription(f),'unit':o.GetAttributeUnit(f)}
   except Exception:pass
  r['meters'].append(row)

except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
finally:
 if original:
  original.Activate()
  if oldcase:oldcase.Activate()
 (out/'links.json').write_text(json.dumps(r,indent=2));del app
