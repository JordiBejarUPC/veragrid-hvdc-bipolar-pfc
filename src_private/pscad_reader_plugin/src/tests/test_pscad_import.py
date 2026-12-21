# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import os
import zipfile
from pathlib import Path

import pytest

from VeraGridEngine.api import power_flow
from pscad_reader_plugin.pscad_to_veragrid import pscad_to_veragrid
from pscad_reader_plugin.pscad_parser import transform_port_offset
from pscad_reader_plugin.pscad_units import parse_pscad_float


EXAMPLES_ZIP = Path("/home/santi/Descargas/CompatPSCAD/PSCAD/5.1.0/ZIPs/Examples.zip")


def test_pscad_units_parsing() -> None:
    """
    Verify PSCAD unit string parsing and SI prefix conversion.
    """
    assert parse_pscad_float("230.0 [kV]", target_unit="kV") == pytest.approx(230.0)
    assert parse_pscad_float("230000 [V]", target_unit="kV") == pytest.approx(230.0)
    assert parse_pscad_float("100 [uF]", target_unit="F") == pytest.approx(100e-6)
    assert parse_pscad_float("10 [mH]", target_unit="H") == pytest.approx(0.01)
    assert parse_pscad_float("20.0 [km]", target_unit="km") == pytest.approx(20.0)
    assert parse_pscad_float("$(Vbase)", target_unit="kV", substitutions={"Vbase": "138.0 [kV]"}) == pytest.approx(138.0)
    assert parse_pscad_float("#NaN", default=1.0) == pytest.approx(1.0)


def test_pscad_orient_transforms() -> None:
    """
    Verify all 8 PSCAD component orientation transformations.
    """
    assert transform_port_offset(36, -18, 0) == (36, -18)
    assert transform_port_offset(36, -18, 1) == (18, 36)
    assert transform_port_offset(36, -18, 2) == (-36, 18)
    assert transform_port_offset(0, -18, 3) == (-18, 0)
    assert transform_port_offset(36, -18, 4) == (-36, -18)
    assert transform_port_offset(36, -18, 5) == (18, -36)
    assert transform_port_offset(36, -18, 6) == (36, 18)
    assert transform_port_offset(36, -18, 7) == (-18, 36)


def test_pscad_synthetic_case_and_power_flow(tmp_path: Path) -> None:
    """
    Verify importing a synthetic 3-bus PSCAD .pscx case and running power flow in VeraGrid.
    """
    pscx_xml = """<project name="test_grid" Target="EMTDC" version="5.0.2" schema="">
  <paramlist name="Settings">
    <param name="time_duration" value="0.5" />
    <param name="time_step" value="50" />
    <param name="description" value="Synthetic 3-bus PSCAD test" />
  </paramlist>
  <definitions>
    <Definition classid="StationDefn" name="Station">
      <schematic classid="StationCanvas">
        <Wire classid="WireBranch" name="Main" x="0" y="0" defn="Main" />
      </schematic>
    </Definition>
    <Definition classid="UserCmpDefn" name="Main">
      <schematic classid="UserCanvas">
        <User classid="UserCmp" name="Src1" defn="master:source_3" id="1" x="108" y="180" orient="0">
          <paramlist>
            <param name="Name" value="GridSource" />
            <param name="View" value="1" />
            <param name="Grnd" value="1" />
            <param name="Vm" value="230.0 [kV]" />
            <param name="Sbase" value="100.0 [MVA]" />
            <param name="Vpu" value="1.02" />
            <param name="f" value="50.0 [Hz]" />
          </paramlist>
        </User>
        <Wire classid="Bus" id="2" x="144" y="144" orient="0">
          <vertex x="0" y="0" />
          <vertex x="0" y="72" />
          <paramlist>
            <param name="Name" value="HV_Bus" />
            <param name="BaseKV" value="230.0" />
          </paramlist>
        </Wire>
        <User classid="UserCmp" name="T1" defn="master:xfmr-3p2w" id="3" x="216" y="180" orient="0">
          <paramlist>
            <param name="Name" value="MainTx" />
            <param name="View" value="1" />
            <param name="Tmva" value="100.0 [MVA]" />
            <param name="V1" value="230.0 [kV]" />
            <param name="V2" value="110.0 [kV]" />
            <param name="Xl" value="0.1" />
            <param name="CuL" value="0.005" />
          </paramlist>
        </User>
        <Wire classid="WireOrthogonal" id="4" x="144" y="180">
          <vertex x="0" y="0" />
          <vertex x="18" y="0" />
        </Wire>
        <Wire classid="TLine" name="Main:Line1" id="5" x="252" y="180">
          <vertex x="0" y="0" />
          <vertex x="108" y="0" />
          <User classid="UserCmp" name="Line1" defn="test_grid:Line1" id="5">
            <paramlist>
              <param name="Name" value="Line_110kV" />
              <param name="Length" value="25.0 [km]" />
              <param name="Freq" value="50.0 [Hz]" />
            </paramlist>
          </User>
        </Wire>
        <User classid="UserCmp" name="Load1" defn="master:fixed_load" id="6" x="360" y="198" orient="0">
          <paramlist>
            <param name="Name" value="CityLoad" />
            <param name="PO" value="10.0 [MW]" />
            <param name="QO" value="3.0 [MVAR]" />
            <param name="VBO" value="63.5085 [kV]" />
          </paramlist>
        </User>
      </schematic>
    </Definition>
  </definitions>
</project>
"""
    pscx_path = tmp_path / "test_grid.pscx"
    pscx_path.write_text(pscx_xml, encoding="utf-8")

    grid = pscad_to_veragrid(str(pscx_path))

    assert grid is not None
    assert grid.name == "test_grid"
    assert grid.fBase == pytest.approx(50.0)
    assert len(grid.buses) == 3
    assert len(grid.generators) == 1
    assert len(grid.transformers2w) == 1
    assert len(grid.lines) == 1
    assert len(grid.loads) == 1
    assert grid.loads[0].P == pytest.approx(30.0)
    assert grid.loads[0].Q == pytest.approx(9.0)

    pf_res = power_flow(grid)
    assert pf_res.converged


@pytest.mark.skipif(not EXAMPLES_ZIP.exists(), reason="PSCAD Examples.zip not available")
def test_pscad_real_examples_from_zip(tmp_path: Path) -> None:
    """
    Verify importing real PSCAD 5.x .pscx example files from Examples.zip.
    """
    cases = [
        "FixedLoad/fixedload.pscx",
        "HVDCCigre/Cigre_Benchmark.pscx",
        "ActiveFilters/Series_AF.pscx",
    ]
    with zipfile.ZipFile(EXAMPLES_ZIP, "r") as zf:
        for rel_case in cases:
            out_file = tmp_path / os.path.basename(rel_case)
            out_file.write_bytes(zf.read(rel_case))

            grid = pscad_to_veragrid(str(out_file))
            assert grid is not None
            assert len(grid.buses) > 0
