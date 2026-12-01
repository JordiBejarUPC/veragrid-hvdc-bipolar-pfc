# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import os
from pathlib import Path
import sys
import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSave, FileSavingOptions
from VeraGridEngine.IO.iidm import iidm_to_veragrid, parse_xiidm_file, veragrid_to_iidm
from VeraGridEngine.enumerations import FileType


def test_parse_ucte_network_xiidm() -> None:
    """
    Verify standalone parsing of the repository's network.xiidm fixture.
    """
    repo_root: Path = Path(__file__).resolve().parents[4]
    xiidm_path: Path = repo_root / "src" / "tests" / "data" / "grids" / "ucte" / "network.xiidm"
    assert xiidm_path.exists()

    logger: Logger = Logger()
    grid: gce.MultiCircuit = FileOpen(str(xiidm_path)).open()
    assert not logger.has_logs()
    assert len(grid.substations) == 3
    assert len(grid.voltage_levels) == 6
    assert len(grid.buses) == 9
    assert len(grid.lines) == 2
    assert len(grid.transformers2w) == 2
    assert len(grid.generators) == 1
    assert len(grid.loads) == 1
    assert len(grid.boundary_equivalents) == 3  # 3 unpaired dangling lines
    assert len(grid.switch_devices) == 3

    # Verify generator Vset converted to p.u. (24.5 kV / 27.0 kV)
    gen: gce.Generator = grid.generators[0]
    assert abs(gen.Vset - (24.5 / 27.0)) < 1e-6
    assert abs(gen.P - 607.0) < 1e-6


