"""Inspect native VSC graph assignment without claiming trajectory validation."""
import argparse
import json
from pathlib import Path

from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Utils.Symbolic.symbolic import Const
from VeraGridEngine.enumerations import DynamicSimulationMode


def audit(path: Path) -> dict:
    logger = Logger()
    grid = dgs_to_circuit(str(path), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    converters = []
    for converter in grid.vsc_devices:
        template = converter.rms_template
        row = {'name': converter.name, 'active': bool(converter.active),
               'template': template.name if template is not None else None}
        if template is not None:
            root = template.block
            row['inputs'] = [variable.name for variable in root.in_vars]
            row['fixed_dc_bias'] = [value.value if isinstance(value, Const) else str(value)
                                    for variable, value in root.event_dict.items()
                                    if variable.name == 'mdc']
            row['phase_meters'] = [
                {'name': block.name, 'states': len(block.state_vars),
                 'parameters': {variable.name: value.value for variable, value in block.parameters.items()}}
                for block in root.get_all_blocks() if block.name.startswith('Phase meter ')]
        converters.append(row)
    return {'scope': 'Native VSC source parsing, graph assembly and assignment; no trajectory comparison',
            'file': path.name, 'converters': converters,
            'diagnostics': [{'message': entry.msg, 'device': entry.device, 'detail': str(entry.value)}
                            for entry in logger.entries
                            if 'dynamic root' in entry.msg or 'native equipment' in entry.msg
                            or entry.msg == 'DGS dynamic device assignment completed']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.fixture), indent=2) + '\n', encoding='utf-8')
