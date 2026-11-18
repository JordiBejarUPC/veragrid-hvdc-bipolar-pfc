"""Read native MMC load-flow and RMS startup values through the existing PC account."""
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL = os.add_dll_directory(str(ROOT))
sys.path.insert(0, str(ROOT/'Python'/'3.12'))
import powerfactory

FIELDS = ('m:P:busac','m:Q:busac','m:u:busac','m:phiu:busac','s:Pmd','s:Pmq',
          's:yUcell','s:id','s:iq','s:cosref','s:sinref')


def run():
    app = None
    report = {'ok':False, 'user':'PC', 'arguments':'/engine', 'stages':[]}
    try:
        app = powerfactory.GetApplicationExt('PC', None, '/engine')
        project = next(obj for obj in app.GetCurrentUser().GetContents('*.IntPrj')
                       if obj.loc_name == 'VeraGrid MMC isolated 20261110')
        assert project.Activate() == 0
        report['project'] = project.loc_name
        for command_name in ('ComLdf','ComInc'):
            app.GetOutputWindow().Clear()
            command = app.GetFromStudyCase(command_name)
            stage = {'command':command_name, 'code':command.Execute(), 'converters':[], 'controllers':[]}
            stage['messages'] = app.GetOutputWindow().GetContent()
            for converter in app.GetCalcRelevantObjects('*.ElmVsc'):
                record = {'name':converter.loc_name, 'values':{}}
                for field in FIELDS:
                    try:
                        record['values'][field] = converter.GetAttribute(field)
                    except Exception:
                        pass
                stage['converters'].append(record)
            if command_name == 'ComInc':
                for obj in app.GetCalcRelevantObjects('*.ElmDsl'):
                    record = {'name':obj.loc_name, 'values':{}}
                    for field in ('s:udcref','s:Qref','s:iqref','s:iq_ref','s:xq1','s:xq2','s:id_ref'):
                        try:
                            record['values'][field] = obj.GetAttribute(field)
                        except Exception:
                            pass
                    if record['values']:
                        stage['controllers'].append(record)
            report['stages'].append(stage)
        report['ok'] = all(stage['code'] == 0 for stage in report['stages'])
    except Exception:
        report['error'] = traceback.format_exc()
    finally:
        if app is not None:
            del app
        DLL.close()
        output = Path('output')
        output.mkdir(exist_ok=True)
        (output/'mmc_pc_engine_reference.json').write_text(json.dumps(report,indent=2))


if __name__ == '__main__':
    run()