def test_node_breaker_and_roundtrip_bz2(tmp_path: Path) -> None:
    """
    Verify NODE_BREAKER topology resolution and .xiidm.bz2 roundtrip.
    """
    nb_xml: str = """<?xml version="1.0" encoding="UTF-8"?>
<iidm:network xmlns:iidm="http://www.powsybl.org/schema/iidm/1_15" id="nb_net" caseDate="2024-01-01T00:00:00.000+00:00" forecastDistance="0" sourceFormat="test" minimumValidationLevel="STEADY_STATE_HYPOTHESIS">
    <iidm:substation id="S1" country="ES">
        <iidm:voltageLevel id="VL1" nominalV="220.0" topologyKind="NODE_BREAKER">
            <iidm:nodeBreakerTopology>
                <iidm:busbarSection id="BBS1" node="0"/>
                <iidm:busbarSection id="BBS2" node="1"/>
                <iidm:busbarSection id="BBS3" node="2"/>
                <iidm:internalConnection node1="0" node2="2"/>
                <iidm:switch id="SW_C" kind="BREAKER" retained="false" open="false" node1="2" node2="3"/>
                <iidm:switch id="SW_R" kind="BREAKER" retained="true" open="false" node1="0" node2="1"/>
            </iidm:nodeBreakerTopology>
            <iidm:generator id="G1" energySource="HYDRO" minP="0.0" maxP="200.0" voltageRegulatorOn="true" targetP="100.0" targetQ="0.0" targetV="220.0" node="3">
                <iidm:minMaxReactiveLimits minQ="-50.0" maxQ="50.0"/>
            </iidm:generator>
        </iidm:voltageLevel>
        <iidm:voltageLevel id="VL2" nominalV="220.0" topologyKind="BUS_BREAKER">
            <iidm:busBreakerTopology>
                <iidm:bus id="B2" v="220.0" angle="0.0"/>
            </iidm:busBreakerTopology>
            <iidm:load id="L1" loadType="UNDEFINED" p0="95.0" q0="20.0" bus="B2" connectableBus="B2"/>
            <iidm:shunt id="SH1" sectionCount="1" voltageRegulatorOn="false" bus="B2" connectableBus="B2">
                <iidm:shuntLinearModel bPerSection="0.0001" gPerSection="0.0" maximumSectionCount="1"/>
            </iidm:shunt>
        </iidm:voltageLevel>
    </iidm:substation>
    <iidm:line id="L_1_2" r="1.0" x="10.0" g1="0.0" b1="0.0" g2="0.0" b2="0.0" voltageLevelId1="VL1" node1="0" voltageLevelId2="VL2" bus2="B2" connectableBus2="B2"/>
    <iidm:extension id="G1">
        <iidm:slackTerminal id="G1"/>
    </iidm:extension>
</iidm:network>
"""
    xml_file: Path = tmp_path / "nb_test.xiidm"
    xml_file.write_text(nb_xml, encoding="utf-8")

    circuit = parse_xiidm_file(str(xml_file))
    assert circuit.iidm_version == "1_15"

    grid: gce.MultiCircuit = iidm_to_veragrid(str(xml_file))
    assert len(grid.buses) == 4  # Three physical sections plus the bus-breaker bus.
    assert len(grid.switch_devices) == 2  # Retained switch and the preserved internal connection.
    assert len(grid.generators) == 1
    assert len(grid.loads) == 1
    assert len(grid.shunts) == 1
    assert len(grid.lines) == 1
    assert any(b.is_slack for b in grid.buses)
    # The physical sections are collapsed only in the numerical circuit.
    numerical = gce.compile_numerical_circuit_at(grid)
    islands = numerical.split_into_islands()
    assert len(islands) == 1
    assert islands[0].nbus == 2
    assert len(grid.buses) == 4
    # Distinct IIDM sections remain distinct until numerical topology processing.
    sections: dict[str, gce.BusBar] = {section.code: section for section in grid.bus_bars}
    assert set(sections) == {"BBS1", "BBS2", "BBS3"}
    assert sum(bus.bus_bar is sections["BBS1"] for bus in grid.buses) == 1
    assert sum(bus.bus_bar is sections["BBS3"] for bus in grid.buses) == 1
    section_buses: list[gce.Bus] = [bus for bus in grid.buses if bus.bus_bar is sections["BBS2"]]
    assert len(section_buses) == 1
    # Several calculation nodes may refer to the same physical busbar.
    extra: gce.Bus = gce.Bus(name="extra section node", bus_bar=sections["BBS2"])
    grid.add_bus(extra)
    assert sections["BBS1"].voltage_level.code == "VL1"
    assert sections["BBS1"].voltage_level.substation.code == "S1"

    # Native project persistence must keep the original IDs and their bus links.
    project_file: Path = tmp_path / "node_breaker.veragrid"
    FileSave(circuit=grid, file_name=str(project_file)).save()
    restored: gce.MultiCircuit = FileOpen(str(project_file)).open()
    restored_sections: dict[str, gce.BusBar] = {section.code: section for section in restored.bus_bars}
    assert set(restored_sections) == {"BBS1", "BBS2", "BBS3"}
    assert sum(bus.bus_bar is restored_sections["BBS2"] for bus in restored.buses) == 2
    assert sum(bus.bus_bar is restored_sections["BBS1"] for bus in restored.buses) == 1
    assert sum(bus.bus_bar is restored_sections["BBS3"] for bus in restored.buses) == 1

    pf_res = gce.power_flow(grid)
    assert pf_res.converged

    # Roundtrip to .xiidm.bz2 via FileSave and FileOpen
    bz2_file: Path = tmp_path / "roundtrip.xiidm.bz2"
    save_opts: FileSavingOptions = FileSavingOptions(file_type=FileType.Iidm, scn_idx=0)
    FileSave(circuit=grid, file_name=str(bz2_file), options=save_opts).save()
    assert bz2_file.exists()

    grid_rt: gce.MultiCircuit = FileOpen(str(bz2_file)).open()
    assert len(grid_rt.buses) == len(grid.buses)
    assert len(grid_rt.lines) == len(grid.lines)
    assert len(grid_rt.generators) == len(grid.generators)
    assert len(grid_rt.loads) == len(grid.loads)
    assert len(grid_rt.shunts) == len(grid.shunts)

    pf_rt = gce.power_flow(grid_rt)
    assert pf_rt.converged


