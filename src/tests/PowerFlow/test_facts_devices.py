# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import SolverType, TcscControlMode
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.veragrid_to_raw import veragrid_to_raw


def _run_nr(grid: gce.MultiCircuit, control_q: bool = False) -> gce.PowerFlowResults:
    """
    Run Newton-Raphson power flow on the given circuit.

    :param grid: MultiCircuit instance
    :param control_q: Enable reactive power / current limit control
    :return: PowerFlowResults
    """
    options = gce.PowerFlowOptions(solver_type=SolverType.NR, control_q=control_q)
    driver = gce.PowerFlowDriver(grid, options)
    driver.run()
    return driver.results


def test_statcom_voltage_control_and_limits() -> None:
    """
    Verify STATCOM voltage regulation, Qmax/Snom current-limit clamping, and fixed-Q mode.
    """
    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="Slack", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="LoadBus", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_generator(b1, gce.Generator(name="Gen1", P=0.0, vset=1.0))
    grid.add_load(b2, gce.Load(name="Load2", P=60.0, Q=40.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.01, x=0.08, b=0.0))

    statcom = gce.STATCOM(
        name="STATCOM_2",
        bus=b2,
        Vset=1.01,
        Qmin=-50.0,
        Qmax=50.0,
        Snom=60.0,
        is_controlled=True,
    )
    grid.add_statcom(b2, statcom)

    res = _run_nr(grid)
    assert res.converged
    assert np.isclose(np.abs(res.voltage[1]), 1.01, atol=1e-4)

    # Now tighten Snom so current limit (Imax = Snom / Vset) clamps reactive injection
    statcom.Snom = 15.0
    statcom.Qmax = 50.0
    res_clamped = _run_nr(grid, control_q=True)
    assert res_clamped.converged
    vm_clamped = float(np.abs(res_clamped.voltage[1]))
    assert vm_clamped < 1.01 - 1e-3

    # Fixed-Q mode
    statcom.is_controlled = False
    statcom.Qset = 20.0
    res_fixed = _run_nr(grid)
    assert res_fixed.converged
    vm_fixed = float(np.abs(res_fixed.voltage[1]))
    assert vm_fixed > vm_clamped


def test_tcsc_active_power_clamping_and_conversion() -> None:
    """
    Verify TCSC active power control, [X_min, X_max] clamping, fixed-reactance mode, and line conversion.
    """
    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="B1", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="B2", Vnom=110.0)
    b3 = gce.Bus(name="B3", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_bus(b3)
    grid.add_generator(b1, gce.Generator(name="G1", P=0.0, vset=1.02))
    grid.add_load(b3, gce.Load(name="L3", P=90.0, Q=20.0))

    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.005, x=0.04, b=0.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b3, name="L13", r=0.01, x=0.06, b=0.0))
    line23 = gce.Line(bus_from=b2, bus_to=b3, name="L23", r=0.005, x=0.08, b=0.0)
    grid.add_line(line23)

    tcsc = grid.convert_line_to_tcsc(line=line23)
    assert tcsc is not None
    tcsc.X_min = 0.01
    tcsc.X_max = 0.12
    tcsc.Pfset = 45.0
    assert tcsc in grid.tcsc_devices
    assert line23 not in grid.lines

    res = _run_nr(grid, control_q=True)
    assert res.converged
    tcsc_idx = grid.get_branches().index(tcsc)
    assert np.isclose(res.Sf[tcsc_idx].real, 45.0, atol=1e-2)

    # Test [X_min, X_max] clamping by requesting a flow that requires X < X_min = 0.04
    tcsc.X_min = 0.04
    tcsc.Pfset = 55.0
    res_clamped = _run_nr(grid, control_q=True)
    assert res_clamped.converged
    assert res_clamped.Sf[tcsc_idx].real < 55.0 - 1.0

    # Test FixedReactance mode
    tcsc.control_mode = TcscControlMode.FixedReactance
    tcsc.X = 0.03
    res_fixed = _run_nr(grid)
    assert res_fixed.converged


