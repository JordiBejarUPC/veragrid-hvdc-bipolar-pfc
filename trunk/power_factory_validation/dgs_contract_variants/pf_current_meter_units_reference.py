import json
import os
from pathlib import Path
import sys
ROOT=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL=os.add_dll_directory(str(ROOT))
sys.path.insert(0,str(ROOT/'Python'/'3.12'))
import powerfactory


def run():
    app=powerfactory.GetApplicationExt()
    result={'cases':[]}
    meter=None
    original={}
    try:
        project=next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj') if obj.loc_name=='VeraGrid Native HVDC_Offshore_Wind 20261')
        assert project.Activate()==0
        target=next(obj for obj in app.GetCalcRelevantObjects('*.ElmVsc') if obj.loc_name=='Conv_Onshore')
        meter=target.busac.CreateObject('StaImea','VeraGrid current unit oracle')
        meter.pcubic=target.busac
        meter.iOutput=1
        result['converter_rating']={'Snom':target.Snom,'Unom':target.Unom,'terminal_voltage':target.busac.cterm.uknom}
        original={name:meter.GetAttribute(name) for name in ('i_mode','Inom')}
        for mode in (0,1,2):
            meter.i_mode,meter.Inom=mode,2.
            app.GetOutputWindow().Clear()
            record={'mode':mode,'Inom':2.,'initialization_code':app.GetFromStudyCase('ComInc').Execute(),'outputs':{}}
            for field in ('s:ir','s:ii','s:i1r','s:i1i','s:irA','s:iiA','s:i','s:i1','s:ir:a','s:ii:a','s:ir_A','s:ii_A','s:ir_B','s:ii_B','s:ir_C','s:ii_C','s:ir:bus1:A','m:ir:A'):
                try:
                    record['outputs'][field]=meter.GetAttribute(field)
                except Exception:
                    pass
            result['cases'].append(record)
    finally:
        if meter is not None:
            for name,value in original.items():
                meter.SetAttribute(name,value)
            result['restored']={name:meter.GetAttribute(name) for name in original}
            result['temporary_meter_deleted']=meter.Delete()==0
        del app
        DLL.close()
        output=Path('output');output.mkdir(exist_ok=True)
        (output/'current_units.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    run()