def test_no_pypowsybl_dependency() -> None:
    """
    Ensure pypowsybl is not imported by VeraGridEngine.IO.iidm.
    """
    assert "pypowsybl" not in sys.modules
    assert not os.path.exists(
        Path(__file__).resolve().parents[3] / "VeraGridEngine" / "IO" / "iidm" / "iidm_parser_pypowsybl.py"
    )


def test_exponential_zip_dc_and_extensions_roundtrip(tmp_path: Path) -> None:
    """
    Verify exponentialModel, zipModel, detailed DC grid, overloadManagementSystem,
    voltageAngleLimit, and substationPosition parsing, conversion, and roundtrip.
    """
    from VeraGridEngine.enumerations import LoadModelType

    xml_text: str = """<?xml version="1.0" encoding="UTF-8"?>
<iidm:network xmlns:iidm="http://www.powsybl.org/schema/iidm/1_15" xmlns:slt="http://www.powsybl.org/schema/iidm/ext/slack_terminal/1_5" id="full_test" caseDate="2025-01-01T00:00:00.000+00:00" forecastDistance="0" sourceFormat="test" minimumValidationLevel="STEADY_STATE_HYPOTHESIS">
    <iidm:dcNode id="DCN1" nominalV="320.0" v="320.0"/>
    <iidm:dcNode id="DCN2" nominalV="320.0" v="318.5"/>
    <iidm:dcLine id="DCL1" dcNode1="DCN1" dcNode2="DCN2" r="1.5" connected1="true" connected2="true"/>
    <iidm:substation id="S1" country="ES">
        <iidm:voltageLevel id="VL1" nominalV="110.0" topologyKind="BUS_BREAKER">
            <iidm:busBreakerTopology>
                <iidm:bus id="B1" v="112.2" angle="0.0"/>
                <iidm:bus id="B2" v="110.0" angle="0.0"/>
            </iidm:busBreakerTopology>
            <iidm:generator id="G1" energySource="HYDRO" minP="0.0" maxP="200.0" voltageRegulatorOn="true" targetP="100.0" targetQ="0.0" targetV="112.2" bus="B1" connectableBus="B1">
                <iidm:minMaxReactiveLimits minQ="-80.0" maxQ="80.0"/>
            </iidm:generator>
            <iidm:load id="LD_EXP" loadType="UNDEFINED" p0="50.0" q0="15.0" bus="B2" connectableBus="B2">
                <iidm:exponentialModel np="1.5" nq="2.0"/>
            </iidm:load>
            <iidm:load id="LD_ZIP" loadType="UNDEFINED" p0="30.0" q0="10.0" bus="B2" connectableBus="B2">
                <iidm:zipModel c0p="0.5" c1p="0.3" c2p="0.2" c0q="0.6" c1q="0.2" c2q="0.2"/>
            </iidm:load>
        </iidm:voltageLevel>
        <iidm:overloadManagementSystem id="OMS1" enabled="true" monitoredElementId="L12" side="ONE">
            <iidm:branchTripping key="T1" currentLimit="500.0" openAction="true" branchId="L12" side="ONE"/>
        </iidm:overloadManagementSystem>
    </iidm:substation>
    <iidm:line id="L12" r="1.2" x="9.6" g1="0.0" b1="0.0" g2="0.0" b2="0.0" voltageLevelId1="VL1" bus1="B1" connectableBus1="B1" voltageLevelId2="VL1" bus2="B2" connectableBus2="B2"/>
    <iidm:voltageAngleLimit id="VAL1" highLimit="30.0" lowLimit="-30.0">
        <iidm:from id="L12" side="ONE"/>
        <iidm:to id="L12" side="TWO"/>
    </iidm:voltageAngleLimit>
    <iidm:extension id="VL1">
        <slt:slackTerminal id="G1"/>
    </iidm:extension>
    <iidm:extension id="S1">
        <iidm:substationPosition>
            <iidm:coordinate latitude="41.3851" longitude="2.1734"/>
        </iidm:substationPosition>
    </iidm:extension>
</iidm:network>
"""
    xiidm_path: Path = tmp_path / "full_features.xiidm"
    xiidm_path.write_text(xml_text, encoding="utf-8")

    parsed = parse_xiidm_file(str(xiidm_path))
    assert len(parsed.dc_nodes) == 2
    assert len(parsed.dc_lines) == 1
    assert len(parsed.voltage_angle_limits) == 1
    assert len(parsed.substations[0].overload_management_systems) == 1
    assert len(parsed.substation_positions) == 1

    grid: gce.MultiCircuit = iidm_to_veragrid(str(xiidm_path))
    assert abs(grid.substations[0].latitude - 41.3851) < 1e-6
    assert abs(grid.substations[0].longitude - 2.1734) < 1e-6
    assert len(grid.dc_lines) == 1

    exp_loads = [ld for ld in grid.loads if ld.load_model == LoadModelType.EXPONENTIAL]
    zip_loads = [ld for ld in grid.loads if ld.load_model == LoadModelType.ZIP]
    assert len(exp_loads) == 1
    assert len(zip_loads) == 1
    assert abs(exp_loads[0].alpha - 1.5) < 1e-6
    assert abs(exp_loads[0].beta - 2.0) < 1e-6

    pf_res = gce.power_flow(grid)
    assert pf_res.converged

    rt_path: Path = tmp_path / "full_features_rt.xiidm"
    veragrid_to_iidm(grid=grid, file_path=str(rt_path))
    grid_rt: gce.MultiCircuit = iidm_to_veragrid(str(rt_path))
    pf_rt = gce.power_flow(grid_rt)
    assert pf_rt.converged
    assert abs(grid_rt.substations[0].latitude - 41.3851) < 1e-6
    assert len(grid_rt.dc_lines) == 1