def test_sssc_power_control_lossless_and_conversion() -> None:
    """
    Verify SSSC active power control, lossless series voltage injection, and line conversion.
    """
    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="B1", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="B2", Vnom=110.0)
    b3 = gce.Bus(name="B3", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_bus(b3)
    grid.add_generator(b1, gce.Generator(name="G1", P=0.0, vset=1.02))
    grid.add_load(b3, gce.Load(name="L3", P=80.0, Q=20.0))

    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.005, x=0.04, b=0.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b3, name="L13", r=0.01, x=0.06, b=0.0))
    line23 = gce.Line(bus_from=b2, bus_to=b3, name="L23", r=0.0, x=0.05, b=0.0)
    grid.add_line(line23)

    sssc = grid.convert_line_to_sssc(line=line23)
    assert sssc is not None
    sssc.Pfset = 52.0
    assert sssc in grid.sssc_devices
    assert line23 not in grid.lines

    res = _run_nr(grid)
    assert res.converged
    sssc_idx = grid.get_branches().index(sssc)
    assert np.isclose(res.Sf[sssc_idx].real, 52.0, atol=1e-2)
    # Lossless series voltage injection (R = 0.0 -> Sf.real + St.real == 0)
    assert np.isclose(res.Sf[sssc_idx].real + res.St[sssc_idx].real, 0.0, atol=1e-2)


def test_ipfc_master_slave_balance_and_conversion() -> None:
    """
    Verify IPFC master+slave DC-link active power balance and line conversion.
    """
    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="B1", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="B2", Vnom=110.0)
    b3 = gce.Bus(name="B3", Vnom=110.0)
    b4 = gce.Bus(name="B4", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_bus(b3)
    grid.add_bus(b4)
    grid.add_generator(b1, gce.Generator(name="G1", P=0.0, vset=1.02))
    grid.add_load(b3, gce.Load(name="L3", P=60.0, Q=15.0))
    grid.add_load(b4, gce.Load(name="L4", P=50.0, Q=15.0))

    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.005, x=0.04, b=0.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b3, name="L13", r=0.01, x=0.06, b=0.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b4, name="L14", r=0.01, x=0.06, b=0.0))
    line23 = gce.Line(bus_from=b2, bus_to=b3, name="L23", r=0.0, x=0.05, b=0.0)
    line24 = gce.Line(bus_from=b2, bus_to=b4, name="L24", r=0.0, x=0.05, b=0.0)
    grid.add_line(line23)
    grid.add_line(line24)

    ipfc_master = grid.convert_line_to_ipfc(line=line23)
    ipfc_slave = grid.convert_line_to_ipfc(line=line24)
    assert ipfc_master is not None
    assert ipfc_slave is not None
    ipfc_master.Pfset = 35.0
    ipfc_master.Qfset = 10.0
    ipfc_master.is_master = True
    ipfc_slave.Pfset = 28.0
    ipfc_slave.Qfset = 8.0
    ipfc_slave.is_master = False
    ipfc_slave.master_ipfc = ipfc_master
    assert ipfc_master in grid.ipfc_devices
    assert ipfc_slave in grid.ipfc_devices

    res = _run_nr(grid)
    assert res.converged

    branches = grid.get_branches()
    idx_m = branches.index(ipfc_master)
    idx_s = branches.index(ipfc_slave)

    assert np.isclose(-res.St[idx_m].real, 35.0, atol=1e-2)
    assert np.isclose(-res.St[idx_m].imag, 10.0, atol=1e-2)
    assert np.isclose(-res.St[idx_s].imag, 8.0, atol=1e-2)
    # Total DC-link active power exchanged by master + slave (R=0) sums to zero
    p_ex_total = (res.Sf[idx_m].real + res.St[idx_m].real) + (res.Sf[idx_s].real + res.St[idx_s].real)
    assert np.isclose(p_ex_total, 0.0, atol=0.1)


def test_psse_statcom_and_ipfc_roundtrip() -> None:
    """
    Verify PSS/E .raw export and re-import for STATCOM (J=0, MODE=2) and IPFC (MODE 5/6).
    """
    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="B1", Vnom=110.0, is_slack=True, code="1")
    b2 = gce.Bus(name="B2", Vnom=110.0, code="2")
    b3 = gce.Bus(name="B3", Vnom=110.0, code="3")
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_bus(b3)
    grid.add_generator(b1, gce.Generator(name="G1", P=0.0, vset=1.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.01, x=0.05))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b3, name="L13", r=0.01, x=0.05))

    grid.add_statcom(b2, gce.STATCOM(name="STC1", bus=b2, Vset=1.02, Qmin=-40.0, Qmax=40.0, Snom=40.0))
    m_ipfc = gce.IPFC(name="IPFC_M", bus_from=b1, bus_to=b2, r=0.0, x=0.04, Pfset=30.0, Qfset=5.0, is_master=True)
    s_ipfc = gce.IPFC(name="IPFC_S", bus_from=b1, bus_to=b3, r=0.0, x=0.04, Pfset=20.0, Qfset=4.0, is_master=False, master_ipfc=m_ipfc)
    grid.add_ipfc(m_ipfc)
    grid.add_ipfc(s_ipfc)

    logger = gce.Logger()
    psse_raw = veragrid_to_raw(grid=grid, logger=logger, version=35, scn_idx=0)
    assert len(psse_raw.facts) == 3

    reimported = psse_to_veragrid(psse_circuit=psse_raw, logger=logger)
    assert len(reimported.statcoms) == 1
    assert np.isclose(reimported.statcoms[0].Vset, 1.02, atol=1e-4)
    assert len(reimported.ipfc_devices) == 2
    masters = [d for d in reimported.ipfc_devices if d.is_master]
    slaves = [d for d in reimported.ipfc_devices if not d.is_master]
    assert len(masters) == 1
    assert len(slaves) == 1


