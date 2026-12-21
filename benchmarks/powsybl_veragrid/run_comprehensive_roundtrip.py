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
from typing import Dict, List

import numpy as np

REPO_ROOT: Path = Path(__file__).resolve().parents[2]
SRC_ROOT: Path = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

import VeraGridEngine.api as vg
from VeraGridEngine.IO.iidm.veragrid_to_iidm import veragrid_to_iidm


BENCH_ROOT: Path = Path(__file__).resolve().parent
DEFAULT_POWSYBL_PYTHON: Path = REPO_ROOT / ".venv-pypowsybl" / "bin" / "python"
POWSYBL_CORE_IIDM: Path = Path("/home/santi/Git/GitHub/powsybl-core/iidm/iidm-serde/src")

POWSYBL_GEN_SNIPPET: str = textwrap.dedent(
    """
    import json
    import sys
    import pypowsybl as pp

    out_dir = sys.argv[1]
    factories = {
        "ieee9": pp.network.create_ieee9,
        "ieee14": pp.network.create_ieee14,
        "ieee30": pp.network.create_ieee30,
        "ieee57": pp.network.create_ieee57,
        "ieee118": pp.network.create_ieee118,
        "eurostag_tutorial_1": pp.network.create_eurostag_tutorial_example1_network,
        "four_substations_nb": pp.network.create_four_substations_node_breaker_network,
        "micro_grid_be": pp.network.create_micro_grid_be_network,
        "micro_grid_nl": pp.network.create_micro_grid_nl_network,
    }
    manifest = {}
    for name, fn in factories.items():
        net = fn()
        xiidm_path = f"{out_dir}/{name}.xiidm"
        net.save(xiidm_path, format="XIIDM")
        manifest[name] = xiidm_path
    print(json.dumps(manifest))
    """
)

POWSYBL_LOAD_AND_PF_SNIPPET: str = textwrap.dedent(
    """
    import json
    import sys
    import pypowsybl as pp

    xiidm_path = sys.argv[1]
    net = pp.network.load(xiidm_path)
    lf_res = pp.loadflow.run_ac(net)
    vl_df = net.get_voltage_levels(attributes=["nominal_v"])
    vl_vnom = {str(idx): float(row["nominal_v"]) for idx, row in vl_df.iterrows()}
    buses_df = net.get_buses(attributes=["v_mag", "v_angle", "voltage_level_id"])
    bus_vm = {}
    for idx, row in buses_df.iterrows():
        vnom = vl_vnom.get(str(row["voltage_level_id"]), 1.0)
        bus_vm[str(idx)] = float(row["v_mag"]) / vnom if vnom > 0.0 else 0.0
    print(json.dumps({
        "converged": bool(lf_res[0].status == pp.loadflow.ComponentStatus.CONVERGED) if len(lf_res) > 0 else False,
        "n_buses": int(len(buses_df)),
        "bus_vm": bus_vm,
    }))
    """
)


def _compare_vm(left: Dict[str, float], right: Dict[str, float]) -> float:
    common = set(left.keys()) & set(right.keys())
    if len(common) == 0:
        return 0.0
    else:
        return max(abs(left[k] - right[k]) for k in common)


def _extract_vm(grid: vg.MultiCircuit, pf_res: vg.PowerFlowResults) -> Dict[str, float]:
    out: Dict[str, float] = dict()
    for i, b in enumerate(grid.buses):
        key: str = b.code if b.code != "" else b.name
        out[key] = float(abs(pf_res.voltage[i]))
    return out


