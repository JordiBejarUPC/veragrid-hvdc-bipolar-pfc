"""Read native terminal phasors/currents for two-level modulation equations."""
import json
import os
from pathlib import Path
import sys
import traceback

ROOT=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL=os.add_dll_directory(str(ROOT))
sys.path.insert(0,str(ROOT/'Python'/'3.12'))
import powerfactory


def run():
    app=powerfactory.GetApplicationExt()
    result={'ok':False,'cases':[]}
    target=None
    original={}
    try:
        project=next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj')
                     if obj.loc_name=='VeraGrid Native HVDC_Offshore_Wind 20261')
        assert project.Activate()==0
        target=next(obj for obj in app.GetCalcRelevantObjects('*.ElmVsc') if obj.loc_name=='Conv_Onshore')
        original={field:target.GetAttribute(field) for field in ('vsctype','i_mod','i_acdc')}
        for mode in (0,1):
            target.vsctype,target.i_mod,target.i_acdc=0,mode,3
            app.GetOutputWindow().Clear()
            record={'i_mod':mode,'initialization_code':app.GetFromStudyCase('ComInc').Execute(),'values':{}}
            record['messages']=app.GetOutputWindow().GetContent()
            for field in ('Unom','Snom','Unomdc','uk','Pcu','s:Pmd','s:Pmq','s:cosref','s:sinref',
                          's:id','s:iq','s:uAC_r','s:uAC_i','s:uDC','s:yUcell',
                          'm:P:busac','m:Q:busac','m:u:busac','m:phiu:busac'):
                try:
                    record['values'][field]=target.GetAttribute(field)
                except Exception as error:
                    record['values'][field]={'unavailable':str(error)}
            result['cases'].append(record)
        result['ok']=True
    except Exception:
        result['error']=traceback.format_exc()
    finally:
        if target is not None:
            for field,value in original.items():
                target.SetAttribute(field,value)
            result['restored']={field:target.GetAttribute(field) for field in original}
        del app
        DLL.close()
        output=Path('output');output.mkdir(exist_ok=True)
        (output/'vsc_modulation_equation_oracle.json').write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__=='__main__':
    run()