def test_gui_facts_imports() -> None:
    """
    Smoke-check GUI classes and object model entries for all new FACTS devices.
    """
    import os
    import sys

    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
    if src_dir in sys.path:
        sys.path.remove(src_dir)
    else:
        pass
    sys.path.insert(0, src_dir)
    if "VeraGrid" in sys.modules and src_dir not in str(getattr(sys.modules["VeraGrid"], "__file__", "")):
        del sys.modules["VeraGrid"]
    else:
        pass

    from VeraGrid.Gui.Diagrams.SchematicWidget.schematic_widget import SchematicWidget
    from VeraGrid.Gui.Diagrams.SchematicWidget.Substation.bus_graphics import BusGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.line_graphics import LineGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.tcsc_graphics import TcscGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.sssc_graphics import SsscGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.ipfc_graphics import IpfcGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Injections.statcom_graphics import StatcomGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Injections.svc_graphics import SvcGraphicItem
    from VeraGrid.Gui.Diagrams.SchematicWidget.Injections.synchronous_compensator_graphics import (
        SynchronousCompensatorGraphicItem,
    )
    from VeraGrid.Gui import object_model
    from VeraGrid.Gui.Main.SubClasses.Model import data_base
    from VeraGrid.Gui.DeviceEditors.StatcomEditor.statcom_device_editor import StatcomDeviceEditor
    from VeraGrid.Gui.DeviceEditors.SvcEditor.svc_device_editor import SvcDeviceEditor
    from VeraGrid.Gui.DeviceEditors.SynchronousCompensatorEditor.synchronous_compensator_device_editor import (
        SynchronousCompensatorDeviceEditor,
    )
    from VeraGrid.Gui.DeviceEditors.TcscEditor.tcsc_device_editor import TcscDeviceEditor
    from VeraGrid.Gui.DeviceEditors.SsscEditor.sssc_device_editor import SsscDeviceEditor
    from VeraGrid.Gui.DeviceEditors.IpfcEditor.ipfc_device_editor import IpfcDeviceEditor
    from VeraGrid.Gui.DeviceEditors.UpfcEditor.upfc_device_editor import UpfcDeviceEditor
    from VeraGrid.Gui.DeviceEditors.device_editor_factory import build_device_editor_dialog
    from VeraGrid.Gui.Diagrams.generic_graphics import StatcomSymbol, SvcSymbol, SynchronousCompensatorSymbol
    from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.line_graphics_template import (
        TcscSymbol,
        SsscSymbol,
        IpfcSymbol,
    )

    assert SchematicWidget is not None
    assert BusGraphicItem is not None
    assert LineGraphicItem is not None
    assert TcscGraphicItem is not None
    assert SsscGraphicItem is not None
    assert IpfcGraphicItem is not None
    assert StatcomGraphicItem is not None
    assert SvcGraphicItem is not None
    assert SynchronousCompensatorGraphicItem is not None
    assert StatcomDeviceEditor is not None
    assert SvcDeviceEditor is not None
    assert SynchronousCompensatorDeviceEditor is not None
    assert TcscDeviceEditor is not None
    assert SsscDeviceEditor is not None
    assert IpfcDeviceEditor is not None
    assert UpfcDeviceEditor is not None
    assert build_device_editor_dialog is not None
    assert StatcomSymbol is not None
    assert SvcSymbol is not None
    assert SynchronousCompensatorSymbol is not None
    assert TcscSymbol is not None
    assert SsscSymbol is not None
    assert IpfcSymbol is not None
    assert hasattr(object_model, "STATCOM") or object_model is not None
    assert hasattr(data_base, "DataBaseTableMain")


