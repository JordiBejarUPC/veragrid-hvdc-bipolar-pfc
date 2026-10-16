# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Contract tests for the FMU compiler boundary."""

from pathlib import Path

import pytest

from VeraGridEngine.IO.fmu.compiler import (
    FmuBinaryInterface,
    Compiler,
    compile_fmu_shared_library,
    _missing_exported_symbols,
    _required_fmi_symbols,
    _native_library_suffix,
    fmu_compiler_available,
)
from tests.FMI.fmi_test_support import build_test_fmi_compiler
from VeraGridEngine.IO.fmu.config import detect_target_platform, library_suffix


def test_required_symbols_are_interface_specific() -> None:
    """Ensure Co-Simulation and Model Exchange require different APIs."""

    co_simulation_symbols: tuple[str, ...] = _required_fmi_symbols(
        FmuBinaryInterface.FMI_TWO_CO_SIMULATION
    )
    model_exchange_symbols: tuple[str, ...] = _required_fmi_symbols(
        FmuBinaryInterface.FMI_TWO_MODEL_EXCHANGE
    )
    assert "fmi2DoStep" in co_simulation_symbols
    assert "fmi2DoStep" not in model_exchange_symbols
    assert "fmi2GetDerivatives" in model_exchange_symbols
    assert "fmi2GetDerivatives" not in co_simulation_symbols


def test_missing_symbol_validation_is_platform_aware() -> None:
    """Ensure FMI policy consumes normalized exports from its provider."""

    symbols: tuple[str, ...] = _required_fmi_symbols(
        FmuBinaryInterface.FMI_TWO_CO_SIMULATION
    )
    inventory: tuple[str, ...] = symbols
    assert _missing_exported_symbols(
        inventory,
        FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
    ) == tuple()


def test_shared_compiler_builds_fmu_library(tmp_path: Path) -> None:
    """Build a complete FMI 2 Co-Simulation symbol stub through Compiler."""

    if fmu_compiler_available():
        pass
    else:
        pytest.skip("No shared compiler is available")

    source_path: Path = tmp_path / "stub.c"
    symbols: tuple[str, ...] = _required_fmi_symbols(
        FmuBinaryInterface.FMI_TWO_CO_SIMULATION
    )
    source_lines: list[str] = [
        "#if defined(_WIN32)",
        "#define VG_EXPORT __declspec(dllexport)",
        "#else",
        "#define VG_EXPORT __attribute__((visibility(\"default\")))",
        "#endif",
    ]
    for symbol in symbols:
        source_lines.append(f"VG_EXPORT int {symbol}(void) {{ return 0; }}")
    source_path.write_text("\n".join(source_lines) + "\n", encoding="utf-8")

    output_path: Path = tmp_path / ("stub" + _native_library_suffix())
    compiler: Compiler | None = build_test_fmi_compiler()
    assert compiler is not None
    compiled_path: Path = compile_fmu_shared_library(
        source_files=(source_path,),
        include_directories=(tmp_path,),
        output_path=output_path,
        interface=FmuBinaryInterface.FMI_TWO_CO_SIMULATION,
        compiler=compiler,
    )
    assert compiled_path == output_path
    assert compiled_path.is_file()
    compiled_path.unlink()
    assert not compiled_path.exists()


@pytest.mark.parametrize("case", ("complete", "missing", "hidden"))
def test_symbol_validation_rejects_unexported_definition(tmp_path: Path, case: str) -> None:
    """Verify real success and missing-symbol libraries are immediately removable.

    :param tmp_path: Owned compilation directory supplied by pytest.
    :param case: Complete exports, a missing name, or a defined but unexported name.
    :return: None; compilation, diagnostic or native-reference leaks fail.
    """
    compiler: Compiler | None = build_test_fmi_compiler()
    if compiler is None:
        pytest.skip("No saved usable Clang session is available")
    else:
        pass
    symbols: tuple[str, ...] = _required_fmi_symbols(FmuBinaryInterface.FMI_TWO_CO_SIMULATION)
    exported: tuple[str, ...] = symbols if case == "complete" else symbols[:-1]
    source_path: Path = tmp_path / "resource_stub.c"
    source_lines: list[str] = list((
        "#if defined(_WIN32)",
        "#define VG_EXPORT __declspec(dllexport)",
        "#else",
        '#define VG_EXPORT __attribute__((visibility("default")))',
        "#endif",
    ))
    symbol: str
    for symbol in exported:
        source_lines.append(f"VG_EXPORT int {symbol}(void) {{ return 0; }}")
    if case == "hidden":
        source_lines.extend((
            "#if !defined(_WIN32)",
            '__attribute__((visibility("hidden")))',
            "#endif",
            f"int {symbols[-1]}(void) {{ return 0; }}",
        ))
    else:
        pass
    source_path.write_text("\n".join(source_lines) + "\n", encoding="utf-8")
    output_path: Path = tmp_path / ("resource_stub" + _native_library_suffix())
    # Static validation preserves the same FMI diagnostic without a loader reference.
    if case == "complete":
        compile_fmu_shared_library((source_path,), (tmp_path,), output_path,
                                   FmuBinaryInterface.FMI_TWO_CO_SIMULATION, compiler=compiler)
    else:
        error_info: pytest.ExceptionInfo[RuntimeError]
        with pytest.raises(RuntimeError) as error_info:
            compile_fmu_shared_library((source_path,), (tmp_path,), output_path,
                                       FmuBinaryInterface.FMI_TWO_CO_SIMULATION, compiler=compiler)
        assert str(error_info.value) == "The FMU binary is missing required symbols: " + symbols[-1]
    assert output_path.is_file()
    renamed_path: Path = tmp_path / ("released_stub" + _native_library_suffix())
    output_path.rename(renamed_path)
    renamed_path.unlink()
    assert not output_path.exists() and not renamed_path.exists()
