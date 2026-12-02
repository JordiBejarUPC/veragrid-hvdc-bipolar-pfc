# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import time
from typing import Dict, List

import numpy as np

REPO_ROOT: Path = Path(__file__).resolve().parents[2]
SRC_ROOT: Path = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

import VeraGridEngine.api as vg
from VeraGridEngine.IO.iidm.veragrid_to_iidm import veragrid_to_iidm


BENCH_ROOT: Path = Path(__file__).resolve().parent
FIXTURES_DIR: Path = BENCH_ROOT / "fixtures"

POWSYBL_SNIPPET: str = textwrap.dedent(
    """
    import json
    import sys
    import time
    import pypowsybl as pp

    xiidm_path = sys.argv[1]
    t0 = time.perf_counter()
    net = pp.network.load(xiidm_path)
    t_load = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    options = pp.loadflow.Parameters()
    if sys.argv[2] == "stored":
        options.voltage_init_mode = pp.loadflow.VoltageInitMode.PREVIOUS_VALUES
    else:
        pass
    if sys.argv[3] == "aligned":
        options.use_reactive_limits = False
        options.distributed_slack = False
        options.transformer_voltage_control_on = False
        options.phase_shifter_regulation_on = False
    else:
        pass
    lf_res = pp.loadflow.run_ac(net, options)
    t_pf = (time.perf_counter() - t1) * 1000.0

    vl_df = net.get_voltage_levels(attributes=["nominal_v"])
    vl_vnom = {str(idx): float(row["nominal_v"]) for idx, row in vl_df.iterrows()}

    buses_df = net.get_buses(attributes=["v_mag", "v_angle", "voltage_level_id"])
    bus_vm = {}
    bus_va = {}
    for idx, row in buses_df.iterrows():
        vnom = vl_vnom.get(str(row["voltage_level_id"]), 1.0)
        v_mag = float(row["v_mag"])
        bus_vm[str(idx)] = v_mag / vnom if vnom > 0.0 else 0.0
        bus_va[str(idx)] = float(row["v_angle"])

    lines_df = net.get_lines(attributes=["p1", "q1", "connected1", "connected2"])
    tr2_df = net.get_2_windings_transformers(attributes=["p1", "q1"])
    branch_p = {}
    for idx, row in lines_df.iterrows():
        branch_p[str(idx)] = float(row["p1"])
    for idx, row in tr2_df.iterrows():
        branch_p[str(idx)] = float(row["p1"])

    out = {
        "converged": bool(lf_res[0].status == pp.loadflow.ComponentStatus.CONVERGED) if len(lf_res) > 0 else False,
        "load_ms": t_load,
        "pf_ms": t_pf,
        "n_buses": int(len(buses_df)),
        "n_lines": int(len(lines_df)),
        "n_tr2": int(len(tr2_df)),
        "n_switches": int(len(net.get_switches())),
        "n_generators": int(len(net.get_generators())),
        "n_loads": int(len(net.get_loads())),
        "bus_vm": bus_vm,
        "bus_va": bus_va,
        "branch_p": branch_p,
        "line_flows": {str(idx): [float(row["p1"]), float(row["q1"]),
                                   bool(row["connected1"]), bool(row["connected2"])]
                       for idx, row in lines_df.iterrows()},
    }
    print(json.dumps(out))
    """
)


