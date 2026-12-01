# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Regression coverage against untouched native PowerFactory 2024 exports."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.blocks.dgs_to_blocks import build_blkdef_statement_support_report, extract_elmcomp_direct_instances, parse_dgs_block_definitions_from_circuit
from VeraGridEngine.IO.dgs.parser.dynamics.models.dynamic_model_import import get_unsupported_dgs_vsc_options

import VeraGridEngine.IO.dgs.devices as dgs_dev


from pathlib import Path
import csv
import hashlib
import json

import pytest




from .dgs_export_rows import read_rows_by_path


DATA = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((DATA / 'manifest.json').read_text())


def read_circuit(name):
    circuit = DgsCircuit()
    circuit.parse_dgs(str(DATA / name))
    return circuit


@pytest.mark.parametrize('entry', MANIFEST['files'], ids=lambda entry: entry['file'])
def test_native_exports_are_intact_and_references_resolve(entry):
    path = DATA / entry['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
    assert entry['code'] == 0 and not entry['errors'] and not entry['warnings']
    ids, references, columns, pointer_indices = set(), [], [], []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if line.startswith('$$'):
            header = next(csv.reader([line[2:]], delimiter=';'))
            columns = header[1:]
            names = [column.rsplit("(", 1)[0] for column in columns]
            assert len(names) == len(set(names))
            pointer_indices = [i for i, col in enumerate(columns) if col.endswith('(p)')]
        elif line.startswith('  '):
            row = next(csv.reader([line.strip()], delimiter=';'))
            assert len(row) == len(columns)
            assert row[0] not in ids
            ids.add(row[0])
            references.extend(row[i] for i in pointer_indices if row[i] not in ('', '*', '0'))
    assert set(references) <= ids
    circuit = read_circuit(entry['file'])
    assert len(circuit.elmdsls) == entry['tables'].get('ElmDsl', 0)
    assert len(circuit.blkdefs) == entry['tables'].get('BlkDef', 0)


@pytest.mark.parametrize('entry', [e for e in MANIFEST['files'] if isinstance(e['variant'], dict)],
                         ids=lambda entry: entry['file'])
def test_native_option_pairs_change_exactly_one_field(entry):
    before = read_rows_by_path(DATA / 'bess_base.dgs')
    after = read_rows_by_path(DATA / entry['file'])
    assert before.keys() == after.keys()
    changes = [(key, field, old, after[key].get(field))
               for key, row in before.items() for field, old in row.items()
               if old != after[key].get(field)]
    assert len(changes) == 1
    key, field, old, new = changes[0]
    assert field == entry['variant']['attribute']
    assert float(old) == entry['variant']['before']
    assert float(new) == entry['variant']['after']


@pytest.mark.parametrize('filename,mode,expected', [
    ('bess_base.dgs', 0, 7.0), ('bess_virtual_admittance_dynamic.dgs', 1, 2.0)])
def test_native_dsl_selector_reaches_instance_and_select_equation(filename, mode, expected):
    circuit = read_circuit(filename)
    instance = next(d for d in circuit.elmdsls if d.loc_name == 'Virtual Admittance')
    assert instance.get_parameter_map() == {'xv': .1, 'rv': .01, 'f1': 50., 'va_mode': mode}
    root = next(c for c in circuit.elmcomps if c.loc_name == 'Grid Forming Converter')
    entry = next(e for e in extract_elmcomp_direct_instances(circuit, root) if e.element_id == instance.ID)
    assert entry.parameter_values['va_mode'] == mode
    parsed = parse_dgs_block_definitions_from_circuit(circuit)[instance.typ_id]
    assert not parsed.unsupported_lines
    assert len(parsed.state_rhs) == 4
    env = {parsed.symbol_table[name].uid: value for name, value in {
        'va_mode': mode, 'i1d_hat_dyn': 2., 'i1d_hat_nodyn': 7.}.items()}
    # Evaluate the accepted-step selector projection before its algebraic output.
    selector = next(logic for logic in parsed.procedural_logic
                    if logic.output_var_name.endswith('__proc_select_0'))
    env[selector.output_var_uid] = selector.source_expr.eval_uid(env)
    assert parsed.algebraic_rhs['i1d_hat'].eval_uid(env) == expected


@pytest.mark.parametrize('filename', sorted(p.name for p in DATA.glob('nine_bus*.dgs')))
def test_native_machine_and_excitation_definitions_parse(filename):
    circuit = read_circuit(filename)
    parsed = parse_dgs_block_definitions_from_circuit(circuit)
    assert parsed
    assert not [(b.blkdef.loc_name, b.unsupported_lines) for b in parsed.values() if b.unsupported_lines]
    assert len(circuit.elmsyms) == 3


def test_native_vsc_options_are_preserved_and_unsupported_modes_are_visible():
    base = read_circuit('bess_base.dgs').elmvscmonos[0]
    assert (base.i_ctrl, base.i_mod, base.iVIsource, base.iVacMax) == (0, 0, 1, 0)
    assert base.Pmmax == 1.0
    assert base.Kd == pytest.approx(.1)
    assert base.Td == pytest.approx(.01)
    coupled = read_circuit('bess_coupled_converter.dgs').elmvscmonos[0]
    assert get_unsupported_dgs_vsc_options(coupled) == []
    assert any('iVIsource=1' in item for item in get_unsupported_dgs_vsc_options(base))
    controller = read_circuit('bess_current_controller_on.dgs').elmvscmonos[0]
    assert any('i_ctrl=1' in item for item in get_unsupported_dgs_vsc_options(controller))
    modulation = read_circuit('bess_modulation_1.dgs').elmvscmonos[0]
    assert modulation.i_mod == 1
    assert not any('i_mod=1' in item for item in get_unsupported_dgs_vsc_options(modulation))


@pytest.mark.parametrize('filename', ['bess_base.dgs', 'nine_bus_avr_pss.dgs'])
def test_native_statement_support_report_matches_parser(filename):

    circuit = read_circuit(filename)
    parsed = parse_dgs_block_definitions_from_circuit(circuit)
    assert not [(b.blkdef.loc_name, b.unsupported_lines) for b in parsed.values() if b.unsupported_lines]
    for definition in circuit.blkdefs:
        assert not [(entry.statement, entry.detail)
                    for entry in build_blkdef_statement_support_report(definition)
                    if entry.status == 'unsupported']