def test_boundary_equivalent_pf_and_iidm_roundtrip(tmp_path: Path) -> None:
    """
    Verify BoundaryEquivalent CRUD, LoadData compilation, power flow, and IIDM DanglingLine roundtrip
    without adding fictitious calculation buses.
    """
    grid: gce.MultiCircuit = gce.MultiCircuit()
    sub: gce.Substation = gce.Substation(name="S1", latitude=41.0, longitude=2.0)
    vl: gce.VoltageLevel = gce.VoltageLevel(name="VL1", Vnom=110.0, substation=sub)
    grid.add_substation(sub)
    grid.add_voltage_level(vl)

    b1: gce.Bus = gce.Bus(name="B1", Vnom=110.0, is_slack=True, substation=sub, voltage_level=vl)
    b2: gce.Bus = gce.Bus(name="B2", Vnom=110.0, substation=sub, voltage_level=vl)
    grid.add_bus(b1)
    grid.add_bus(b2)

    grid.add_generator(b1, gce.Generator(name="G1", P=50.0, vset=1.0))
    grid.add_line(gce.Line(bus_from=b1, bus_to=b2, name="L12", r=0.01, x=0.05))

    be: gce.BoundaryEquivalent = gce.BoundaryEquivalent(
        name="BE1",
        code="DL_BOUNDARY",
        P=30.0,
        Q=10.0,
        G=2.0,
        B=-1.0,
        r=0.5,
        x=2.5,
        g=2.0 / (110.0 * 110.0),
        b=-1.0 / (110.0 * 110.0),
        pairing_key="PK_1",
    )
    grid.add_boundary_equivalent(b2, be)

    assert len(grid.buses) == 2
    assert len(grid.boundary_equivalents) == 1
    assert len(grid.loads) == 0

    pf_res = gce.power_flow(grid)
    assert pf_res.converged
    # Active power delivered to B2 must include P (~30 MW) + G * V^2 (~2 MW)
    assert abs((-pf_res.St[0].real) - 32.0) < 1.5

    xiidm_path: Path = tmp_path / "boundary_eq.xiidm"
    veragrid_to_iidm(grid=grid, file_path=str(xiidm_path))
    parsed = parse_xiidm_file(str(xiidm_path))
    assert len(parsed.substations[0].voltage_levels[0].dangling_lines) == 1
    dl = parsed.substations[0].voltage_levels[0].dangling_lines[0]
    assert dl.pairingKey == "PK_1"
    assert abs(dl.r - 0.5) < 1e-6
    assert abs(dl.x - 2.5) < 1e-6

    grid_rt: gce.MultiCircuit = iidm_to_veragrid(str(xiidm_path))
    assert len(grid_rt.buses) == 2
    assert len(grid_rt.loads) == 0
    assert len(grid_rt.boundary_equivalents) == 1
    be_rt = grid_rt.boundary_equivalents[0]
    assert abs(be_rt.P - 30.0) < 1e-6
    assert abs(be_rt.Q - 10.0) < 1e-6
    assert abs(be_rt.G - 2.0) < 1e-6
    assert abs(be_rt.B - (-1.0)) < 1e-6
    assert be_rt.pairing_key == "PK_1"

    pf_rt = gce.power_flow(grid_rt)
    assert pf_rt.converged
    assert abs(pf_rt.St[0].real - pf_res.St[0].real) < 1e-6


