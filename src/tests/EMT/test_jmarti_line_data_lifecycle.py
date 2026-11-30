# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import numpy as np
import pytest

import VeraGridEngine.Devices.Branches.jmarti_line_data as line_data
from tests.EMT.test_jmarti_fit_bundle_runtime_data import _build_diagonal_modal_bundle
from VeraGridEngine.Devices.Branches.jmarti_line_data import (
    JMartiDiscretization,
    JMartiFitBundle,
    JMartiModeRuntimeData,
    JMartiPassivityReport,
    JMartiRuntimeData,
)
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.sequence_line_type import SequenceLineType
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Parents.editable_device import GCProp
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSavingOptions, save_veragrid_circuit, save_veragrid_sqlite
from VeraGridEngine.Simulations.EMT.JMARTI_Sim import (
    get_jmarti_line_fit_bundle,
    get_jmarti_line_runtime_data,
    set_jmarti_line_fit_bundle,
    set_jmarti_line_runtime_data,
)
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_options import JMartiFitOptions
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_workflow import (
    build_jmarti_fit_bundle_from_frequency_samples,
    load_jmarti_frequency_samples_from_npz,
)
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_runtime import JMartiHistoryRuntime
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_runtime_data import build_jmarti_runtime_data
from VeraGridEngine.Templates.Emt.line.jmarti_line_emt_template import get_jmarti_line_emt_template
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ActionType, EmtLineTypes, FileType


def _build_line_circuit() -> tuple[MultiCircuit, Line]:
    """
    Register a line at equal terminal voltages so it remains a line on add and open.

    :return: Circuit and its registered line.
    """
    circuit: MultiCircuit = MultiCircuit(name="JMARTI lifecycle")
    bus_from: Bus = circuit.add_bus(Bus(name="From", Vnom=110.0))
    bus_to: Bus = circuit.add_bus(Bus(name="To", Vnom=110.0))
    line: Line = circuit.add_line(Line(bus_from=bus_from, bus_to=bus_to, length=1.0))
    return circuit, line


def _install_jmarti_data(line: Line) -> tuple[JMartiFitBundle, JMartiRuntimeData]:
    """
    Install the existing in-memory fit and an explicitly selected runtime override.

    :param line: Line with its own empty data owner.
    :return: Fit and override as installed through the public line helpers.
    """
    # Start from an empty physical owner before building the numerical fixture.
    assert line.jmarti_data.fit_bundle is None
    assert line.jmarti_data.runtime_override is None
    fit_bundle: object
    runtime_override: object
    fit_bundle, runtime_override = _build_diagonal_modal_bundle()
    assert isinstance(fit_bundle, JMartiFitBundle)
    assert isinstance(runtime_override, JMartiRuntimeData)
    set_jmarti_line_fit_bundle(line, fit_bundle)
    set_jmarti_line_runtime_data(line, runtime_override)
    assert get_jmarti_line_fit_bundle(line) is line.jmarti_data.fit_bundle is fit_bundle
    assert get_jmarti_line_runtime_data(line) is line.jmarti_data.runtime_override is runtime_override
    return fit_bundle, runtime_override


def test_jmarti_line_owner_accepts_explicit_null_fit_and_override() -> None:
    """
    Clear both data slots using the public setters and the versioned null declaration.

    :return: None.
    """
    line: Line = Line()
    other: Line = Line()
    assert line.jmarti_data is not other.jmarti_data
    assert other.jmarti_data.fit_bundle is None
    assert other.jmarti_data.runtime_override is None
    empty: dict[str, object] = dict(version=2, fit_bundle=None, runtime_override=None)
    assert line.jmarti_data.to_dict() == empty

    fit_bundle: JMartiFitBundle
    runtime_override: JMartiRuntimeData
    fit_bundle, runtime_override = _install_jmarti_data(line)
    line.jmarti_data.fit_bundle = None
    assert line.jmarti_data.fit_bundle is None
    assert line.jmarti_data.runtime_override is runtime_override
    line.jmarti_data.runtime_override = None
    assert line.jmarti_data.to_dict() == empty

    # Apply nulls to populated slots; an empty declaration is not a no-op.
    line.jmarti_data.fit_bundle = fit_bundle
    line.jmarti_data.runtime_override = runtime_override
    line.jmarti_data.parse(other.jmarti_data.to_dict())
    assert line.jmarti_data.fit_bundle is None
    assert line.jmarti_data.runtime_override is None
    assert line.jmarti_data.to_dict() == empty


