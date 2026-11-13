"""Create a dedicated native MMC validation project with a known passive load."""
import json
import os
from pathlib import Path
import sys
import traceback

ROOT=Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
DLL=os.add_dll_directory(str(ROOT))
sys.path.insert(0,str(ROOT/'Python'/'3.12'))
import powerfactory

EXPORT_FIELDS=('dgsVer','dgsFormat','pPer','addoptions','fFile')


def run():
    app=powerfactory.GetApplicationExt()
    output=Path('output');output.mkdir(exist_ok=True)
    result={'ok':False,'disabled':[]}
    command=None
    definition=None
    original={}
    try:
        user=app.GetCurrentUser()
        name='VeraGrid MMC isolated 20261110'
        projects=user.GetContents('*.IntPrj')
        existing=[obj for obj in projects if obj.loc_name==name]
        if existing:
            raise RuntimeError('Dedicated project already exists; inspect before reusing it')
        source=next(obj for obj in projects if obj.loc_name=='VeraGrid Native HVDC_Offshore_Wind 20261')
        project=user.AddCopy(source,name)
        assert project.Activate()==0
        result['project']=project.loc_name
        converters=app.GetCalcRelevantObjects('*.ElmVsc')
        preserved={obj.c_pmod.GetFullName() for obj in converters}
        for class_name in ('ElmAsm','ElmGenstat','ElmSym','ElmComp'):
            for obj in app.GetCalcRelevantObjects('*.'+class_name):
                if class_name=='ElmComp' and obj.GetFullName() in preserved:
                    continue
                result['disabled'].append({'class':class_name,'name':obj.loc_name,'previous_outserv':obj.outserv})
                obj.outserv=1
        offshore=next(obj for obj in converters if obj.loc_name=='Conv_Offshore')
        terminal=offshore.busac.cterm
        cubicle=terminal.CreateObject('StaCubic','VeraGrid MMC passive load')
        load=terminal.GetParent().CreateObject('ElmLod','VeraGrid MMC validation load')
        load.bus1=cubicle
        cubicle.obj_id=load
        load.plini,load.qlini,load.scale0=100.,10.,1.
        result['load']={'name':load.loc_name,'P_MW':load.plini,'Q_Mvar':load.qlini,'bus':terminal.loc_name}
        app.GetOutputWindow().Clear()
        result['load_flow_code']=app.GetFromStudyCase('ComLdf').Execute()
        result['load_flow_messages']=app.GetOutputWindow().GetContent()
        inc=app.GetFromStudyCase('ComInc')
        inc.iopt_sim='rms'
        inc.iopt_net='sym'
        app.GetOutputWindow().Clear()
        result['initialization_code']=inc.Execute()
        result['initialization_messages']=app.GetOutputWindow().GetContent()
        result['converters']=[]
        for obj in converters:
            record={'name':obj.loc_name,'values':{}}
            for field in ('i_acdc','phisetp','usetp','usetpdc','Unom','Unomdc','Snom','s:Pmd','s:Pmq','s:Pm_in','s:f0','s:cosref','s:sinref','s:yUcell','s:id','s:iq','m:P:busac','m:Q:busac','m:u:busac','m:phiu:busac'):
                try:
                    record['values'][field]=obj.GetAttribute(field)
                except Exception:
                    pass
            result['converters'].append(record)
        if result['initialization_code']!=0:
            raise RuntimeError('Isolated native MMC initialization failed')
        schema=json.loads(Path(__file__).with_name('vsc_measurement_definition.json').read_text())
        definition=user.CreateObject('IntFolder','VeraGrid isolated MMC export')
        for class_name,variables in schema.items():
            monitor=definition.CreateObject('IntMon',class_name)
            monitor.classnm,monitor.iopt_all,monitor.vars=class_name,1,variables
        command=app.GetFromStudyCase('ComExport')
        original={field:command.GetAttribute(field) for field in EXPORT_FIELDS}
        command.dgsVer,command.dgsFormat='V7.00','ASCII File'
        command.pPer,command.addoptions=definition,'/external'
        command.fFile=str((output/'mmc_isolated_load.dgs').resolve())
        app.GetOutputWindow().Clear()
        result['export_code']=command.Execute()
        result['export_messages']=app.GetOutputWindow().GetContent()
        result['ok']=result['export_code']==0
    except Exception:
        result['error']=traceback.format_exc()
    finally:
        if command is not None:
            for field,value in original.items():
                command.SetAttribute(field,value)
        if definition is not None:
            definition.Delete()
        del app
        DLL.close()
        (output/'isolated_mmc_provenance.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    run()
