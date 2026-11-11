import os,sys,json,traceback
from pathlib import Path
import powerfactory
app=powerfactory.GetApplicationExt(); original_project=app.GetActiveProject();original_case=app.GetActiveStudyCase();report={}
try:
 user=app.GetCurrentUser();project=next(p for p in user.GetContents('*.IntPrj') if p.loc_name=='VeraGrid Genstat PPC Matrix 20261110');project.Activate()
 case=next(c for c in project.GetContents('*.IntCase',1) if c.loc_name=='VG trajectory ppc_mode3_source1_delay0_v');case.Activate()
 report['project']=project.GetFullName();report['case']=case.GetFullName();report['load_flow_code']=app.GetFromStudyCase('ComLdf').Execute();report['objects']=[]
 attrs=['outserv','uknom','m:u','m:phiu','m:P:bus1','m:Q:bus1','m:P:bus2','m:Q:bus2','nntap','ntrnum','nlnum','dline','plini','qlini','scale0','pgini','qgini','ngnum','usetp','phisetp','R1','X1','ushnm','qtotn','ncapa','ncapx','iswitch','i_ctrl','i_recap','iopt_pq','aP','bP','aQ','bQ']
 type_attrs=['strn','utrn_h','utrn_l','uktr','pcutr','pfe','curmg','dutap','ntpmn','ntpmx','nntap0','tap_side','phitr','rline','xline','bline','gline','uline','rline0','xline0','bline0']
 for cls in ['ElmTerm','ElmLne','ElmTr2','ElmCoup','ElmShnt','ElmVac','ElmXnet','ElmLod','ElmGenstat']:
  for obj in app.GetCalcRelevantObjects('*.'+cls):
   row={'class':cls,'name':obj.loc_name,'path':obj.GetFullName(),'attributes':{}}
   for key in attrs:
    try:
     value=obj.GetAttribute(key)
     if isinstance(value,(str,int,float,bool)) or value is None:row['attributes'][key]=value
    except Exception:pass
   try:
    typ=obj.typ_id
    if typ:
     row['type_name']=typ.loc_name;row['type_attributes']={}
     for key in type_attrs:
      try:row['type_attributes'][key]=typ.GetAttribute(key)
      except Exception:pass
   except Exception:pass
   report['objects'].append(row)
except Exception as e:report.update(error=str(e),traceback=traceback.format_exc())
finally:
 if original_project:
  original_project.Activate()
  if original_case:original_case.Activate()
 out=Path('output');out.mkdir(exist_ok=True);(out/'static_snapshot.json').write_text(json.dumps(report,indent=2));del app
