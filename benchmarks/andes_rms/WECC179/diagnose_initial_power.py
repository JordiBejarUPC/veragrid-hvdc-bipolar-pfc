"""Compare initial generator active powers for the WECC179 benchmark."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Map generator order, locate the slack, and save the initial power differences.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    machines: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU').sort_values('gen')
    slack: pd.DataFrame = pd.read_excel(workbook, sheet_name='Slack')
    assert len(machines) == 29 and len(slack) == 1
    slack_generator: int = int(slack.iloc[0]['idx'])
    assert slack_generator == 17
    andes: pd.DataFrame = pd.read_csv(destination / 'ANDES/algebraic_trajectory.csv', nrows=1)
    grid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv', nrows=1)
    assert andes['time_s'].iloc[0] == 0 and grid['time_s'].iloc[0] == 0
    indices: np.ndarray = np.empty(len(machines), dtype=int)
    andes_power: np.ndarray = np.empty(len(machines))
    grid_power: np.ndarray = np.empty(len(machines))
    for position in range(len(machines)):
        generator: int = int(machines.iloc[position]['gen'])
        ordinal: int = int(str(machines.iloc[position]['idx']).rsplit('_', 1)[1])
        assert ordinal == generator
        indices[position] = generator
        andes_power[position] = float(andes[f'Pe GENROU {ordinal}'].iloc[0])
        grid_power[position] = float(grid[f'Pg{position + 1}'].iloc[0])
    difference: np.ndarray = grid_power - andes_power
    slack_index: int = int(np.flatnonzero(indices == slack_generator)[0])
    assert np.max(np.abs(np.delete(difference, slack_index))) < 1e-9
    assert np.isclose(difference[slack_index], -0.00035747025, atol=1e-9)
    pd.DataFrame(dict(generator=indices, andes_power_pu=andes_power,
                      veragrid_power_pu=grid_power, difference_pu=difference,
                      slack=indices == slack_generator)).to_csv(
        destination / 'initial_generator_power_comparison.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(10, 4.5))
    axes.bar(indices, difference)
    axes.set(xlabel='Generator number', ylabel='VeraGrid − ANDES initial active power (system pu)',
             title='WECC179 initial generator active-power difference')
    axes.grid(True, axis='y')
    figure.tight_layout()
    figure.savefig(destination / 'initial_generator_power_comparison.png', dpi=160)
    plt.close(figure)
    print('Slack generator:', slack_generator, 'initial power difference:', difference[slack_index])


if __name__ == '__main__':
    main()
else:
    pass