def _check_powsybl_available(python_exe: str) -> bool:
    """
    Check whether pypowsybl is importable in the given Python executable.

    :param python_exe: Python interpreter path.
    :return: True if pypowsybl imports cleanly.
    """
    proc = subprocess.run(
        [python_exe, "-c", "import pypowsybl"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def _run_powsybl_case(python_exe: str, xiidm_path: Path, use_stored_guess: bool = False,
                      aligned_controls: bool = False) -> Dict[str, object]:
    """
    Run PowSyBl load and AC power flow via subprocess on an XIIDM file.

    :param python_exe: Python interpreter path with pypowsybl installed.
    :param xiidm_path: Path to the XIIDM file.
    :param use_stored_guess: Initialize from IIDM stored voltages when available.
    :param aligned_controls: Disable reactive limits, distributed slack and transformer controls.
    :return: Parsed JSON dictionary of PowSyBl metrics and results.
    """
    proc = subprocess.run(
        [python_exe, "-c", POWSYBL_SNIPPET, str(xiidm_path), "stored" if use_stored_guess else "uniform",
         "aligned" if aligned_controls else "default"],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout.strip())


def _extract_veragrid_metrics(grid: vg.MultiCircuit, pf_res: vg.PowerFlowResults) -> Dict[str, object]:
    """
    Extract bus voltages, angles, and branch active power flows from VeraGrid results.

    :param grid: VeraGrid MultiCircuit.
    :param pf_res: VeraGrid PowerFlowResults.
    :return: Dictionary of bus and branch maps.
    """
    bus_vm: Dict[str, float] = dict()
    bus_va: Dict[str, float] = dict()
    for i, b in enumerate(grid.buses):
        key: str = b.code if b.code != "" else b.name
        bus_vm[key] = float(abs(pf_res.voltage[i]))
        bus_va[key] = float(math.degrees(np.angle(pf_res.voltage[i])))

    branch_p: Dict[str, float] = dict()
    for i, br in enumerate(grid.get_branches()):
        key_br: str = br.code if br.code != "" else br.name
        branch_p[key_br] = float(np.real(pf_res.Sf[i]))

    return {
        "n_buses": len(grid.buses),
        "n_lines": len(grid.lines),
        "n_tr2": len(grid.transformers2w),
        "n_switches": len(grid.switch_devices),
        "n_generators": len(grid.generators),
        "n_loads": len(grid.loads),
        "bus_vm": bus_vm,
        "bus_va": bus_va,
        "branch_p": branch_p,
    }


def _compare_maps(left: Dict[str, float], right: Dict[str, float]) -> float:
    """
    Compute maximum absolute difference over matching keys between two maps.

    :param left: Left value dictionary.
    :param right: Right value dictionary.
    :return: Maximum absolute difference, or 0.0 if no overlapping keys.
    """
    common_keys = set(left.keys()) & set(right.keys())
    if len(common_keys) == 0:
        return 0.0
    else:
        return max(abs(left[k] - right[k]) for k in common_keys)


def benchmark_fixture(fixture_path: Path, powsybl_python: str | None) -> Dict[str, object]:
    """
    Run topology, power flow, roundtrip, and optional PowSyBl comparison on one XIIDM fixture.

    :param fixture_path: Path to the .xiidm fixture.
    :param powsybl_python: Optional Python interpreter path with pypowsybl installed.
    :return: Benchmark result dictionary.
    """
    t0: float = time.perf_counter()
    grid = vg.open_file(str(fixture_path))
    vg_parse_ms: float = (time.perf_counter() - t0) * 1000.0

    t1: float = time.perf_counter()
    pf_res = vg.power_flow(grid)
    vg_pf_ms: float = (time.perf_counter() - t1) * 1000.0
    assert pf_res.converged, f"VeraGrid power flow did not converge for {fixture_path.name}"

    vg_metrics = _extract_veragrid_metrics(grid, pf_res)

    # Roundtrip via veragrid_to_iidm -> .xiidm.bz2 -> open_file -> power_flow
    with tempfile.TemporaryDirectory() as tmp_dir:
        rt_path: Path = Path(tmp_dir) / f"{fixture_path.stem}_rt.xiidm.bz2"
        t2: float = time.perf_counter()
        veragrid_to_iidm(grid=grid, file_path=str(rt_path))
        vg_write_ms: float = (time.perf_counter() - t2) * 1000.0

        grid_rt = vg.open_file(str(rt_path))
        pf_rt = vg.power_flow(grid_rt)
        assert pf_rt.converged, f"VeraGrid roundtrip power flow did not converge for {fixture_path.name}"
        rt_metrics = _extract_veragrid_metrics(grid_rt, pf_rt)

    rt_vm_diff: float = _compare_maps(vg_metrics["bus_vm"], rt_metrics["bus_vm"])
    rt_va_diff: float = _compare_maps(vg_metrics["bus_va"], rt_metrics["bus_va"])
    rt_pf_diff: float = _compare_maps(vg_metrics["branch_p"], rt_metrics["branch_p"])

    result: Dict[str, object] = {
        "fixture": fixture_path.name,
        "veragrid": {
            "converged": bool(pf_res.converged),
            "parse_ms": round(vg_parse_ms, 2),
            "pf_ms": round(vg_pf_ms, 2),
            "write_bz2_ms": round(vg_write_ms, 2),
            "n_buses": vg_metrics["n_buses"],
            "n_lines": vg_metrics["n_lines"],
            "n_tr2": vg_metrics["n_tr2"],
            "n_switches": vg_metrics["n_switches"],
            "n_generators": vg_metrics["n_generators"],
            "n_loads": vg_metrics["n_loads"],
        },
        "roundtrip": {
            "converged": bool(pf_rt.converged),
            "n_buses": rt_metrics["n_buses"],
            "n_lines": rt_metrics["n_lines"],
            "n_tr2": rt_metrics["n_tr2"],
            "max_vm_diff_pu": rt_vm_diff,
            "max_va_diff_deg": rt_va_diff,
            "max_pf_diff_mw": rt_pf_diff,
        },
        "powsybl": None,
    }

    if powsybl_python is not None:
        pp_metrics = _run_powsybl_case(powsybl_python, fixture_path)
        result["powsybl"] = {
            "converged": pp_metrics["converged"],
            "load_ms": round(float(pp_metrics["load_ms"]), 2),
            "pf_ms": round(float(pp_metrics["pf_ms"]), 2),
            "n_buses": pp_metrics["n_buses"],
            "n_lines": pp_metrics["n_lines"],
            "n_tr2": pp_metrics["n_tr2"],
            "n_switches": pp_metrics["n_switches"],
            "max_vm_diff_pu": _compare_maps(vg_metrics["bus_vm"], pp_metrics["bus_vm"]),
            "max_va_diff_deg": _compare_maps(vg_metrics["bus_va"], pp_metrics["bus_va"]),
            "max_pf_diff_mw": _compare_maps(vg_metrics["branch_p"], pp_metrics["branch_p"]),
        }
    else:
        pass

    return result


def main() -> None:
    """
    Run the PowSyBl vs VeraGrid IIDM benchmark suite.
    """
    parser = argparse.ArgumentParser(description="PowSyBl vs VeraGrid IIDM benchmark suite")
    parser.add_argument(
        "--powsybl-python",
        type=str,
        default=sys.executable,
        help="Path to Python executable with pypowsybl installed (optional)",
    )
    args = parser.parse_args()

    powsybl_python: str | None = args.powsybl_python if _check_powsybl_available(args.powsybl_python) else None
    if powsybl_python is None:
        print("note: pypowsybl not installed in target Python; running VeraGrid IIDM topology & power flow benchmarks only.")
    else:
        print(f"using pypowsybl from: {powsybl_python}")

    fixtures: List[Path] = [
        REPO_ROOT / "src" / "tests" / "data" / "grids" / "ucte" / "network.xiidm",
        FIXTURES_DIR / "node_breaker_case.xiidm",
        FIXTURES_DIR / "hvdc_svc_case.xiidm",
    ]

    results: List[Dict[str, object]] = list()
    for fx in fixtures:
        if fx.exists():
            res = benchmark_fixture(fx, powsybl_python)
            results.append(res)
            vg_info = res["veragrid"]
            rt_info = res["roundtrip"]
            line_msg: str = (
                f"[{res['fixture']}] "
                f"VG(buses={vg_info['n_buses']}, lines={vg_info['n_lines']}, tr2={vg_info['n_tr2']}, sw={vg_info['n_switches']}, "
                f"parse={vg_info['parse_ms']}ms, pf={vg_info['pf_ms']}ms) | "
                f"RT(dVm={rt_info['max_vm_diff_pu']:.2e}, dVa={rt_info['max_va_diff_deg']:.2e}, dP={rt_info['max_pf_diff_mw']:.2e})"
            )
            if res["powsybl"] is not None:
                pp_info = res["powsybl"]
                line_msg += (
                    f" | PP(buses={pp_info['n_buses']}, load={pp_info['load_ms']}ms, pf={pp_info['pf_ms']}ms, "
                    f"dVm={pp_info['max_vm_diff_pu']:.2e}, dP={pp_info['max_pf_diff_mw']:.2e})"
                )
            else:
                pass
            print(line_msg)
        else:
            print(f"missing fixture: {fx}")

    out_path: Path = BENCH_ROOT / "results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"wrote results to {out_path}")


if __name__ == "__main__":
    main()