@pytest.mark.parametrize("forced_new_idtag", (False, True))
def test_jmarti_line_copy_preserves_device_identity_policy_and_owns_independent_data(forced_new_idtag: bool) -> None:
    """
    Copy through the device API and edit the cloned data without changing the source line.

    :param forced_new_idtag: Whether the existing copy API should allocate a new device ID.
    :return: None.
    """
    line: Line = Line(bus_from=Bus(name="From"), bus_to=Bus(name="To"), idtag="jmarti-line", code="L1")
    fit_bundle: JMartiFitBundle
    runtime_override: JMartiRuntimeData
    fit_bundle, runtime_override = _install_jmarti_data(line)
    original: dict[str, object] = line.jmarti_data.to_dict()
    cloned: Line = line.copy(forced_new_idtag=True) if forced_new_idtag else line.copy()

    # Identity and terminal references keep the existing EditableDevice.copy semantics.
    assert cloned is not line
    if forced_new_idtag:
        assert cloned.idtag != line.idtag
    else:
        assert cloned.idtag == line.idtag
    assert cloned.code == line.code
    assert cloned.bus_from is line.bus_from
    assert cloned.bus_to is line.bus_to
    assert cloned.jmarti_data is not line.jmarti_data
    assert cloned.jmarti_data.to_dict() == original

    cloned_fit: JMartiFitBundle | None = cloned.jmarti_data.fit_bundle
    cloned_override: JMartiRuntimeData | None = cloned.jmarti_data.runtime_override
    assert cloned_fit is not None and cloned_fit is not fit_bundle
    assert cloned_override is not None and cloned_override is not runtime_override
    assert cloned_fit.get_mode_delays()[0] is not fit_bundle.get_mode_delays()[0]
    assert cloned_fit.get_yc_fits()[0] is not fit_bundle.get_yc_fits()[0]
    assert cloned_override.get_mode_data()[0] is not runtime_override.get_mode_data()[0]
    cloned_report: JMartiPassivityReport | None = cloned_fit.get_passivity_report()
    original_report: JMartiPassivityReport | None = fit_bundle.get_passivity_report()
    assert cloned_report is not None and original_report is not None
    assert cloned_report is not original_report
    assert cloned_report.get_mode_reports()[0] is not original_report.get_mode_reports()[0]

    # Mutate each cloned branch of the data graph, including nested ndarrays.
    cloned_fit.get_modal_transform()[0, 0] += 1j
    cloned_fit.get_yc_fits()[0].get_residues()[0] += 1j
    cloned_report.get_frequency_hz()[0] += 1.0
    cloned_override.get_mode_data()[0].get_yc_beta()[0] += 1j
    assert cloned.jmarti_data.to_dict() != original
    assert line.jmarti_data.to_dict() == original
    cloned.jmarti_data.runtime_override = None
    assert line.jmarti_data.runtime_override is runtime_override


@pytest.mark.parametrize("populated", (False, True))
def test_jmarti_line_compare_uses_data_values_not_owner_identity(populated: bool) -> None:
    """
    Keep equivalent lines unchanged in the device diff, including a copied fit.

    :param populated: Whether to install a fit and override before copying.
    :return: None.
    """
    line: Line = Line()
    if populated:
        _install_jmarti_data(line)
    else:
        assert line.jmarti_data.fit_bundle is None
    cloned: Line = line.copy()
    assert cloned.jmarti_data is not line.jmarti_data
    action: ActionType
    changed: list[GCProp]
    action, changed = line.compare(other=cloned, logger=Logger())
    assert action is ActionType.NoAction
    assert not changed

    if populated:
        # A real declaration change must still be included in the device diff.
        cloned.jmarti_data.runtime_override = None
        action, changed = line.compare(other=cloned, logger=Logger())
        assert action is ActionType.Modify
        assert tuple(prop.name for prop in changed) == ("jmarti_data",)
    else:
        pass


def test_jmarti_line_diff_merge_keeps_independent_declarations() -> None:
    """
    Apply a public circuit delta without sharing its mutable JMARTI data with the result.

    :return: None.
    """
    base: MultiCircuit
    base_line: Line
    base, base_line = _build_line_circuit()
    target: MultiCircuit = base.copy()
    target_line: Line = target.lines[0]
    source_fit: JMartiFitBundle
    source_override: JMartiRuntimeData
    source_fit, source_override = _install_jmarti_data(target_line)
    expected: dict[str, object] = target_line.jmarti_data.to_dict()

    ok: bool
    diff_logger: Logger
    delta: MultiCircuit
    ok, diff_logger, delta = target.differentiate_circuits(base_grid=base)
    assert ok, str(diff_logger)
    assert len(delta.lines) == 1
    delta_line: Line = delta.lines[0]
    assert delta_line.idtag == base_line.idtag == target_line.idtag
    assert delta_line.action is ActionType.Modify
    assert delta_line.jmarti_data.to_dict() == expected
    assert get_jmarti_line_fit_bundle(base_line) is None
    assert get_jmarti_line_runtime_data(base_line) is None

    merge_logger: Logger = base.merge_circuit(delta)
    assert merge_logger.error_count() == 0
    assert base.lines[0] is base_line
    assert base_line.jmarti_data.to_dict() == expected
    merged_fit: JMartiFitBundle | None = get_jmarti_line_fit_bundle(base_line)
    merged_override: JMartiRuntimeData | None = get_jmarti_line_runtime_data(base_line)
    assert merged_fit is not None
    assert merged_override is not None

    # Editing the delta after applying it cannot change either complete circuit.
    set_jmarti_line_runtime_data(delta_line, None)
    assert get_jmarti_line_runtime_data(delta_line) is None
    assert base_line.jmarti_data.to_dict() == expected
    assert target_line.jmarti_data.to_dict() == expected
    delta_fit: JMartiFitBundle | None = get_jmarti_line_fit_bundle(delta_line)
    assert delta_fit is not None
    delta_fit.get_yc_fits()[0].get_residues()[0] += 1j
    assert base_line.jmarti_data.to_dict() == target_line.jmarti_data.to_dict() == expected
    assert base_line.jmarti_data is not delta_line.jmarti_data
    assert base_line.jmarti_data is not target_line.jmarti_data
    assert delta_line.jmarti_data is not target_line.jmarti_data
    assert merged_fit is not delta_fit and merged_fit is not source_fit
    assert merged_override is not source_override
    assert get_jmarti_line_fit_bundle(base_line) is merged_fit
    assert get_jmarti_line_runtime_data(base_line) is merged_override
    assert get_jmarti_line_fit_bundle(target_line) is source_fit
    assert get_jmarti_line_runtime_data(target_line) is source_override


