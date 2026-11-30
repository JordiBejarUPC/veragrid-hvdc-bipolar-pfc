"""Audit native equation support and composite construction; no simulation claims."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.blocks.dgs_to_blocks import parse_dgs_block_definitions_from_circuit
from VeraGridEngine.IO.dgs.parser.dynamics.models.dynamic_model_import import build_dgs_dynamic_model_import_bundle

import VeraGridEngine.IO.dgs.devices as dgs_dev

import argparse
import json
from pathlib import Path






def audit(directory):
    results = []
    for path in sorted(directory.glob('*.dgs')):
        circuit = DgsCircuit()
        circuit.parse_dgs(str(path))
        blocks = parse_dgs_block_definitions_from_circuit(circuit)
        bundle, logger = build_dgs_dynamic_model_import_bundle(str(path), dgs_circuit=circuit)
        results.append({
            'file': path.name,
            'block_definition_count': len(blocks),
            'unsupported_equations': [
                {'block': block.blkdef.loc_name, 'statements': block.unsupported_lines}
                for block in blocks.values() if block.unsupported_lines],
            'catalogue_entries': len(bundle.get_entries()),
            'importable_catalogue_entries': sum(entry.is_importable() for entry in bundle.get_entries()),
            'diagnostics': [
                {'severity': entry.severity.value, 'message': entry.msg,
                 'device': entry.device, 'detail': str(entry.value)}
                for entry in logger.entries],
        })
    return {'scope': 'Equation parsing and dynamic import bundle construction; no RMS trajectory validation.',
            'files': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.directory), indent=2) + '\n', encoding='utf-8')
