"""Read installed PWM documentation and configured native load-flow controls."""
import json
import os
from pathlib import Path
import shutil
import sys
import traceback

ROOT=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL=os.add_dll_directory(str(ROOT))
sys.path.insert(0,str(ROOT/'Python'/'3.12'))
import powerfactory


def run():
    app=powerfactory.GetApplicationExt()
    output=Path('output');output.mkdir(exist_ok=True)
    result={'projects':[]}
    try:
        shutil.copyfile(ROOT/'Help'/'TechRef'/'TechRef_PWM.pdf',output/'TechRef_PWM.pdf')
        for name in ('VeraGrid Native HVDC_Offshore_Wind 20261','VeraGrid DGS Fixtures bess 20261109'):
            project=next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj') if obj.loc_name==name)
            assert project.Activate()==0
            case={'project':name,'converters':[]}
            for target in app.GetCalcRelevantObjects('*.ElmVsc')+app.GetCalcRelevantObjects('*.ElmVscmono'):
                record={'name':target.loc_name,'class':target.GetClassName(),'attributes':{}}
                for field in ('i_acdc','usetp','phisetp','psetp','qsetp','usetpdc','Pmsetp','pwmsetp','Pm','dphiu','dphi','phi','i_ctrl','Kd','Td','Kq','Tq'):
                    try:
                        record['attributes'][field]={'value':target.GetAttribute(field),
                            'description':target.GetAttributeDescription(field,1),'unit':target.GetAttributeUnit(field)}
                    except Exception:
                        pass
                case['converters'].append(record)
            result['projects'].append(case)
    except Exception:
        result['error']=traceback.format_exc()
    finally:
        del app
        DLL.close()
        (output/'vsc_control_reference.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    run()
