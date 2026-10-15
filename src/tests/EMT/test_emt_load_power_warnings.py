"""Diagnostics for PF power omitted by a load's EMT parameter contract."""
from types import SimpleNamespace

import numpy as np
import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Templates.Emt.load_RLC_emt_template import (
    get_shunt_r_emt_template, get_shunt_l_emt_template, get_shunt_rlc_combo_emt_template,
)


@pytest.mark.parametrize("model_type,power,component", [
    ("R", 20+8j, "reactive"),
    ("L", 20+8j, "active"),
    ("R", 20+0j, None),
    ("L", 8j, None),
    ("RL", 20+8j, None),
])
def test_load_warns_only_for_unmapped_power(model_type, power, component):
    vf = VarFactory()
    if model_type == "R":
        model = get_shunt_r_emt_template(vf).block
    elif model_type == "L":
        model = get_shunt_l_emt_template(vf, phA=True, phB=True, phC=True).block
    else:
        model = get_shunt_rlc_combo_emt_template(
            vf, include_r=True, include_l=True, include_c=False,
        ).block
    logger = Logger()
    context = SimpleNamespace(logger=logger, grid=SimpleNamespace(Sbase=100.))
    load = SimpleNamespace(name="Test load", device_type=DeviceType.LoadDevice)
    # Opposite phase powers must not cancel out of the diagnostic.
    phase_power = np.array([0j, power, -power, 0j]) / 100.
    EmtProblemDae._warn_unmapped_load_power(context, load, model, phase_power)
    entries = logger.entries
    if component is None:
        assert not entries
    else:
        assert len(entries) == 2
        assert all(
            entry.msg == f"EMT load model cannot provide the {component} power required by the power-flow setpoint."
            for entry in entries
        )
        assert all(entry.device == "Test load" for entry in entries)
        assert "phase A:" in entries[0].value
        assert "phase B:" in entries[1].value