def test_jmarti_line_native_roundtrip_without_source_data(tmp_path: Path) -> None:
    """
    Reopen a standalone model with the original fit, diagnostics and explicit override.

    :param tmp_path: Isolated directory for the native model archive.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    fit_bundle: JMartiFitBundle
    runtime_override: JMartiRuntimeData
    fit_bundle, runtime_override = _install_jmarti_data(line)

    # Native reopening preserves a declared acquisition source, not a guessed source file.
    declaration: dict[str, object] = line.jmarti_data.to_dict()
    declared_fit: object = declaration["fit_bundle"]
    assert isinstance(declared_fit, dict)
    declared_fit["sample_source"] = "Imported frequency matrices"
    line.jmarti_data.parse(declaration)
    fit_bundle = line.jmarti_data.fit_bundle
    runtime_override = line.jmarti_data.runtime_override
    assert isinstance(fit_bundle, JMartiFitBundle)
    assert isinstance(runtime_override, JMartiRuntimeData)
    assert fit_bundle.get_sample_source() is line_data.JMartiSampleSource.ImportedFrequencyMatrices

    # Keep a nontrivial AdmittanceMatrix on the existing pack/unpack path. With
    # a registered physical provider, Line.ys reads the stored phase matrix.
    provider: SequenceLineType = SequenceLineType(name="Physical line type", Vnom=110.0, R=0.2, X=0.4)
    circuit.add_sequence_line(provider)
    line.apply_template(obj=provider, Sbase=circuit.Sbase, freq=circuit.fBase)
    line.ys.values[1, 2] = -0.75 + 1.25j
    expected_admittance: dict[str, object] = line.ys.to_dict()

    # Include a nonzero imaginary coefficient in the override and all three
    # nonfinite diagnostic cases. Persistence must not regenerate either record.
    runtime_override.get_mode_data()[0].get_yc_beta()[0] = 0.125 - 0.375j
    fit_bundle.get_decoupling_error_z()[:3] = (np.nan, np.inf, -np.inf)
    expected: dict[str, object] = line.jmarti_data.to_dict()
    fit_payload: object = expected["fit_bundle"]
    assert isinstance(fit_payload, dict)
    assert fit_payload["decoupling_error_z"][:3] == ["nan", "+inf", "-inf"]
    assert json.loads(json.dumps(expected, allow_nan=False)) == expected
    report: JMartiPassivityReport | None = fit_bundle.get_passivity_report()
    assert report is not None

    # The fixture creates the declaration in memory: no NPZ or sample-source
    # file exists for the reader to reopen in place of the stored model.
    file_name: Path = tmp_path / "jmarti.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    save_veragrid_circuit(circuit=circuit, file_name=str(file_name), options=options)
    loaded: MultiCircuit | None = FileOpen(file_name=str(file_name)).open()
    assert loaded is not None
    assert len(loaded.lines) == 1
    loaded_line: Line = loaded.lines[0]
    assert loaded_line.idtag == line.idtag
    assert loaded_line.bus_from is loaded.buses[0]
    assert loaded_line.bus_to is loaded.buses[1]
    assert loaded_line.template is loaded.sequence_line_types[0]
    assert loaded_line.ys.to_dict() == expected_admittance
    assert loaded_line.jmarti_data.to_dict() == expected

    loaded_fit: JMartiFitBundle | None = loaded_line.jmarti_data.fit_bundle
    loaded_override: JMartiRuntimeData | None = loaded_line.jmarti_data.runtime_override
    assert isinstance(loaded_fit, JMartiFitBundle)
    assert isinstance(loaded_override, JMartiRuntimeData)
    assert loaded_fit.get_sample_source() is line_data.JMartiSampleSource.ImportedFrequencyMatrices
    loaded_report: JMartiPassivityReport | None = loaded_fit.get_passivity_report()
    assert isinstance(loaded_report, JMartiPassivityReport)
    np.testing.assert_array_equal(loaded_report.get_frequency_hz(), report.get_frequency_hz())
    assert tuple((mode.get_target_name(), mode.get_mode_index()) for mode in loaded_report.get_mode_reports()) == tuple(
        (mode.get_target_name(), mode.get_mode_index()) for mode in report.get_mode_reports()
    )
    assert loaded_fit.get_phase_labels() == fit_bundle.get_phase_labels() == ("A", "B")
    assert loaded_override.get_phase_labels() == loaded_fit.get_phase_labels()
    assert loaded_override.get_discretization() is JMartiDiscretization.Trapezoidal
    assert tuple(mode.get_mode_index() for mode in loaded_override.get_mode_data()) == (0, 1)
    np.testing.assert_array_equal(loaded_fit.get_modal_transform_inv(), fit_bundle.get_modal_transform_inv())
    np.testing.assert_array_equal(loaded_fit.get_yc_fits()[0].get_poles_s(), fit_bundle.get_yc_fits()[0].get_poles_s())
    np.testing.assert_array_equal(loaded_override.get_mode_data()[0].get_yc_beta(),
                                  runtime_override.get_mode_data()[0].get_yc_beta())
    diagnostics: np.ndarray = loaded_fit.get_decoupling_error_z()
    assert np.isnan(diagnostics[0])
    assert np.isposinf(diagnostics[1])
    assert np.isneginf(diagnostics[2])


def test_jmarti_line_native_save_rejects_invalid_modal_shape_without_replacing_archive(tmp_path: Path) -> None:
    """
    Refuse to replace a valid archive with a flattened runtime voltage map.

    :param tmp_path: Isolated directory for the original archive and attempted resave.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    fit_bundle: JMartiFitBundle
    fitted_override: JMartiRuntimeData
    fit_bundle, fitted_override = _install_jmarti_data(line)
    # Isolate the runtime graph from the fit and give the installed maps
    # C-contiguous storage so the public in-place shape mutation can succeed.
    copied_runtime: JMartiRuntimeData | None = line.jmarti_data.copy().runtime_override
    assert copied_runtime is not None and copied_runtime is not fitted_override
    override: JMartiRuntimeData = JMartiRuntimeData(
        time_step_s=copied_runtime.get_time_step_s(),
        line_length_m=copied_runtime.get_line_length_m(),
        phase_labels=copied_runtime.get_phase_labels(),
        modal_transform=np.array(copied_runtime.get_modal_transform(), copy=True, order='C'),
        modal_transform_inv=np.array(copied_runtime.get_modal_transform_inv(), copy=True, order='C'),
        reference_frequency_hz=copied_runtime.get_reference_frequency_hz(),
        mode_data=copied_runtime.get_mode_data(),
        discretization=copied_runtime.get_discretization(),
    )
    set_jmarti_line_runtime_data(line, override)
    assert get_jmarti_line_runtime_data(line) is override
    file_name: Path = tmp_path / "jmarti.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    logger: Logger = save_veragrid_circuit(circuit=circuit, file_name=str(file_name), options=options)
    assert logger.error_count() == 0
    original_bytes: bytes = file_name.read_bytes()

    fit_transform: np.ndarray = fit_bundle.get_modal_transform().copy()
    transform: np.ndarray = override.get_modal_transform()
    assert transform.ndim == 2
    assert transform.flags.c_contiguous and transform.flags.writeable
    transform.shape = (transform.size,)
    invalid_shape: tuple[int, ...] = transform.shape
    invalid_values: np.ndarray = transform.copy()
    with pytest.raises(ValueError, match=r"modal_transform|modal maps"):
        save_veragrid_circuit(circuit=circuit, file_name=str(file_name), options=options)

    assert file_name.read_bytes() == original_bytes
    assert get_jmarti_line_fit_bundle(line) is fit_bundle
    np.testing.assert_array_equal(fit_bundle.get_modal_transform(), fit_transform)
    assert get_jmarti_line_runtime_data(line) is override
    assert override.get_modal_transform() is transform
    assert transform.shape == invalid_shape
    np.testing.assert_array_equal(transform, invalid_values)


