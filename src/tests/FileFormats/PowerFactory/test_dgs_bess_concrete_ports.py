"""Retain native BESS capability inputs across a stale generic slot interface."""
from pathlib import Path

import pytest

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode


@pytest.mark.parametrize('relative_path', (
    'trunk/native_options_pf2024/bess_coupled_converter.dgs',
    'trunk/power_factory_validation/bess_vsc_support_20261113/native/bess_coupled_hold.dgs',
))
def test_native_bess_capability_receives_sequence_measurements(relative_path: str) -> None:
    """Import the real hierarchy and require the measured sequence producer.

    :param relative_path: Exact original or fresh native export.
    :return: None.
    """
    directory: Path = Path(__file__).resolve().parents[4]
    grid: MultiCircuit = dgs_to_circuit(str(directory / relative_path), use_dynamic_information=True,
        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=Logger())
    model: Block = grid.vsc_devices[0].rms_model
    blocks: list[Block] = model.get_all_blocks()
    measurement: Block = next(block for block in blocks if block.name == 'VSC Measurements')
    negative_d: Var = next(variable for variable in measurement.out_vars if variable.name == 'u2d')
    negative_q: Var = next(variable for variable in measurement.out_vars if variable.name == 'u2q')
    # These nested capability consumers previously retained free vdneg/vqneg
    # inputs although the native cable addresses scalar ports six and seven.
    magnitudes: list[Block] = list(block for block in blocks if block.name == 'mag_and_angle')
    assert any({negative_d.uid, negative_q.uid}.issubset(set(variable.uid for variable in block.in_vars))
               for block in magnitudes)
    assert not any(variable.name in ('vdneg', 'vqneg') for block in magnitudes for variable in block.in_vars)
