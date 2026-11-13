import os,sys,json,traceback
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
app=powerfactory.GetApplicationExt();r={};original=app.GetActiveProject();oldcase=app.GetActiveStudyCase()
try:
 user=app.GetCurrentUser();p=next(o for o in user.GetContents('*.IntPrj') if o.loc_name=='VeraGrid DGS Genstat Options 20261110');p.Activate()
 r['cases']=[]
 for label in ['CtrlQ_Pmed_ascendente','CtrlVQ_Pmax_ascendente']:
  case=next(c for c in p.GetContents('*.IntCase',1) if c.loc_name==label);case.Activate()
  lf=app.GetFromStudyCase('ComLdf').Execute();inc=app.GetFromStudyCase('ComInc').Execute();row={'case':label,'lf':lf,'inc':inc,'models':[]}
  for o in app.GetCalcRelevantObjects('*.ElmDsl'):
   values={}
   for field in ['SP_QFPPID','FP_CONV','yi','o2','E_QFP','xfp','MX_Q','MX_P','QTOT_INV']:
    try:values[field]=o.GetAttribute('s:'+field)
    except Exception:pass
   if values:row['models'].append({'name':o.loc_name,'values':values})
  r['cases'].append(row)
except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
finally:
 if original:
  original.Activate()
  if oldcase:oldcase.Activate()
 (out/'switch_probe.json').write_text(json.dumps(r,indent=2));del app