def test_jmarti_reopened_line_runs_with_saved_override_and_private_retiming(tmp_path: Path) -> None:
    """
    Construct runtimes solely from the reopened line and its saved symbolic model.

    :param tmp_path: Isolated directory for the fitted native circuit.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    fit_bundle: JMartiFitBundle
    fitted_data: JMartiRuntimeData
    fit_bundle, fitted_data = _install_jmarti_data(line)

    # A registered physical provider keeps the saved A/B mask authoritative
    # instead of rebuilding the default three-phase matrix from sequence data.
    provider: SequenceLineType = SequenceLineType(name="Physical A/B line", Vnom=110.0, R=0.2, X=0.4)
    circuit.add_sequence_line(provider)
    line.apply_template(obj=provider, Sbase=circuit.Sbase, freq=circuit.fBase)
    line.ys.phN, line.ys.phA, line.ys.phB, line.ys.phC = False, True, True, False
    template: EmtModelTemplate = get_jmarti_line_emt_template(
        vf=circuit.var_factory, phN=False, phA=True, phB=True, phC=False, name=EmtLineTypes.J_Marti.value,
    )
    circuit.add_emt_model(template)
    line.emt_template = template

    # Shift only mode 0's direct admittance. Both declarations are valid,
    # but choosing the fit instead of the override now changes the response.
    first: JMartiModeRuntimeData
    second: JMartiModeRuntimeData
    first, second = fitted_data.get_mode_data()
    direct_shift: float = 0.125
    changed: JMartiModeRuntimeData = JMartiModeRuntimeData(
        mode_index=first.get_mode_index(), tau_s=first.get_tau_s(),
        delay_step_count=first.get_delay_step_count(), residual_delay_s=first.get_residual_delay_s(),
        yc_poles_s=first.get_yc_poles_s(), yc_residues=first.get_yc_residues(),
        yc_constant_term=first.get_yc_constant_term() + direct_shift,
        yc_proportional_term=first.get_yc_proportional_term(),
        hres_poles_s=first.get_hres_poles_s(), hres_residues=first.get_hres_residues(),
        hres_constant_term=first.get_hres_constant_term(), hres_proportional_term=first.get_hres_proportional_term(),
        yc_alpha=first.get_yc_alpha(), yc_beta=first.get_yc_beta(),
        hres_alpha=first.get_hres_alpha(), hres_beta=first.get_hres_beta(),
    )
    declared_h: float = fitted_data.get_time_step_s()
    override: JMartiRuntimeData = JMartiRuntimeData(
        time_step_s=declared_h, line_length_m=fitted_data.get_line_length_m(),
        phase_labels=fitted_data.get_phase_labels(), modal_transform=fitted_data.get_modal_transform(),
        modal_transform_inv=fitted_data.get_modal_transform_inv(),
        reference_frequency_hz=fitted_data.get_reference_frequency_hz(), mode_data=(changed, second),
        discretization=fitted_data.get_discretization(),
    )
    set_jmarti_line_runtime_data(line, override)
    declaration: dict[str, object] = line.jmarti_data.to_dict()
    requested_h: float = declared_h / 2.0
    fit_only: JMartiModeRuntimeData = build_jmarti_runtime_data(fit_bundle, requested_h).get_mode_data()[0]

    file_name: Path = tmp_path / "jmarti-runtime.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    save_veragrid_circuit(circuit=circuit, file_name=str(file_name), options=options)
    loaded: MultiCircuit | None = FileOpen(file_name=str(file_name)).open()
    assert loaded is not None
    assert len(loaded.lines) == 1
    loaded_line: Line = loaded.lines[0]
    assert loaded_line.idtag == line.idtag
    assert loaded_line.emt_template is loaded.emt_models[0]
    block: Block = loaded_line.emt_model
    assert len(block.in_vars) == 4
    assert loaded_line.jmarti_data.to_dict() == declaration
    loaded_fit: JMartiFitBundle | None = get_jmarti_line_fit_bundle(loaded_line)
    loaded_override: JMartiRuntimeData | None = get_jmarti_line_runtime_data(loaded_line)
    assert isinstance(loaded_fit, JMartiFitBundle) and loaded_fit is not fit_bundle
    assert isinstance(loaded_override, JMartiRuntimeData) and loaded_override is not override

    # No source is installed after FileOpen. Matching h uses the override as
    # declared; a different h must retain its distinct physics on a new record.
    matching: JMartiHistoryRuntime = JMartiHistoryRuntime(loaded_line, block, declared_h)
    assert matching.runtime_data is loaded_override
    runtime: JMartiHistoryRuntime = JMartiHistoryRuntime(loaded_line, block, requested_h)
    assert runtime.runtime_data is not loaded_override
    assert runtime.runtime_data.get_time_step_s() == requested_h
    assert runtime.runtime_data.get_phase_labels() == ("A", "B")
    assert runtime.get_mode_count() == 2
    retimed_mode: JMartiModeRuntimeData = runtime.runtime_data.get_mode_data()[0]
    assert retimed_mode.get_yc_constant_term() == pytest.approx(fit_only.get_yc_constant_term() + direct_shift)
    np.testing.assert_allclose(retimed_mode.get_yc_beta(), fit_only.get_yc_beta(), rtol=0.0, atol=1e-12)
    assert retimed_mode.get_delay_step_count() == int(np.floor(changed.get_tau_s() / requested_h))

    # Seed both terminal currents (positive into the line) and check the
    # public Norton response and the freshly allocated travelling-wave rings.
    runtime.bind_terminals(block.in_vars[:2], block.in_vars[2:])
    vf: np.ndarray = np.asarray([1.0, 0.98])
    vt: np.ndarray = np.asarray([0.97, 0.96])
    current_f: np.ndarray = np.asarray([0.04, -0.03])
    current_t: np.ndarray = np.asarray([-0.039, 0.028])
    ih_f: np.ndarray
    ih_t: np.ndarray
    ih_f, ih_t = runtime.initialize_from_initial_point(vf, vt, current_f, current_t)
    reconstructed_f: np.ndarray = np.real(runtime.direct_yc_phase @ vf + ih_f)
    reconstructed_t: np.ndarray = np.real(runtime.direct_yc_phase @ vt + ih_t)
    if runtime.coupling_block is not None:
        reconstructed_f -= 2.0 * np.real(runtime.phase_current_coupling @ runtime.initial_phase_waves[1])
        reconstructed_t -= 2.0 * np.real(runtime.phase_current_coupling @ runtime.initial_phase_waves[0])
    else:
        pass
    np.testing.assert_allclose(reconstructed_f, current_f, rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(reconstructed_t, current_t, rtol=0.0, atol=1e-12)
    assert runtime.buf_a_f.shape == runtime.buf_a_t.shape == (runtime.buffer_size, 2)
    assert np.isfinite(runtime.buf_a_f).all() and np.isfinite(runtime.buf_a_t).all()
    assert np.any(runtime.buf_a_f) and np.any(runtime.buf_a_t)
    assert not np.any(matching.buf_a_f) and not np.any(matching.buf_a_t)
    assert loaded_line.jmarti_data.fit_bundle is loaded_fit
    assert loaded_line.jmarti_data.runtime_override is loaded_override
    assert loaded_override.get_time_step_s() == declared_h
    assert loaded_line.jmarti_data.to_dict() == line.jmarti_data.to_dict() == declaration


def _rewrite_jmarti_line_archive(source_path: Path, output_path: Path, line_idtag: str, present_null: bool) -> None:
    """
    Create a native archive with an absent or explicitly null JMARTI owner field.

    :param source_path: Valid single-line native archive.
    :param output_path: Rewritten archive, leaving the original file intact.
    :param line_idtag: ID of the line whose owner declaration is changed.
    :param present_null: Write JSON null instead of omitting the field.
    :return: None.
    """
    # Preserve every other archive member and edit only the saved line declaration.
    with ZipFile(source_path, "r") as current, ZipFile(output_path, "w") as rewritten:
        line_member: str = "model_data/line.model"
        assert line_member in current.namelist()
        member: ZipInfo
        for member in current.infolist():
            content: bytes = current.read(member)
            if member.filename == line_member:
                declarations: list[dict[str, object]] = json.loads(content)
                assert declarations[0]["idtag"] == line_idtag
                assert "jmarti_data" in declarations[0]
                if present_null:
                    declarations[0]["jmarti_data"] = None
                else:
                    declarations[0].pop("jmarti_data")
                rewritten.writestr(member, json.dumps(declarations))
            else:
                rewritten.writestr(member, content)


def test_jmarti_line_opens_legacy_native_line_without_owner_declaration(tmp_path: Path) -> None:
    """
    Remove the field from a native line snapshot and reopen it through native IO.

    :param tmp_path: Isolated directory for the original and rewritten archives.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    assert line.jmarti_data.fit_bundle is None
    file_name: Path = tmp_path / "current.veragrid"
    legacy_path: Path = tmp_path / "legacy.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    save_veragrid_circuit(circuit=circuit, file_name=str(file_name), options=options)
    _rewrite_jmarti_line_archive(file_name, legacy_path, line.idtag, present_null=False)

    loaded: MultiCircuit | None = FileOpen(file_name=str(legacy_path)).open()
    assert loaded is not None
    assert len(loaded.lines) == 1
    loaded_line: Line = loaded.lines[0]
    assert loaded_line.idtag == line.idtag
    assert loaded_line.jmarti_data.fit_bundle is None
    assert loaded_line.jmarti_data.runtime_override is None


