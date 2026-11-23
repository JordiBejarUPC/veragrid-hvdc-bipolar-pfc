"""Probe PowerFactory ElmTr3 as a loaded two-bus circuit with an open third side."""
import importlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def main() -> None:
    """Export neutral and selected taps at two loading levels.

    :return: None.
    """
    root: Path = Path(r'C:\Program Files\DIgSILENT\PowerFactory 2024')
    dll: Any = os.add_dll_directory(str(root))
    sys.path.insert(0, str(root / 'Python/3.12'))
    app: Any = importlib.import_module('powerfactory').GetApplicationExt('PC')
    previous_project: Any = app.GetActiveProject()
    previous_case: Any = app.GetActiveStudyCase()
    output: Path = Path('output')
    output.mkdir(exist_ok=True)
    report: dict[str, Any] = dict(cases=list())
    project: Any = None
    try:
        user: Any = app.GetCurrentUser()
        source: Any = next(item for item in user.GetContents('*.IntPrj')
                           if item.loc_name == 'VeraGrid Native ElmTr3 20261120')
        project = user.AddCopy(source, 'VeraGrid ElmTr3 Two Bus Tap Probe 20261123')
        project.Activate()
        transformer: Any = next(item for item in app.GetCalcRelevantObjects('*.ElmTr3'))
        original_type: Any = transformer.typ_id
        modified_type: Any = original_type.GetParent().AddCopy(original_type, 'Two bus probe type')
        transformer.typ_id = modified_type
        modified_type.n3tmn_h = -2
        modified_type.n3tmx_h = 2
        modified_type.n3tp0_h = 0
        modified_type.du3tp_h = 1.0
        modified_type.n3tmn_m = -2
        modified_type.n3tmx_m = 2
        modified_type.n3tp0_m = 0
        modified_type.du3tp_m = 1.0
        hv: Any = transformer.bushv.GetParent()
        mv: Any = transformer.busmv.GetParent()
        lv: Any = transformer.buslv.GetParent()
        loads: list[Any] = list(app.GetCalcRelevantObjects('*.ElmLod'))
        lv_load: Any = next(item for item in loads if item.loc_name == 'LV Load')
        mv_load: Any = next(item for item in loads if item.loc_name == 'MV Load')
        lv_load.outserv = 1
        load_flow: Any = app.GetFromStudyCase('ComLdf')
        load_flow.errlf = 1e-10
        definition: Any = next(item for item in user.GetContents('*.IntFolder')
                               if item.loc_name == 'VeraGrid DGS Dynamic Export 20261109')
        exporter: Any = app.GetFromStudyCase('ComExport')
        exporter.dgsVer = 'V7.00'
        exporter.dgsFormat = 'ASCII File'
        exporter.addoptions = '/external'
        exporter.pPer = definition
        for label, hv_tap, mv_tap, active_power, reactive_power in (
                ('neutral_low', 0, 0, 5.0, 2.0),
                ('neutral_high', 0, 0, 10.0, 4.0),
                ('hv_plus_low', 1, 0, 5.0, 2.0),
                ('hv_plus_high', 1, 0, 10.0, 4.0),
                ('mv_plus_low', 0, 1, 5.0, 2.0),
                ('mv_plus_high', 0, 1, 10.0, 4.0)):
            transformer.n3tap_h = hv_tap
            transformer.n3tap_m = mv_tap
            transformer.n3tap_l = 0
            mv_load.plini = active_power
            mv_load.qlini = reactive_power
            record: dict[str, Any] = dict(label=label, hv_tap=hv_tap, mv_tap=mv_tap,
                                          load_p_mw=active_power, load_q_mvar=reactive_power)
            report['cases'].append(record)
            record['lf_code'] = load_flow.Execute()
            if record['lf_code'] == 0:
                for side, bus, flow_name in (('hv', hv, 'bushv'), ('mv', mv, 'busmv'),
                                             ('lv', lv, 'buslv')):
                    record[side] = dict(voltage_pu=float(bus.GetAttribute('m:u')),
                                        angle_deg=float(bus.GetAttribute('m:phiu')),
                                        p_mw=float(transformer.GetAttribute('m:P:' + flow_name)),
                                        q_mvar=float(transformer.GetAttribute('m:Q:' + flow_name)))
                exporter.fFile = str((output / (label + '.dgs')).resolve())
                record['export_code'] = exporter.Execute()
            else:
                record['export_code'] = None
    except Exception as error:
        report['error'] = str(error)
        report['traceback'] = traceback.format_exc()
    finally:
        if previous_project is not None:
            previous_project.Activate()
            if previous_case is not None:
                previous_case.Activate()
            else:
                pass
        else:
            pass
        if project is not None:
            project.Delete()
        else:
            pass
        (output / 'probe.json').write_text(json.dumps(report, indent=2))
        del app
        dll.close()


if __name__ == '__main__':
    main()
else:
    pass
