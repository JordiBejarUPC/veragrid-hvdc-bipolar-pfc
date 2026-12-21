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
    result={'ok':False,'converters':[]}
    try:
        project=next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj') if obj.loc_name=='VeraGrid Native HVDC_Offshore_Wind 20261')
        assert project.Activate()==0
        app.GetOutputWindow().Clear()
        result['initialization_code']=app.GetFromStudyCase('ComInc').Execute()
        result['messages']=app.GetOutputWindow().GetContent()
        for target in app.GetCalcRelevantObjects('*.ElmVsc'):
            record={'name':target.loc_name,'values':{}}
            for field in ('vsctype','i_mod','i_acdc','i_ctrl','Unom','Snom','Unomdc','Psetp','Qsetp','Pmod','dphiu','f0','s:Pm_in','s:Pm','s:f0','s:F0Hz','s:cosref','s:sinref','s:Pmr','s:Pmi','s:Pmd','s:Pmq','s:id','s:iq','s:uAC_r','s:uAC_i','s:uDC','s:yUcell','m:P:busac','m:Q:busac','m:u:busac','m:phiu:busac'):
                try:
                    record['values'][field]=target.GetAttribute(field)
                except Exception as error:
                    record['values'][field]={'unavailable':str(error)}
            result['converters'].append(record)
        result['ok']=True
    except Exception:
        result['error']=traceback.format_exc()
    finally:
        del app
        DLL.close()
        output=Path('output');output.mkdir(exist_ok=True)
        (output/'offshore_contract.json').write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__=='__main__':
    run()