def run_powsybl_builtin_roundtrips(powsybl_python: str) -> List[Dict[str, object]]:
    """
    Generate standard PowSyBl networks, run VeraGrid roundtrip, and test PowSyBl reload.

    :param powsybl_python: Path to Python executable with pypowsybl installed.
    :return: List of per-network roundtrip result dictionaries.
    """
    results: List[Dict[str, object]] = list()
    with tempfile.TemporaryDirectory() as tmp_dir:
        proc = subprocess.run(
            [powsybl_python, "-c", POWSYBL_GEN_SNIPPET, tmp_dir],
            capture_output=True,
            text=True,
            check=True,
        )
        manifest: Dict[str, str] = json.loads(proc.stdout.strip())

        for name, xiidm_path in manifest.items():
            pp_orig_proc = subprocess.run(
                [powsybl_python, "-c", POWSYBL_LOAD_AND_PF_SNIPPET, xiidm_path],
                capture_output=True,
                text=True,
                check=True,
            )
            pp_orig = json.loads(pp_orig_proc.stdout.strip())

            grid = vg.open_file(xiidm_path)
            pf_vg = vg.power_flow(grid)
            vm_vg = _extract_vm(grid, pf_vg)

            vg_export_path: str = str(Path(tmp_dir) / f"{name}_vg_export.xiidm")
            veragrid_to_iidm(grid=grid, file_path=vg_export_path)

            grid_rt = vg.open_file(vg_export_path)
            pf_rt = vg.power_flow(grid_rt)
            vm_rt = _extract_vm(grid_rt, pf_rt)

            # Test PowSyBl loading VeraGrid's exported XIIDM
            pp_reimport_ok: bool = False
            pp_reimport_conv: bool = False
            pp_reimport_err: str = ""
            pp_re_proc = subprocess.run(
                [powsybl_python, "-c", POWSYBL_LOAD_AND_PF_SNIPPET, vg_export_path],
                capture_output=True,
                text=True,
                check=False,
            )
            if pp_re_proc.returncode == 0:
                pp_re_data = json.loads(pp_re_proc.stdout.strip())
                pp_reimport_ok = True
                pp_reimport_conv = bool(pp_re_data["converged"])
            else:
                pp_reimport_err = pp_re_proc.stderr.strip().splitlines()[-1] if pp_re_proc.stderr.strip() else "error"

            dvm_pp_vg: float = _compare_vm(pp_orig["bus_vm"], vm_vg)
            dvm_vg_rt: float = _compare_vm(vm_vg, vm_rt)

            rec: Dict[str, object] = {
                "name": name,
                "vg_buses": len(grid.buses),
                "vg_branches": len(grid.get_branches()),
                "vg_converged": bool(pf_vg.converged),
                "rt_converged": bool(pf_rt.converged),
                "dvm_pp_vs_vg": dvm_pp_vg,
                "dvm_vg_vs_rt": dvm_vg_rt,
                "pp_reimport_ok": pp_reimport_ok,
                "pp_reimport_converged": pp_reimport_conv,
                "pp_reimport_err": pp_reimport_err,
            }
            results.append(rec)
            print(
                f"[builtin:{name}] buses={rec['vg_buses']} br={rec['vg_branches']} "
                f"vg_conv={rec['vg_converged']} rt_conv={rec['rt_converged']} "
                f"dVm(PP-VG)={dvm_pp_vg:.2e} dVm(VG-RT)={dvm_vg_rt:.2e} "
                f"pp_reimport={pp_reimport_ok}({pp_reimport_conv})"
            )
            if not pp_reimport_ok:
                print(f"   reimport_err: {pp_reimport_err}")
            else:
                pass

    return results


def run_powsybl_core_corpus_roundtrips() -> Dict[str, int]:
    """
    Parse and roundtrip all valid .xiidm fixtures found in powsybl-core.

    :return: Summary counts of passed and failed fixtures.
    """
    skip_tokens = (
        "NotFound",
        "Error",
        "inverted",
        "switchWithSame",
    )
    xiidm_files: List[Path] = sorted(POWSYBL_CORE_IIDM.rglob("*.xiidm"))
    passed: int = 0
    failed: int = 0
    with tempfile.TemporaryDirectory() as tmp_dir:
        for fpath in xiidm_files:
            if any(tok in fpath.name for tok in skip_tokens):
                continue
            try:
                grid = vg.open_file(str(fpath))
                rt_path: Path = Path(tmp_dir) / f"{fpath.stem}_rt.xiidm.bz2"
                veragrid_to_iidm(grid=grid, file_path=str(rt_path))
                grid_rt = vg.open_file(str(rt_path))
                assert len(grid_rt.buses) == len(grid.buses)
                passed += 1
            except Exception as exc:
                failed += 1
                print(f"[corpus:FAIL] {fpath}: {exc}")

    print(f"[powsybl-core corpus] passed={passed} failed={failed}")
    return {"passed": passed, "failed": failed}


def main() -> None:
    """
    Run comprehensive PowSyBl <-> VeraGrid roundtrip tests.
    """
    parser = argparse.ArgumentParser(description="Comprehensive PowSyBl <-> VeraGrid IIDM roundtrip suite")
    parser.add_argument(
        "--powsybl-python",
        type=str,
        default=str(DEFAULT_POWSYBL_PYTHON),
        help="Path to Python executable with pypowsybl installed",
    )
    args = parser.parse_args()

    builtin_results = run_powsybl_builtin_roundtrips(args.powsybl_python)
    corpus_summary = run_powsybl_core_corpus_roundtrips()

    out_path: Path = BENCH_ROOT / "comprehensive_roundtrip_results.json"
    out_path.write_text(
        json.dumps({"builtin": builtin_results, "corpus": corpus_summary}, indent=2),
        encoding="utf-8",
    )
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