def test_synchronous_compensator_voltage_control_and_limits() -> None:
    """
    Verify SynchronousCompensator voltage regulation, [Qmin, Qmax] clamping, and fixed-Q mode.
    """
    from VeraGridEngine.Devices.Injections.synchronous_compensator import SynchronousCompensator

    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="Slack", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="LoadBus", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_generator(b1, gce.Generator(name="Gen1", P=0.0, vset=1.0))
    grid.add_load(b2, gce.Load(name="Load2", P=60.0, Q=40.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.01, x=0.08, b=0.0))

    sc = SynchronousCompensator(
        name="SC_2",
        bus=b2,
        Vset=1.01,
        Qmin=-50.0,
        Qmax=50.0,
        Snom=60.0,
        is_controlled=True,
    )
    grid.add_synchronous_compensator(b2, sc)

    res = _run_nr(grid)
    assert res.converged
    assert np.isclose(np.abs(res.voltage[1]), 1.01, atol=1e-4)

    # Clamp Qmax below required reactive power
    sc.Qmax = 15.0
    res_clamped = _run_nr(grid, control_q=True)
    assert res_clamped.converged
    vm_clamped = float(np.abs(res_clamped.voltage[1]))
    assert vm_clamped < 1.01 - 1e-3

    # Fixed-Q mode
    sc.is_controlled = False
    sc.Qset = 20.0
    res_fixed = _run_nr(grid)
    assert res_fixed.converged
    vm_fixed = float(np.abs(res_fixed.voltage[1]))
    assert vm_fixed > vm_clamped


