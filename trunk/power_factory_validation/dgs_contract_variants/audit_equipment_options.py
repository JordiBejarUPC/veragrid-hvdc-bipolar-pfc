"""Compare native option exports and exercise the actual RMS import path.

Reports parsing, model assembly and diagnostics separately. Does not run a
simulation or claim PowerFactory trajectory equivalence.
"""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
import argparse
import json
from pathlib import Path

from compare_exports import read_rows_by_path

import VeraGridEngine.IO.dgs.devices as dgs_dev
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode


def source_options(source: dgs_dev.ElmVsc | dgs_dev.ElmGenstat):
    """Read the declared source schema explicitly."""
    if isinstance(source, dgs_dev.ElmVsc):
        return {'vsctype': source.vsctype, 'i_ctrl': source.i_ctrl, 'i_mod': source.i_mod,
                'iVIsource': source.iVIsource, 'iVacMax': source.iVacMax,
                'iZarmDCside': source.iZarmDCside, 'Cdc': source.Cdc,
                'Pmmax': source.Pmmax, 'Kd': source.Kd, 'Td': source.Td,
                'Kq': source.Kq, 'Tq': source.Tq, 'Rarm': source.Rarm,
                'Larm': source.Larm, 'mmcCmod': source.mmcCmod,
                'MmmcSM': source.MmmcSM, 'NmmcSM': source.NmmcSM}
    return {'iSimModel': source.iSimModel, 'Tdelay': source.Tdelay,
            'iDelay': source.iDelay, 'umin': source.umin,
            'iAstabint': source.iAstabint, 'av_mode': source.av_mode,
            'ip_ctrl': source.ip_ctrl}


def audit(directory):
    manifest = json.loads((directory / 'manifest.json').read_text())
    normalized = {}
    results = []
    for record in manifest['files']:
        path = directory / record['file']
        result = {'file': path.name, 'class': record['class'], 'change': record['change']}
        try:
            if record['baseline'] not in normalized:
                normalized[record['baseline']] = read_rows_by_path(directory / record['baseline'])
            before = normalized[record['baseline']]
            after = read_rows_by_path(path)
            result['added_rows'] = len(after.keys() - before.keys())
            result['removed_rows'] = len(before.keys() - after.keys())
            result['changed_fields'] = [
                {'table': key[0], 'path': key[1], 'field': field,
                 'before': old.get(field), 'after': after[key].get(field)}
                for key, old in before.items() if key in after
                for field in sorted(old.keys() | after[key].keys())
                if old.get(field) != after[key].get(field)]
        except Exception as error:
            result['comparison_error'] = type(error).__name__ + ': ' + str(error)
        source = DgsCircuit()
        try:
            source.parse_dgs(str(path))
            objects = source.elmvscs if record['class'] == 'ElmVsc' else source.elmgenstats
            target = next(obj for obj in objects if obj.loc_name == record['target'])
            result['target_fid'] = target.ID
            options = source_options(target)
            result['decoded_options'] = {
                field: {'retained': field in options, 'value': options.get(field)}
                for field in record['attributes'] if record['attributes'][field].get('available', True)}
            if record['change']:
                field = record['change']['attribute']
                result['changed_option_retained'] = (
                    field in options and options[field] == record['change']['after'])
        except Exception as error:
            result['parse_error'] = type(error).__name__ + ': ' + str(error)
        logger = Logger()
        try:
            grid = dgs_to_circuit(str(path), use_dynamic_information=True,
                                  dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
            result['import_returned'] = True
            result['network_counts'] = {'buses': len(grid.buses), 'vscs': len(grid.vsc_devices),
                                        'generators': len(grid.generators),
                                        'static_generators': len(grid.static_generators),
                                        'rms_templates': len(grid.rms_models)}
            hosts = [device for devices in [grid.vsc_devices, grid.generators, grid.static_generators,
                                           grid.batteries] for device in devices
                     if device.idtag == result.get('target_fid')
                     or device.idtag.startswith(result.get('target_fid', '<missing>') + ':')]
            result['target_templates'] = []
            for device in hosts:
                template = device.rms_template
                result['target_templates'].append({
                    'device': device.name, 'device_type': str(device.device_type), 'active': bool(device.active),
                    'template': template.name if template is not None else None,
                    'states': sum(len(block.state_vars) for block in template.block.get_all_blocks())
                    if template is not None else None,
                })
        except Exception as error:
            result['import_returned'] = False
            result['import_error'] = type(error).__name__ + ': ' + str(error)
        result['diagnostics'] = [{'severity': entry.severity.value, 'message': entry.msg,
                                  'device': str(entry.device), 'detail': str(entry.value)}
                                 for entry in logger.entries]
        results.append(result)
        print(path.name, 'import=', result['import_returned'], flush=True)
    return {'scope': 'Native field comparison and RMS import; no trajectory validation', 'files': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.directory), indent=2) + '\n', encoding='utf-8')
