"""Native VSC lookup decoding and instance-specific symbolic specialization."""
from pathlib import Path

import pytest

from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_lookup_arrays import linear_lookup_expression
from VeraGridEngine.IO.dgs.dgs_objects import BlkDef
from VeraGridEngine.IO.dgs.dgs_to_blocks import _parse_blkdef, _reference_lookup_arrays
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import DynamicSimulationMode

DATA = Path(__file__).resolve().parents[2] / 'data/grids/DGS/native_lookup_pf2024'


@pytest.mark.parametrize('value,expected', [(-2., 1.), (0., 1.), (.5, 2.),
                                          (1., 3.), (2., 2.), (3., 1.), (5., 1.)])
def test_linear_lookup_interpolates_and_clamps(value, expected):
    argument = Var('u')
    expression = linear_lookup_expression(argument, [[0., 1.], [1., 3.], [3., 1.]])
    assert expression.eval_uid({argument.uid: value}) == pytest.approx(expected)


@pytest.mark.parametrize('points', [[], [[0., 1.]], [[0., 1.], [0., 2.]],
                                   [[1., 1.], [0., 2.]], [[0., 1.], [1., float('nan')]]])
def test_ambiguous_or_invalid_tables_fail_explicitly(points):
    with pytest.raises(ValueError):
        linear_lookup_expression(Var('u'), points)


def test_native_vsc_arrays_bind_through_reference_aliases():
    circuit = DgsCircuit()
    circuit.parse_dgs(str(DATA / 'vsc_lookup_tables.dgs'))
    types = {definition.ID: definition for definition in circuit.blkdefs}
    instances = {instance.loc_name: instance for instance in circuit.elmdsls}
    for instance_name, reference_name, array_name, count in [
        ('AC Offshore Controller_V3', 'Udc_Feedforward', 'array_Pm', 8),
        ('Control', 'CurrLim', 'array_iqlim', 23),
    ]:
        instance = instances[instance_name]
        arrays = instance.get_lookup_arrays(types[instance.typ_id])
        assert len(arrays[array_name]) == count
        reference = next(ref for ref in circuit.blkrefs if ref.cdisName == reference_name)
        child = types[reference.typ_id]
        bound = _reference_lookup_arrays(reference, child, arrays)
        assert bound[array_name] == arrays[array_name]
        parsed = _parse_blkdef(child, {}, lookup_arrays=bound)
        assert not any('lapprox' in line for line in parsed.unsupported_lines)


def test_shared_definition_keeps_instance_curves_and_domain_separate():
    definition = BlkDef()
    definition.ID = 'lookup'
    definition.inputs = ['u']
    definition.outputs = ['y']
    definition.params = ['array_curve']
    definition.equations_raw = ['y=lapprox(u,array_curve)']
    first = _parse_blkdef(definition, {}, simulation_domain=DynamicSimulationMode.EMT,
                          lookup_arrays={'array_curve': [[0., 0.], [1., 2.]]})
    second = _parse_blkdef(definition, {}, lookup_arrays={'array_curve': [[0., 0.], [1., 4.]]})
    assert not first.unsupported_lines and not second.unsupported_lines
    assert first.simulation_domain == DynamicSimulationMode.EMT
    assert first.algebraic_rhs['y'].eval_uid({first.symbol_table['u'].uid: .5}) == 1.
    assert second.algebraic_rhs['y'].eval_uid({second.symbol_table['u'].uid: .5}) == 2.


@pytest.mark.parametrize('enabled,expected', [(0., 2.), (1., 1.)])
def test_native_menu_selector_chooses_the_instance_table(enabled, expected):
    definition = BlkDef()
    definition.ID = 'select_lookup'
    definition.inputs = ['u']
    definition.outputs = ['y']
    definition.params = ['enabled', 'array_a', 'array_b']
    definition.equations_raw = ['y=lapprox(u,select_const(enabled,array_a,array_b))']
    parsed = _parse_blkdef(definition, {}, lookup_arrays={
        'array_a': [[0., 0.], [1., 2.]], 'array_b': [[0., 0.], [1., 4.]]})
    assert not parsed.unsupported_lines
    values = {parsed.symbol_table['u'].uid: .5, parsed.symbol_table['enabled'].uid: enabled}
    assert len(parsed.procedural_logic) == 1
    selector = parsed.procedural_logic[0]
    values[selector.output_var_uid] = selector.source_expr.eval_uid(values)
    assert parsed.algebraic_rhs['y'].eval_uid(values) == pytest.approx(expected)