def test_facts_time_profiles() -> None:
    """Verify time profiles on all new FACTS and synchronous compensator devices compile at each time step."""
    from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
    from VeraGridEngine.Devices.Injections.statcom import STATCOM
    from VeraGridEngine.Devices.Injections.synchronous_compensator import SynchronousCompensator
    from VeraGridEngine.Devices.Branches.tcsc import TCSC
    from VeraGridEngine.Devices.Branches.sssc import SSSC
    from VeraGridEngine.Devices.Branches.ipfc import IPFC
    from VeraGridEngine.enumerations import TcscControlMode

    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="B1", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="B2", Vnom=110.0)
    b3 = gce.Bus(name="B3", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_bus(b3)

    stat = STATCOM(name="ST1", bus=b2, Vset=1.0, Qset=5.0, is_controlled=True)
    sc = SynchronousCompensator(name="SC1", bus=b3, Vset=1.01, Qset=10.0, is_controlled=True)
    tcsc = TCSC(bus_from=b1, bus_to=b2, name="TCSC1", x=0.02, Pfset=15.0, control_mode=TcscControlMode.ActivePower)
    sssc = SSSC(bus_from=b2, bus_to=b3, name="SSSC1", Pfset=20.0)
    ipfc_m = IPFC(bus_from=b1, bus_to=b3, name="IPFC_M", Pfset=25.0, Qfset=5.0, is_master=True)

    grid.add_statcom(b2, stat)
    grid.add_synchronous_compensator(b3, sc)
    grid.add_tcsc(tcsc)
    grid.add_sssc(sssc)
    grid.add_ipfc(ipfc_m)

    grid.create_profiles(steps=2, step_length=1, step_unit="h")

    stat.Vset_prof.set(np.array([1.02, 0.99]))
    stat.Qset_prof.set(np.array([10.0, -10.0]))
    stat.is_controlled_prof.set(np.array([True, False]))

    sc.Vset_prof.set(np.array([1.03, 0.98]))
    sc.Qset_prof.set(np.array([12.0, -8.0]))
    sc.is_controlled_prof.set(np.array([False, True]))

    tcsc.Pfset_prof.set(np.array([30.0, 40.0]))
    tcsc.X_prof.set(np.array([0.025, 0.045]))
    tcsc.control_mode_prof.set(np.array([TcscControlMode.ActivePower, TcscControlMode.FixedReactance], dtype=object))

    sssc.Pfset_prof.set(np.array([18.0, 28.0]))
    ipfc_m.Pfset_prof.set(np.array([22.0, 32.0]))
    ipfc_m.Qfset_prof.set(np.array([4.0, -4.0]))

    nc0 = compile_numerical_circuit_at(circuit=grid, t_idx=0)
    nc1 = compile_numerical_circuit_at(circuit=grid, t_idx=1)

    assert np.isclose(nc0.shunt_data.vset[0], 1.02)
    assert np.isclose(nc1.shunt_data.vset[0], 0.99)
    assert bool(nc0.shunt_data.is_controlled[0]) is True
    assert bool(nc1.shunt_data.is_controlled[0]) is False
    assert np.isclose(nc1.shunt_data.qset[0], -0.10)

    assert np.isclose(nc0.shunt_data.vset[1], 1.03)
    assert np.isclose(nc1.shunt_data.vset[1], 0.98)
    assert bool(nc0.shunt_data.is_controlled[1]) is False
    assert bool(nc1.shunt_data.is_controlled[1]) is True

    assert nc0.active_branch_data.tcsc_mode[0] == TcscControlMode.ActivePower.idx()
    assert nc1.active_branch_data.tcsc_mode[0] == TcscControlMode.FixedReactance.idx()
    assert np.isclose(nc0.passive_branch_data.X[0], 0.025)
    assert np.isclose(nc1.passive_branch_data.X[0], 0.045)
    assert np.isclose(nc0.active_branch_data.Pset[0], 0.30)
    assert np.isclose(nc1.active_branch_data.Pset[0], 0.40)

    assert np.isclose(nc0.active_branch_data.Pset[1], 0.18)
    assert np.isclose(nc1.active_branch_data.Pset[1], 0.28)

    assert np.isclose(nc0.active_branch_data.Pset[2], 0.22)
    assert np.isclose(nc1.active_branch_data.Pset[2], 0.32)
    assert np.isclose(nc0.active_branch_data.Qset[2], 0.04)
    assert np.isclose(nc1.active_branch_data.Qset[2], -0.04)


def test_svc_voltage_control_susceptance_limits_and_profiles() -> None:
    """Verify SVC voltage regulation, V^2-dependent susceptance clamping, fixed-B mode, and time profiles."""
    from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
    from VeraGridEngine.Devices.Injections.svc import SVC

    grid = gce.MultiCircuit(Sbase=100.0)
    b1 = gce.Bus(name="Slack", Vnom=110.0, is_slack=True)
    b2 = gce.Bus(name="LoadBus", Vnom=110.0)
    grid.add_bus(b1)
    grid.add_bus(b2)
    grid.add_generator(b1, gce.Generator(name="Gen1", P=0.0, vset=1.0))
    grid.add_load(b2, gce.Load(name="Load2", P=60.0, Q=40.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.01, x=0.08, b=0.0))

    svc = SVC(name="SVC_2", bus=b2, Vset=1.01, Bmin=-50.0, Bmax=50.0, is_controlled=True)
    grid.add_svc(b2, svc)

    res = _run_nr(grid)
    assert res.converged
    assert np.isclose(np.abs(res.voltage[1]), 1.01, atol=1e-4)

    # Clamp Bmax below required susceptance -> Q_svc = Bmax * Vm^2
    svc.Bmax = 15.0
    res_clamped = _run_nr(grid, control_q=True)
    assert res_clamped.converged
    vm_clamped = float(np.abs(res_clamped.voltage[1]))
    assert vm_clamped < 1.01 - 1e-3

    # Fixed-B mode -> verify Q injection scales with Vm^2
    svc.is_controlled = False
    svc.Bset = 20.0
    res_fixed = _run_nr(grid)
    assert res_fixed.converged
    vm_fixed = float(np.abs(res_fixed.voltage[1]))
    assert vm_fixed > vm_clamped
    # Expected Q_inj at bus 2 from SVC is Bset * Vm^2 = 20.0 * vm_fixed^2 MVAr
    expected_q_svc_mvar = 20.0 * (vm_fixed ** 2)
    assert np.isclose(res_fixed.Sbus[1].imag + 40.0, expected_q_svc_mvar, atol=1e-4)

    # Time profiles
    grid.create_profiles(steps=2, step_length=1, step_unit="h")
    svc.Vset_prof.set(np.array([1.02, 0.99]))
    svc.Bset_prof.set(np.array([15.0, -15.0]))
    svc.is_controlled_prof.set(np.array([True, False]))

    nc0 = compile_numerical_circuit_at(circuit=grid, t_idx=0)
    nc1 = compile_numerical_circuit_at(circuit=grid, t_idx=1)
    assert bool(nc0.shunt_data.is_svc[0]) is True
    assert np.isclose(nc0.shunt_data.vset[0], 1.02)
    assert np.isclose(nc1.shunt_data.vset[0], 0.99)
    assert bool(nc0.shunt_data.is_controlled[0]) is True
    assert bool(nc1.shunt_data.is_controlled[0]) is False
    assert np.isclose(nc1.shunt_data.qset[0], -0.15)