def test_boundary_equivalent_matches_full_dangling_line_expansion() -> None:
    """
    Verify that BoundaryEquivalent produces the same terminal bus voltage and
    upstream branch flow as an explicit pi-line + boundary-node expansion.
    """
    import numpy as np

    v_nom: float = 110.0
    z_base: float = (v_nom * v_nom) / 100.0
    r_dl: float = 2.0
    x_dl: float = 10.0
    g_dl: float = 1.0e-4
    b_dl: float = 2.0e-4
    p0_dl: float = 30.0
    q0_dl: float = 10.0

    # Grid A: 2-bus grid with BoundaryEquivalent (no extra calculation node)
    grid_be: gce.MultiCircuit = gce.MultiCircuit()
    b1_a: gce.Bus = gce.Bus(name="B1", Vnom=v_nom, is_slack=True)
    b2_a: gce.Bus = gce.Bus(name="B2", Vnom=v_nom)
    grid_be.add_bus(b1_a)
    grid_be.add_bus(b2_a)
    grid_be.add_generator(b1_a, gce.Generator(name="G1", P=50.0, vset=1.0))
    grid_be.add_line(gce.Line(bus_from=b1_a, bus_to=b2_a, name="L12", r=1.0 / z_base, x=5.0 / z_base))
    grid_be.add_boundary_equivalent(
        b2_a,
        gce.BoundaryEquivalent(
            name="DL1",
            P=p0_dl,
            Q=q0_dl,
            G=g_dl * v_nom * v_nom,
            B=b_dl * v_nom * v_nom,
            r=r_dl,
            x=x_dl,
            g=g_dl,
            b=b_dl,
        ),
    )

    # Grid B: 3-bus grid with explicit pi-line and boundary bus
    grid_exp: gce.MultiCircuit = gce.MultiCircuit()
    b1_b: gce.Bus = gce.Bus(name="B1", Vnom=v_nom, is_slack=True)
    b2_b: gce.Bus = gce.Bus(name="B2", Vnom=v_nom)
    b3_b: gce.Bus = gce.Bus(name="B_boundary", Vnom=v_nom)
    grid_exp.add_bus(b1_b)
    grid_exp.add_bus(b2_b)
    grid_exp.add_bus(b3_b)
    grid_exp.add_generator(b1_b, gce.Generator(name="G1", P=50.0, vset=1.0))
    grid_exp.add_line(gce.Line(bus_from=b1_b, bus_to=b2_b, name="L12", r=1.0 / z_base, x=5.0 / z_base))
    grid_exp.add_line(
        gce.Line(
            bus_from=b2_b,
            bus_to=b3_b,
            name="DL1_line",
            r=r_dl / z_base,
            x=x_dl / z_base,
            g=g_dl * z_base,
            b=b_dl * z_base,
        )
    )
    grid_exp.add_load(b3_b, gce.Load(name="DL1_load", P=p0_dl, Q=q0_dl))

    res_be = gce.power_flow(grid_be)
    res_exp = gce.power_flow(grid_exp)
    assert res_be.converged
    assert res_exp.converged

    assert abs(abs(res_be.voltage[1]) - abs(res_exp.voltage[1])) < 1e-6
    assert abs(np.angle(res_be.voltage[1]) - np.angle(res_exp.voltage[1])) < 1e-6
    assert abs(res_be.Sf[0].real - res_exp.Sf[0].real) < 1e-4
    assert abs(res_be.Sf[0].imag - res_exp.Sf[0].imag) < 1e-4


