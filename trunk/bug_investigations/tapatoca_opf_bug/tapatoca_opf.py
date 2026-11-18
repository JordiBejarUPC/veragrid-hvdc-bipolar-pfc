"""Reproduce the Tapatoca time-series OPF loss and balance issue."""
import argparse
import time

import numpy as np
import VeraGridEngine.api as vg


def main() -> None:
    """Run both OPF variants and print timing and power balances.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument('--case', default='/home/santi/Escritorio/Base ScenarioTapatoca_3.veragrid')
    parser.add_argument('--steps', type=int, default=1)
    args: argparse.Namespace = parser.parse_args()
    grid: vg.MultiCircuit = vg.open_file(args.case)
    indices: np.ndarray = np.arange(min(args.steps, len(grid.time_profile)))
    print(f'buses={len(grid.buses)} steps={len(indices)}', flush=True)
    for enabled in (False, True):
        options: vg.OptimalPowerFlowOptions = vg.OptimalPowerFlowOptions(add_losses_approximation=enabled)
        driver: vg.OptimalPowerFlowTimeSeriesDriver = vg.OptimalPowerFlowTimeSeriesDriver(
            grid=grid, options=options, time_indices=indices, scn_idx=0)
        start: float = time.perf_counter()
        driver.run()
        results = driver.results
        print(f'losses_enabled={enabled} elapsed={time.perf_counter() - start:.3f}s '
              f'converged={results.converged[0]} generation={results.generator_power[0].sum():.6f} '
              f'load={results.load_power[0].sum():.6f} shedding={results.load_shedding[0].sum():.6f} '
              f'battery={results.battery_power[0].sum():.6f} losses={results.losses[0].sum():.6f}', flush=True)
        for index in np.argsort(results.losses[0])[:5]:
            print(f'  {results.branch_names[index]}: {results.losses[0, index]:.6f} MW', flush=True)
        print(driver.logger, flush=True)


if __name__ == '__main__':
    main()
