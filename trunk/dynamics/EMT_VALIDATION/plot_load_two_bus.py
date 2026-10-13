"""Plot independent two-bus Explicit EMT load validation waveforms."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from load_two_bus_validation import run_case


CASES = ("zip", "zip_ml", "exponential", "resistor", "inductor",
         "capacitor", "combo_r", "combo_l", "combo_c")


def main(output: Path) -> None:
    traces = {}
    for case in CASES:
        trace = {}
        pf_s, _, emt_s = run_case(case, trace=trace)
        traces[case] = trace
        print(f"{case}: PF {pf_s:.4f} pu, EMT {emt_s:.4f} pu", flush=True)

    fig, axes = plt.subplots(3, 3, figsize=(13, 9), sharex=True, sharey=True)
    for ax, case in zip(axes.flat, CASES):
        trace = traces[case]
        t = trace["time"]
        expected = np.sqrt(2.0) * np.imag(
            -np.conj(trace["pf_power"] / trace["pf_voltage"])
            * np.exp(2j * np.pi * 50.0 * t)
        )
        ax.plot(1000 * t, trace["current_a"], label="EMT", linewidth=1.5)
        ax.plot(1000 * t, expected, "--", label="PF reference", linewidth=1)
        ax.set_title(case)
        ax.grid(alpha=0.25)
    axes[0, 0].legend(loc="upper right", fontsize=8)
    fig.supxlabel("Time (ms)")
    fig.supylabel("Phase A load current (pu; model sign)")
    fig.suptitle("Two-bus load initialization: Explicit EMT vs power-flow sinusoid")
    fig.tight_layout()
    output.mkdir(parents=True, exist_ok=True)
    path = output / "two_bus_load_currents.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    print(path)

    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    for ax, case in zip(axes, ("capacitor", "combo_c")):
        trace = traces[case]
        ax.plot(1000 * trace["time"], trace["voltage_a"], label="Phase A voltage")
        ax.plot(1000 * trace["time"], trace["current_a"], label="Phase A current")
        ax.set_ylabel("pu")
        ax.set_title(case)
        ax.grid(alpha=0.25)
        ax.legend(loc="upper right")
    fig.supxlabel("Time (ms)")
    fig.suptitle("Capacitor voltage and current at startup")
    fig.tight_layout()
    path = output / "two_bus_capacitor_startup.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    main(parser.parse_args().output)
