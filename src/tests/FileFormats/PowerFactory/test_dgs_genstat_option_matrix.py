"""Native PPC option provenance and internal/external angle-reference contracts."""
import hashlib
import json
from pathlib import Path
import pytest
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.IO.dgs.dynamic_models.dgs_adapter_block_from_native_dgs import build_dgs_elmgenstat_block

ROOT = Path(__file__).resolve().parents[4]
NATIVE = ROOT/'trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/native'
CASES = json.loads((NATIVE/'trajectory_manifest.json').read_text())['cases']


@pytest.mark.parametrize('case', CASES, ids=[c['label'] for c in CASES])
def test_exported_options_reach_the_executable_native_model(case):
    path = NATIVE/case['dgs_file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == case['sha256']
    source = DgsCircuit()
    source.parse_dgs(str(path))
    generator = next(g for g in source.elmgenstats if g.loc_name == 'AMD_PV_Converter_CT_EQ')
    controller = next(d for d in source.elmdsls if d.loc_name == 'Common_Model_ PPC_FINAL')
    params = controller.get_parameter_map()
    options = case['options']
    for name in ['MODO_Q', 'MODO_VQ']:
        assert params[name] == options[name]
    assert generator.iSimModel == options['iSimModel']
    assert generator.iDelay == options['iDelay']
    assert generator.Tdelay == pytest.approx(options['Tdelay'])
    assert len(case['runs']) == 2
    assert all(r['load_flow_code'] == r['initialization_code'] == r['simulation_code'] == 0 for r in case['runs'])
    grid = dgs_to_circuit(str(path), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    host = next(g for g in grid.static_generators if g.name == generator.loc_name)
    assert host.active and host.rms_template is not None
    blocks = host.rms_model.get_all_blocks()
    assert any(b.name == 'PPC_FINAL2' for b in blocks)
    assert any(b.name == 'Llave Selectora' for b in blocks)
    assert not any(v.name in {'dq_angle_cosine_delayed', 'dq_angle_sine_delayed'}
                   for block in blocks for v in block.state_vars)


@pytest.mark.parametrize('delay', [0., .02])
@pytest.mark.parametrize('reference', [(1., 0.), (0., 1.)])
def test_external_angle_commands_bypass_the_internal_reference_delay(delay, reference):
    block = build_dgs_elmgenstat_block(100., 25., angle_delay_seconds=delay, external_reference=True)
    assert not block.state_vars and not block.state_eqs
    cosine, sine = reference
    real_current, imaginary_current = cosine - .2*sine, sine + .2*cosine
    expected = [real_current*.25, -imaginary_current*.25,
                real_current, -imaginary_current, 1., 0., real_current, imaginary_current]
    values = {v.uid: x for v, x in zip(block.in_vars, [1., 0., 1., .2, cosine, sine])}
    values.update({v.uid: x for v, x in zip(block.out_vars, expected)})
    assert all(abs(eq.eval_uid(values)) < 1e-12 for eq in block.algebraic_eqs)


def test_ppc_mode_exports_use_the_same_source_equations():
    signatures = []
    for case in CASES:
        source = DgsCircuit()
        source.parse_dgs(str(NATIVE/case['dgs_file']))
        equations = sorted((d.loc_name, d.equations_raw) for d in source.blkdefs)
        signatures.append(hashlib.sha256(json.dumps(equations, sort_keys=True).encode()).hexdigest())
    assert len(set(signatures)) == 1