def test_jmarti_line_native_open_rejects_present_null_owner(tmp_path: Path) -> None:
    """
    Reject explicit null at the owner root rather than treating it as an omitted legacy field.

    :param tmp_path: Isolated directory for the valid and malformed archives.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    source_path: Path = tmp_path / "current.veragrid"
    invalid_path: Path = tmp_path / "null-owner.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    save_veragrid_circuit(circuit=circuit, file_name=str(source_path), options=options)
    _rewrite_jmarti_line_archive(source_path, invalid_path, line.idtag, present_null=True)
    original_bytes: bytes = invalid_path.read_bytes()

    with pytest.raises(ValueError) as error:
        FileOpen(file_name=str(invalid_path)).open()
    assert str(error.value) == "JMARTI line data requires version, fit_bundle and runtime_override"
    assert invalid_path.read_bytes() == original_bytes


def test_jmarti_line_legacy_sqlite_export_omits_native_owner(tmp_path: Path) -> None:
    """
    Keep the native JMARTI subobject out of the legacy SQLite line table.

    :param tmp_path: Isolated directory for the legacy export.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    assert get_jmarti_line_fit_bundle(line) is None
    assert get_jmarti_line_runtime_data(line) is None
    file_name: Path = tmp_path / "ordinary-line.sqlite"
    logger: Logger = save_veragrid_sqlite(circuit, str(file_name))
    assert logger.error_count() == 0
    assert file_name.is_file()

    # Pin the compatibility boundary and stable columns, not column count or order.
    with closing(sqlite3.connect(file_name)) as connection:
        columns: set[str] = {column[1] for column in connection.execute("PRAGMA table_info(line)")}
        assert {"idtag", "name", "bus_from", "bus_to", "length"} <= columns
        assert "jmarti_data" not in columns
        assert connection.execute("SELECT idtag, name FROM line").fetchall() == [(line.idtag, line.name)]