def test_detailed_vsc_and_lcc_roundtrip(tmp_path: Path) -> None:
    """
    Verify detailed IIDM VoltageSourceConverter (VSC) and LineCommutatedConverter (LCC)
    roundtrip with VeraGrid VSC and LCC devices on a detailed DC grid.
    """
    from VeraGridEngine.enumerations import ConverterControlType, LccControlType

    grid: gce.MultiCircuit = gce.MultiCircuit()
    sub: gce.Substation = gce.Substation(name="S1")
    vl: gce.VoltageLevel = gce.VoltageLevel(name="VL1", Vnom=220.0, substation=sub)
    grid.add_substation(sub)
    grid.add_voltage_level(vl)

    b_ac1: gce.Bus = gce.Bus(name="AC1", Vnom=220.0, is_slack=True, substation=sub, voltage_level=vl)
    b_ac2: gce.Bus = gce.Bus(name="AC2", Vnom=220.0, substation=sub, voltage_level=vl)
    b_dc1: gce.Bus = gce.Bus(name="DC1", Vnom=320.0, is_dc=True)
    b_dc2: gce.Bus = gce.Bus(name="DC2", Vnom=320.0, is_dc=True)
    for b in (b_ac1, b_ac2, b_dc1, b_dc2):
        grid.add_bus(b)

    grid.add_generator(b_ac1, gce.Generator(name="G1", P=50.0, vset=1.0))
    grid.add_dc_line(gce.DcLine(bus_from=b_dc1, bus_to=b_dc2, name="DCL1", r=0.005))

    vsc_dev: gce.VSC = gce.VSC(
        bus_from=b_dc1,
        bus_to=b_ac1,
        name="VSC_1",
        code="VSC_1",
        alpha1=0.5,
        alpha2=0.01,
        alpha3=0.002,
        control1=ConverterControlType.Vm_ac,
        control1_val=1.02,
        control2=ConverterControlType.Vm_dc,
        control2_val=1.0,
    )
    grid.add_vsc(vsc_dev)

    lcc_dev: gce.LCC = gce.LCC(
        bus_from=b_dc2,
        bus_to=b_ac2,
        name="LCC_1",
        code="LCC_1",
        lcc_control=LccControlType.DcPower,
        control_setpoint=40.0,
    )
    grid.add_lcc(lcc_dev)

    xiidm_path: Path = tmp_path / "vsc_lcc_rt.xiidm"
    veragrid_to_iidm(grid=grid, file_path=str(xiidm_path))
    parsed = parse_xiidm_file(str(xiidm_path))
    assert len(parsed.substations[0].voltage_levels[0].voltage_source_converters) == 1
    assert len(parsed.substations[0].voltage_levels[0].line_commutated_converters) == 1

    grid_rt: gce.MultiCircuit = iidm_to_veragrid(str(xiidm_path))
    assert len(grid_rt.get_vsc()) == 1
    assert len(grid_rt.get_lcc()) == 1
    vsc_rt = grid_rt.get_vsc()[0]
    lcc_rt = grid_rt.get_lcc()[0]
    assert vsc_rt.control1 == ConverterControlType.Vm_ac
    assert abs(vsc_rt.control1_val - 1.02) < 1e-6
    assert vsc_rt.control2 == ConverterControlType.Vm_dc
    assert abs(vsc_rt.control2_val - 1.0) < 1e-6
    assert abs(vsc_rt.alpha1 - 0.5) < 1e-6
    assert lcc_rt.lcc_control == LccControlType.DcPower
    assert abs(lcc_rt.control_setpoint - 40.0) < 1e-6
