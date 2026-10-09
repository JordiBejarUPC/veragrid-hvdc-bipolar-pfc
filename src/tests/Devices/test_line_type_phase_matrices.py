from pathlib import Path
from typing import Any

import numpy as np
import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Devices.Branches.overhead_line_type import OverheadLineType
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.sequence_line_type import SequenceLineType
from VeraGridEngine.Devices.Branches.underground_line_type import UndergroundLineType
from VeraGridEngine.Devices.Branches.wire import Wire
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSave


@pytest.mark.parametrize("voltage,base_power,length", ((132.0, 100.0, 3.7), (33.0, 50.0, 0.15)))
@pytest.mark.parametrize("frequency", (50.0, 60.0))
@pytest.mark.parametrize("use_capacitance", (False, True))
@pytest.mark.parametrize("conductance,zero_conductance", ((0.0, 0.0), (2.0, 0.0), (2.0, 1.0)))
def test_sequence_template_compiles_total_per_unit_admittances(
        voltage: float, base_power: float, length: float,
        frequency: float, use_capacitance: bool,
        conductance: float, zero_conductance: float,
) -> None:
    """Check the compiled pi model against physical sequence impedances and charging.

    :param voltage: Line-to-line base voltage in kV.
    :param base_power: Three-phase system power base in MVA.
    :param length: Line length in km.
    :param frequency: Network frequency in Hz.
    :param use_capacitance: Use capacitance instead of susceptance as template input.
    :param conductance: Positive-sequence shunt conductance in uS/km.
    :param zero_conductance: Zero-sequence shunt conductance in uS/km.
    :return: None.
    """
    # Non-unit lengths and bases expose missing conversions in the ABC compiler path.
    grid: MultiCircuit = MultiCircuit(Sbase=base_power, fbase=frequency)
    source: Bus = grid.add_bus(Bus(name="Source", Vnom=voltage))
    target: Bus = grid.add_bus(Bus(name="Target", Vnom=voltage))
    template: SequenceLineType = SequenceLineType(
        Vnom=voltage, R=0.06, X=0.11, R0=0.18, X0=0.33,
        B=120.0, B0=60.0, CnF=200.0, CnF0=100.0,
        G=conductance, G0=zero_conductance,
        use_conductance=use_capacitance,
    )
    line: Line = Line(bus_from=source, bus_to=target, length=length)
    grid.add_line(line)
    line.apply_template(obj=template, Sbase=base_power, freq=frequency,
                        logger=Logger(), decimals_rounding=16)

    # Independent sequence projectors include mutual terms, not just phase diagonals.
    impedance_base: float = voltage * voltage / base_power
    zero_projector: np.ndarray = np.ones((3, 3), dtype=complex) / 3.0
    other_projector: np.ndarray = np.eye(3, dtype=complex) - zero_projector
    expected_series: np.ndarray = np.zeros((4, 4), dtype=complex)
    expected_shunt: np.ndarray = np.zeros((4, 4), dtype=complex)
    expected_series[1:, 1:] = impedance_base / length * (
        other_projector / (0.06 + 0.11j) + zero_projector / (0.18 + 0.33j)
    )
    if use_capacitance:
        susceptance: float = 2.0 * np.pi * frequency * 200.0e-9
        zero_susceptance: float = 2.0 * np.pi * frequency * 100.0e-9
    else:
        susceptance = 120.0e-6
        zero_susceptance = 60.0e-6
    expected_shunt[1:, 1:] = length * impedance_base * (
        complex(conductance * 1e-6, susceptance) * other_projector
        + complex(zero_conductance * 1e-6, zero_susceptance) * zero_projector
    )
    numerical: NumericalCircuit = compile_numerical_circuit_at(circuit=grid, fill_three_phase=True)
    np.testing.assert_allclose(numerical.passive_branch_data.G, conductance * 1e-6 * length * impedance_base, rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(numerical.passive_branch_data.G0, zero_conductance * 1e-6 * length * impedance_base, rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(numerical.passive_branch_data.Yff3, expected_series + expected_shunt / 2.0)
    np.testing.assert_allclose(numerical.passive_branch_data.Ytt3, expected_series + expected_shunt / 2.0)
    np.testing.assert_allclose(numerical.passive_branch_data.Yft3, -expected_series)
    np.testing.assert_allclose(numerical.passive_branch_data.Ytf3, -expected_series)
    np.testing.assert_allclose(line.ysh.values * 1e-6, expected_shunt)

    # Reapplication must neither accumulate scaling nor alter catalogue values.
    line.apply_template(obj=template, Sbase=base_power, freq=frequency,
                        logger=Logger(), decimals_rounding=16)
    np.testing.assert_allclose(line.ys.values, expected_series)
    np.testing.assert_allclose(line.ysh.values * 1e-6, expected_shunt)
    assert line.template is template
    assert template.R == 0.06 and template.B == 120.0 and template.Cnf == 200.0
    assert template.G == conductance and template.G0 == zero_conductance


@pytest.mark.parametrize("voltage,base_power,length", ((132.0, 100.0, 3.7), (33.0, 50.0, 0.15)))
@pytest.mark.parametrize("frequency", (50.0, 60.0))
@pytest.mark.parametrize("conductance,zero_conductance", ((0.0, 0.0), (0.003, 0.0), (0.003, 0.004)))
def test_direct_line_conductance_survives_compilation_and_persistence(
        tmp_path: Path, voltage: float, base_power: float, length: float,
        frequency: float, conductance: float, zero_conductance: float,
) -> None:
    """Preserve declared and templated shunts through the native file lifecycle.

    :param tmp_path: Isolated native-file output directory.
    :param voltage: Line-to-line base voltage in kV.
    :param base_power: Three-phase system power base in MVA.
    :param length: Physical line length in km.
    :param frequency: Network frequency in Hz.
    :param conductance: Direct positive-sequence total conductance in p.u.
    :param zero_conductance: Direct zero-sequence total conductance in p.u.
    :return: None.
    """
    # Register the provider before the line so native references have an owner.
    grid: MultiCircuit = MultiCircuit(Sbase=base_power, fbase=frequency)
    source: Bus = grid.add_bus(Bus(name="Source", Vnom=voltage))
    target: Bus = grid.add_bus(Bus(name="Target", Vnom=voltage))
    template: SequenceLineType = SequenceLineType(
        name="Conductive sequence", Vnom=voltage,
        R=0.06, X=0.11, R0=0.18, X0=0.33, B=120.0, B0=60.0,
        G=conductance * 1e3, G0=zero_conductance * 1e3,
    )
    grid.add_sequence_line(template)
    direct: Line = Line(
        name="Direct", bus_from=source, bus_to=target, length=length,
        r=0.01, x=0.1, r0=0.02, x0=0.2, b=0.002, b0=0.001,
        g=conductance, g0=zero_conductance,
    )
    templated: Line = Line(name="Templated", bus_from=source, bus_to=target, length=length)
    grid.add_line(direct)
    grid.add_line(templated)
    templated.apply_template(obj=template, Sbase=base_power, freq=frequency,
                            logger=Logger(), decimals_rounding=16)
    impedance_base: float = voltage * voltage / base_power
    scale: float = length * impedance_base
    expected_g: np.ndarray = np.array((conductance, template.G * 1e-6 * scale))
    expected_g0: np.ndarray = np.array((zero_conductance, template.G0 * 1e-6 * scale))
    expected_b: np.ndarray = np.array((0.002, 120e-6 * scale))
    expected_b0: np.ndarray = np.array((0.001, 60e-6 * scale))
    expected_r: np.ndarray = np.array((0.01, 0.06 * length / impedance_base))
    expected_x: np.ndarray = np.array((0.1, 0.11 * length / impedance_base))
    expected_r0: np.ndarray = np.array((0.02, 0.18 * length / impedance_base))
    expected_x0: np.ndarray = np.array((0.2, 0.33 * length / impedance_base))

    # Persist real VeraGrid objects rather than a stand-in serialization format.
    output_path: Path = tmp_path / "line_conductance.veragrid"
    FileSave(circuit=grid, file_name=str(output_path)).save()
    restored: MultiCircuit = FileOpen(file_name=str(output_path)).open()
    assert restored.Sbase == base_power and restored.fBase == frequency
    assert len(restored.lines) == 2 and len(restored.sequence_line_types) == 1
    assert restored.lines[0].idtag == direct.idtag
    assert restored.lines[1].idtag == templated.idtag
    assert restored.lines[1].template is restored.sequence_line_types[0]
    assert restored.sequence_line_types[0].idtag == template.idtag

    # Check original, loaded and reconstructed matrices against sequence algebra.
    circuit: MultiCircuit
    line: Line
    index: int
    refresh: bool
    for circuit in (grid, restored):
        for refresh in (False, True):
            if refresh:
                circuit.lines[1].apply_template(
                    obj=circuit.sequence_line_types[0], Sbase=base_power, freq=frequency,
                    logger=Logger(), decimals_rounding=16,
                )
                for line in circuit.lines:
                    line.fill_3_phase_from_sequence()
            else:
                pass
            numerical: NumericalCircuit = compile_numerical_circuit_at(
                circuit=circuit, fill_three_phase=True,
            )
            np.testing.assert_allclose(numerical.passive_branch_data.G, expected_g, rtol=1e-10, atol=1e-12)
            np.testing.assert_allclose(numerical.passive_branch_data.G0, expected_g0, rtol=1e-10, atol=1e-12)
            for index, line in enumerate(circuit.lines):
                expected_shunt: np.ndarray = np.zeros((4, 4), dtype=complex)
                expected_series: np.ndarray = np.zeros((4, 4), dtype=complex)
                expected_shunt[1:, 1:] = _expected_phase_matrix(
                    complex(expected_g[index], expected_b[index]),
                    complex(expected_g0[index], expected_b0[index]),
                )
                expected_series[1:, 1:] = _expected_phase_matrix(
                    1.0 / complex(expected_r[index], expected_x[index]),
                    1.0 / complex(expected_r0[index], expected_x0[index]),
                )
                np.testing.assert_allclose(line.G, expected_g[index], rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(line.G0, expected_g0[index], rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(line.ysh.values * 1e-6, expected_shunt, rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(line.ys.values, expected_series, rtol=1e-10, atol=1e-12)
                row: slice = slice(4 * index, 4 * index + 4)
                np.testing.assert_allclose(numerical.passive_branch_data.Yff3[row], expected_series + expected_shunt / 2, rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(numerical.passive_branch_data.Ytt3[row], expected_series + expected_shunt / 2, rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(numerical.passive_branch_data.Yft3[row], -expected_series, rtol=1e-10, atol=1e-12)
                np.testing.assert_allclose(numerical.passive_branch_data.Ytf3[row], -expected_series, rtol=1e-10, atol=1e-12)



def _expected_phase_matrix(positive_sequence_value: complex,
                           zero_sequence_value: complex) -> np.ndarray:
    diagonal_value = (2.0 * positive_sequence_value + zero_sequence_value) / 3.0
    off_diagonal_value = (zero_sequence_value - positive_sequence_value) / 3.0
    matrix = np.full((3, 3), off_diagonal_value, dtype=np.complex128)
    np.fill_diagonal(matrix, diagonal_value)
    return matrix


def _assert_template_matrix_contract(template, expected_z: np.ndarray, expected_y: np.ndarray) -> None:
    np.testing.assert_allclose(template.z_nabc, expected_z)
    np.testing.assert_allclose(template.y_nabc, expected_y)
    np.testing.assert_array_equal(template.z_phases_nabc, np.array([1, 2, 3]))
    np.testing.assert_array_equal(template.y_phases_nabc, np.array([1, 2, 3]))

    line = Line(template=template, length=10.0)
    angular_frequency = 2.0 * np.pi * 50.0
    expected_tau = line.length * np.sqrt(np.imag(expected_z[0, 0]) * np.imag(expected_y[0, 0])) / angular_frequency
    assert np.isclose(line.get_tau(w=angular_frequency), expected_tau)


def test_sequence_line_type_exposes_physical_phase_matrices() -> None:
    template = SequenceLineType(R=0.1, X=0.4, B=12.0, G=2.0,
                                R0=0.3, X0=1.2, B0=6.0, G0=1.0)
    expected_z = _expected_phase_matrix(0.1 + 0.4j, 0.3 + 1.2j)
    expected_y = _expected_phase_matrix((2.0 + 12.0j) * 1.0e-6,
                                        (1.0 + 6.0j) * 1.0e-6)

    _assert_template_matrix_contract(template, expected_z, expected_y)


def test_sequence_line_type_builds_shunt_matrix_from_capacitance() -> None:
    template = SequenceLineType(CnF=12.0, CnF0=6.0, G=2.0, G0=1.0,
                                use_conductance=True)
    expected_y = _expected_phase_matrix(
        2.0e-6 + 2j * np.pi * 50.0 * 12.0e-9,
        1.0e-6 + 2j * np.pi * 50.0 * 6.0e-9,
    )

    np.testing.assert_allclose(template.y_nabc, expected_y)


def test_underground_line_type_exposes_physical_phase_matrices() -> None:
    template = UndergroundLineType(R=0.1, X=0.4, B=12.0,
                                   R0=0.3, X0=1.2, B0=6.0)
    expected_z = _expected_phase_matrix(0.1 + 0.4j, 0.3 + 1.2j)
    expected_y = _expected_phase_matrix(12.0e-6j, 6.0e-6j)

    _assert_template_matrix_contract(template, expected_z, expected_y)


def test_underground_line_type_builds_shunt_matrix_from_capacitance() -> None:
    template = UndergroundLineType(C=0.012, C0=0.006, freq=60.0)
    expected_y = _expected_phase_matrix(
        2j * np.pi * 60.0 * 0.012e-6,
        2j * np.pi * 60.0 * 0.006e-6,
    )

    np.testing.assert_allclose(template.y_nabc, expected_y)


def test_physical_line_templates_with_zero_sequence_scalars_are_not_reduced() -> None:
    """Keep matrix-defined tower and cable lines in the three-phase network.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus_from: Bus = grid.add_bus(Bus(name="From"))
    bus_to: Bus = grid.add_bus(Bus(name="To"))
    templates: tuple[OverheadLineType, UndergroundLineType] = (
        OverheadLineType(name="Single-phase tower"),
        UndergroundLineType(name="Single-phase cable"),
    )

    template: OverheadLineType | UndergroundLineType
    for template in templates:
        line: Line = Line(
            name=template.name,
            bus_from=bus_from,
            bus_to=bus_to,
            r=0.0,
            x=0.0,
            template=template,
        )
        grid.add_line(line)

    numerical_circuit: Any = compile_numerical_circuit_at(circuit=grid, fill_three_phase=True)

    np.testing.assert_array_equal(
        numerical_circuit.passive_branch_data.reducible,
        np.array([False, False]),
    )


def test_single_phase_overhead_line_without_neutral_applies_physical_matrix() -> None:
    """Apply a phase-C tower that has no neutral conductor.

    :return: None.
    """
    # Model the physical conductor exported by PowerFactory for LineConfig605.
    conductor: Wire = Wire(
        name="LineConfig605 conductor",
        r=0.6959,
        max_current=0.23,
        diameter=8.8392,
    )
    template: OverheadLineType = OverheadLineType(
        name="LineConfig605",
        Vnom=4.16,
        earth_resistivity=100.0,
        frequency=60.0,
    )
    template.add_wire_relationship(
        wire=conductor,
        xpos=0.1524,
        ypos=7.3152,
        phase=3,
    )

    # Applying the template must retain the physical matrix on phase C.
    bus_from: Bus = Bus(name="684", Vnom=4.16)
    bus_to: Bus = Bus(name="611", Vnom=4.16)
    line: Line = Line(
        name="LOHL684-611",
        bus_from=bus_from,
        bus_to=bus_to,
        length=0.0914,
    )
    logger: Logger = Logger()
    line.apply_template(obj=template, Sbase=100.0, freq=60.0, logger=logger)

    assert not logger.has_errors()
    assert line.template is template
    np.testing.assert_array_equal(template.z_phases_nabc, np.array([3]))
    np.testing.assert_array_equal(template.y_phases_nabc, np.array([3]))
    assert line.ys.phC
    assert not line.ys.phN
    assert line.ys.values[3, 3] != 0.0j
    assert line.ysh.values[3, 3] != 0.0j