@pytest.mark.parametrize(
    ("fault", "message"),
    (
        ("wrong version", "JMARTI line data version must be the integer 1 or 2"),
        ("boolean version", "JMARTI line data version must be the integer 1 or 2"),
        ("missing field", "JMARTI line data requires version, fit_bundle and runtime_override"),
        ("complex shape", "JMARTI runtime_override.modal_transform: real and imag shapes must match"),
        ("mode cardinality", "JMARTI runtime override requires exactly one runtime record per mode"),
    ),
)
def test_jmarti_line_parse_rejects_invalid_data_atomically(fault: str, message: str) -> None:
    """
    Reject malformed declarations without changing either installed object or its data.

    :param fault: Corruption to apply to the public declaration.
    :param message: Exact diagnostic for that corruption.
    :return: None.
    """
    line: Line = Line()
    fit_bundle: JMartiFitBundle
    runtime_override: JMartiRuntimeData
    fit_bundle, runtime_override = _install_jmarti_data(line)
    snapshot: dict[str, object] = line.jmarti_data.to_dict()
    malformed: dict[str, object] = json.loads(json.dumps(snapshot, allow_nan=False))
    if fault == "wrong version":
        malformed["version"] = 3
    elif fault == "boolean version":
        malformed["version"] = True
    elif fault == "missing field":
        malformed.pop("runtime_override")
    else:
        # A valid but different fit detects a premature commit when the later
        # runtime record fails validation.
        fit_payload: object = malformed["fit_bundle"]
        override_payload: object = malformed["runtime_override"]
        assert isinstance(fit_payload, dict)
        assert isinstance(override_payload, dict)
        fit_payload["line_length_m"] = fit_bundle.get_line_length_m() + 1.0
        if fault == "complex shape":
            transform: object = override_payload["modal_transform"]
            assert isinstance(transform, dict)
            transform["imag"].pop()
        else:
            override_payload["mode_data"].pop()

    with pytest.raises(ValueError) as error:
        line.jmarti_data.parse(malformed)
    assert str(error.value) == message
    assert line.jmarti_data.fit_bundle is fit_bundle
    assert line.jmarti_data.runtime_override is runtime_override
    assert line.jmarti_data.to_dict() == snapshot


