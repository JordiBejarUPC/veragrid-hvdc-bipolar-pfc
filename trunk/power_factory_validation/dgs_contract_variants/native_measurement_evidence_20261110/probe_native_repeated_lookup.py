import os,sys,json,traceback
from pathlib import Path
root=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024');out=Path('output');out.mkdir(exist_ok=True)
dll=os.add_dll_directory(str(root));sys.path.insert(0,str(root/'Python'/'3.12'));import powerfactory
print('Connecting',flush=True);app=powerfactory.GetApplicationExt();r={};original=app.GetActiveProject();oldcase=app.GetActiveStudyCase()
try:
 user=app.GetCurrentUser();p=next(o for o in user.GetContents('*.IntPrj') if o.loc_name=='VeraGrid DGS Fixtures nine_bus 20261109');p.Activate();case=next(c for c in p.GetContents('*.IntCase',1) if c.loc_name=='06- Three Cycles IEEE Type 3 SCPT');case.Activate()
 model=next(o for o in app.GetCalcRelevantObjects('*.ElmDsl') if o.loc_name=='SCPT');typ=model.typ_id
 saved_eq=list(typ.sAddEquat);saved_params=list(typ.sAddParam);saved_matrix=model.matrix
 typ.sAddParam=saved_params+['array_probe'];model.matrix=[[4.,0.],[0.,1.],[0.,0.],[1.,2.],[1.,3.]]
 r['samples']=[]
 for value in [-.001,0.,.001,.999,1.,1.001]:
  print('Sample',value,flush=True)
  typ.sAddEquat=[('inc(Ki1)=lapprox('+repr(value)+',array_probe)') if line.strip().startswith('inc(Ki1)') else line for line in saved_eq]
  app.GetOutputWindow().Clear();code=app.GetFromStudyCase('ComInc').Execute()
  row={'x':value,'code':code,'messages':app.GetOutputWindow().GetContent()[-6:]}
  try:row['value']=model.GetAttribute('s:Ki1')
  except Exception as e:row['error']=str(e)
  r['samples'].append(row)
except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
finally:
 if 'saved_eq' in locals():typ.sAddEquat=saved_eq;typ.sAddParam=saved_params;model.matrix=saved_matrix
 if original:
  original.Activate()
  if oldcase:oldcase.Activate()
 (out/'lookup_active.json').write_text(json.dumps(r,indent=2));del app
