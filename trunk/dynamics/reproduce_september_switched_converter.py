"""Reproduce the September 2026 switched VSC demo against a chosen checkout.

Example::

    /home/pablo/myenv/bin/python trunk/dynamics/reproduce_september_switched_converter.py \
        --repo-root /path/to/VeraGrid --output /tmp/september-vsc.png
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path("september_switched_converter.png"))
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    sys.path.insert(0, str(repo_root))
    sys.path.insert(0, str(repo_root / "trunk"))
    sys.path.insert(0, str(repo_root / "src"))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
    from VeraGridEngine.enumerations import (
        DynamicIntegrationMethod,
        EmtInitializationMethod,
        EmtSolverTypes,
    )
    from dynamics_emt.support.switched_converter_handover_case import (
        build_emt_options,
        simulate_switched_converter_handover,
    )

    options: EmtOptions = build_emt_options(
        solver_type=EmtSolverTypes.Symbolic,
        initialization_method=EmtInitializationMethod.Explicit,
        integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
        time_step=20e-6,
        simulation_time=25e-3,
        newton_max_iter=20,
    )
    trace = simulate_switched_converter_handover(
        emt_options=options,
        t_enable_s=5e-3,
        omega_sw_hz=1000.0,
        r_eq_pu=0.04,
        l_eq_pu=1.5,
    )

    pre = trace.t_arr < trace.t_enable_s - 1e-12
    print(f"checkout={repo_root}")
    print(f"initialized={trace.well_initialized} converged={trace.converged}")
    print(f"failed_substeps={trace.failed_substeps} first_failure_s={trace.first_failed_time_s}")
    print(f"vdc_initial={trace.v_dc_arr[0]:.9f} vdc_final={trace.v_dc_arr[-1]:.9f}")
    print(f"vdc_min={np.min(trace.v_dc_arr):.9f} vdc_max={np.max(trace.v_dc_arr):.9f}")
    print(f"pre_handover_vdc_range={np.ptp(trace.v_dc_arr[pre]):.9g}")
    print(f"pre_handover_id_range={np.ptp(trace.i_d_arr[pre]):.9g}")

    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(10, 8))
    time_ms = trace.t_arr * 1e3
    axes[0].plot(time_ms, trace.v_dc_arr, label="DC link voltage")
    axes[0].set_ylabel("Vdc [pu]")
    axes[1].plot(time_ms, trace.i_d_arr, label="d-axis current")
    axes[1].plot(time_ms, trace.i_d_ref_arr, label="d-axis reference", alpha=0.8)
    axes[1].set_ylabel("Id [pu]")
    axes[1].legend(loc="best")
    axes[2].plot(time_ms, trace.gate_a_arr, label="phase A gate", linewidth=0.8)
    axes[2].plot(time_ms, trace.switching_blend_arr, label="switching blend")
    axes[2].set_ylabel("Gate / blend")
    axes[2].set_xlabel("Time [ms]")
    axes[2].legend(loc="best")
    for axis in axes:
        axis.axvline(5.0, color="black", linestyle="--", linewidth=0.8)
        axis.grid(True, alpha=0.25)
    fig.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=150)
    print(f"plot={args.output.resolve()}")


if __name__ == "__main__":
    main()