def test_jmarti_native_origin_follows_acquisition_and_rejects_nonstring_token(tmp_path: Path) -> None:
    """Preserve acquisition through native I/O without trusting imported origin claims.

    :param tmp_path: Isolated location for the generated source and model archives.
    :return: None.
    """
    frequency: np.ndarray = np.asarray([10.0, 20.0, 40.0, 80.0, 160.0, 320.0])
    omega: np.ndarray = 2.0 * np.pi * frequency[:, None, None]
    source: Path = tmp_path / "source.npz"
    np.savez(
        source, frequency_hz=frequency, z_per_length=2.0e-4 + 1j * omega * 1.0e-6,
        y_per_length=1j * omega * 2.0e-9, phase_labels=np.asarray(["A"]),
        sample_source=np.asarray("Overhead geometry sweep"),
    )
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    samples = load_jmarti_frequency_samples_from_npz(
        file_path=str(source), phase_n=False, phase_a=True, phase_b=False, phase_c=False,
        fallback_line_length_m=1000.0,
    )
    fit: JMartiFitBundle = build_jmarti_fit_bundle_from_frequency_samples(
        samples, JMartiFitOptions(forced_model_order=1, passivity_frequency_sample_count=32),
    )
    assert fit.get_sample_source() is line_data.JMartiSampleSource.ImportedFrequencyMatrices
    set_jmarti_line_fit_bundle(line, fit)
    path: Path = tmp_path / "origin.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    save_veragrid_circuit(circuit=circuit, file_name=str(path), options=options)
    assert path.is_file()
    source.unlink()
    reopened: MultiCircuit | None = FileOpen(file_name=str(path)).open()
    assert reopened is not None
    restored: JMartiFitBundle | None = get_jmarti_line_fit_bundle(reopened.lines[0])
    assert restored is not None
    assert restored.get_sample_source() is line_data.JMartiSampleSource.ImportedFrequencyMatrices
    np.testing.assert_array_equal(restored.get_yc_fits()[0].get_residues(), fit.get_yc_fits()[0].get_residues())
    assert not source.exists()

    # Exercise the real native reader, not just the subobject parser, with a bad token type.
    invalid: Path = tmp_path / "bad-origin.veragrid"
    changed: bool = False
    with ZipFile(path) as original, ZipFile(invalid, "w") as edited:
        for member in original.infolist():
            content: bytes = original.read(member)
            if member.filename == "model_data/line.model":
                records: list[dict[str, object]] = json.loads(content)
                owner: object = records[0]["jmarti_data"]
                assert isinstance(owner, dict) and owner["version"] == 2
                payload: object = owner["fit_bundle"]
                assert isinstance(payload, dict)
                assert payload["sample_source"] == "Imported frequency matrices"
                payload["sample_source"] = None
                content = json.dumps(records, allow_nan=False).encode("utf-8")
                changed = True
            else:
                pass
            edited.writestr(member, content)
    assert changed
    before: bytes = invalid.read_bytes()
    with pytest.raises(ValueError) as error:
        FileOpen(file_name=str(invalid)).open()
    assert str(error.value) == "JMARTI fit_bundle.sample_source must be a supported string"
    assert invalid.read_bytes() == before


def test_jmarti_native_version_one_opens_with_unspecified_source(tmp_path: Path) -> None:
    """Read the old native fit schema through FileOpen without inferring provenance.

    :param tmp_path: Isolated location for the generated current and legacy archives.
    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    _install_jmarti_data(line)
    current: Path = tmp_path / "current.veragrid"
    legacy: Path = tmp_path / "legacy.veragrid"
    options: FileSavingOptions = FileSavingOptions(file_type=FileType.VeraGrid, scn_idx=0)
    save_veragrid_circuit(circuit=circuit, file_name=str(current), options=options)
    changed: bool = False
    with ZipFile(current) as original, ZipFile(legacy, "w") as edited:
        for member in original.infolist():
            content: bytes = original.read(member)
            if member.filename == "model_data/line.model":
                records: list[dict[str, object]] = json.loads(content)
                owner: object = records[0]["jmarti_data"]
                assert isinstance(owner, dict) and owner["version"] == 2
                payload: object = owner["fit_bundle"]
                assert isinstance(payload, dict)
                assert payload.pop("sample_source") == "Unspecified"
                owner["version"] = 1
                content = json.dumps(records, allow_nan=False).encode("utf-8")
                changed = True
            else:
                pass
            edited.writestr(member, content)
    assert changed
    before: bytes = legacy.read_bytes()
    reopened: MultiCircuit | None = FileOpen(file_name=str(legacy)).open()
    assert reopened is not None
    fit: JMartiFitBundle | None = get_jmarti_line_fit_bundle(reopened.lines[0])
    assert fit is not None
    assert fit.get_sample_source() is line_data.JMartiSampleSource.Unspecified
    assert reopened.lines[0].jmarti_data.to_dict() == line.jmarti_data.to_dict()
    assert reopened.lines[0].jmarti_data.to_dict()["version"] == 2
    assert legacy.read_bytes() == before


def test_jmarti_line_provenance_v2_copy_compare_and_explicit_v1_upgrade() -> None:
    """Preserve declared origin while reading legacy fits as unspecified.

    :return: None.
    """
    line: Line = Line()
    _install_jmarti_data(line)
    declaration: dict[str, object] = line.jmarti_data.to_dict()
    assert declaration["version"] == 2
    fit_payload: object = declaration["fit_bundle"]
    assert isinstance(fit_payload, dict)
    assert fit_payload["sample_source"] == "Unspecified"
    fit_payload["sample_source"] = "Imported frequency matrices"
    line.jmarti_data.parse(declaration)
    source: JMartiFitBundle | None = line.jmarti_data.fit_bundle
    assert isinstance(source, JMartiFitBundle)
    assert source.get_sample_source() is line_data.JMartiSampleSource.ImportedFrequencyMatrices
    copied: Line = line.copy()
    assert copied.jmarti_data.fit_bundle is not source
    assert copied.jmarti_data.fit_bundle.get_sample_source() is source.get_sample_source()
    assert copied.jmarti_data == line.jmarti_data
    # Legacy records have no acquisition field; do not infer one from their fitted numbers.
    legacy: dict[str, object] = json.loads(json.dumps(declaration, allow_nan=False))
    legacy["version"] = 1
    legacy_fit: object = legacy["fit_bundle"]
    assert isinstance(legacy_fit, dict)
    legacy_fit.pop("sample_source")
    restored: Line = Line()
    restored.jmarti_data.parse(legacy)
    restored_fit: JMartiFitBundle | None = restored.jmarti_data.fit_bundle
    assert isinstance(restored_fit, JMartiFitBundle)
    assert restored_fit.get_sample_source() is line_data.JMartiSampleSource.Unspecified
    upgraded: dict[str, object] = restored.jmarti_data.to_dict()
    assert upgraded["version"] == 2
    assert upgraded["fit_bundle"]["sample_source"] == "Unspecified"
    np.testing.assert_array_equal(restored_fit.get_modal_transform(), source.get_modal_transform())
    np.testing.assert_array_equal(restored_fit.get_yc_fits()[0].get_residues(), source.get_yc_fits()[0].get_residues())
    assert upgraded["runtime_override"] == declaration["runtime_override"]
    action: ActionType
    changed: list[GCProp]
    action, changed = copied.compare(other=restored, logger=Logger())
    assert action is ActionType.Modify
    assert "jmarti_data" in tuple(prop.name for prop in changed)
    assert line.jmarti_data.to_dict() == declaration


@pytest.mark.parametrize("fault", ["unknown", "missing", "field_in_v1"])
def test_jmarti_line_provenance_rejection_is_atomic(fault: str) -> None:
    """Reject invalid versioned provenance without changing either declaration.

    :param fault: Source token or version-specific field-set corruption.
    :return: None.
    """
    line: Line = Line()
    fit: JMartiFitBundle
    override: JMartiRuntimeData
    fit, override = _install_jmarti_data(line)
    snapshot: dict[str, object] = line.jmarti_data.to_dict()
    assert snapshot["version"] == 2
    malformed: dict[str, object] = json.loads(json.dumps(snapshot, allow_nan=False))
    fit_payload: object = malformed["fit_bundle"]
    assert isinstance(fit_payload, dict)
    if fault == "unknown":
        fit_payload["sample_source"] = "not-a-source"
    elif fault == "missing":
        fit_payload.pop("sample_source")
    else:
        malformed["version"] = 1
    with pytest.raises(ValueError):
        line.jmarti_data.parse(malformed)
    assert line.jmarti_data.fit_bundle is fit
    assert line.jmarti_data.runtime_override is override
    assert line.jmarti_data.to_dict() == snapshot


def test_jmarti_line_data_survives_emt_template_assignment_clear_and_deletion() -> None:
    """
    Keep explicit physical data while symbolic templates are assigned, cleared and deleted.

    :return: None.
    """
    circuit: MultiCircuit
    line: Line
    circuit, line = _build_line_circuit()
    fit_bundle: JMartiFitBundle
    runtime_override: JMartiRuntimeData
    fit_bundle, runtime_override = _install_jmarti_data(line)
    snapshot: dict[str, object] = line.jmarti_data.to_dict()
    template: EmtModelTemplate = get_pi_line_emt_template(circuit.var_factory, name="Library PI line")
    circuit.add_emt_model(template)

    line.emt_template = template
    materialized: Block = line.emt_model
    assert line.emt_template is template
    assert materialized is not template.block
    assert not materialized.empty()
    assert line.jmarti_data.fit_bundle is fit_bundle
    assert line.jmarti_data.runtime_override is runtime_override
    assert line.jmarti_data.to_dict() == snapshot

    line.emt_template = None
    assert line.emt_template is None
    assert line.emt_model is materialized
    assert line.jmarti_data.fit_bundle is fit_bundle
    assert line.jmarti_data.runtime_override is runtime_override
    assert line.jmarti_data.to_dict() == snapshot

    line.emt_template = template
    materialized = line.emt_model
    assert line.emt_template is template
    circuit.delete_emt_model(template)
    assert template not in circuit.emt_models
    assert line.emt_template is None
    assert line.emt_model is materialized
    assert line.jmarti_data.fit_bundle is fit_bundle
    assert line.jmarti_data.runtime_override is runtime_override
    assert line.jmarti_data.to_dict() == snapshot
