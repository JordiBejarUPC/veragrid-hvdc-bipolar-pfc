"""Map PLEXOS solution records to existing VeraGrid devices."""

import pandas as pd
import numpy as np
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.basic_structures import Logger
from plexos_reader_plugin.solution import PlexosSolution, SolutionPeriod


def generator_generation(solution: PlexosSolution, circuit: MultiCircuit,
                         logger: Logger) -> pd.DataFrame:
    """Return unambiguous ST Schedule generator generation matched to the grid.

    Only one-to-one interval results in MW are returned. This leaves input
    profiles and the existing simulation session unchanged.

    :param solution: Open PLEXOS solution metadata.
    :param circuit: Circuit whose generator names are matched.
    :param logger: Destination for unsupported and unmatched data notices.
    :return: Time-indexed MW values, one column per matched generator.
    """
    catalog: pd.DataFrame = solution.catalog()
    selected: pd.DataFrame = catalog.loc[(catalog['parent_class'] == 'System') &
                                         (catalog['object_class'] == 'Generator') &
                                         (catalog['property'] == 'Generation') &
                                         (catalog['period_type_id_index'] == '0') &
                                         (catalog['phase_id'] == '4') &
                                         (catalog['sample_id'] == '0') &
                                         (catalog['band_id'] == '1') &
                                         (catalog['timeslice_id'] == '0')].copy()
    properties: pd.DataFrame = solution.tables['t_property'].set_index('property_id')
    units: pd.DataFrame | None = solution.tables.get('t_unit', None)
    if units is None:
        logger.add_warning('Solution has no unit metadata; generator generation was not mapped')
        return pd.DataFrame()
    else:
        unit_names: pd.Series = units.set_index('unit_id')['value']
        selected['unit'] = selected['property_id'].map(properties['unit_id']).map(unit_names)
    unsupported_units: int = int((selected['unit'] != 'MW').sum())
    if unsupported_units:
        logger.add_warning('Generator generation records with unrecognized units were skipped', value=unsupported_units)
    else:
        pass
    selected = selected.loc[selected['unit'] == 'MW']
    names: pd.Series = pd.Series([generator.name for generator in circuit.generators], dtype=str)
    unique_names: pd.Series = names.loc[~names.duplicated(keep=False)]
    selected = selected.loc[selected['object'].isin(unique_names)]
    duplicates: pd.Series = selected['object'].duplicated(keep=False)
    if duplicates.any():
        logger.add_warning('Ambiguous generator generation records were skipped', value=int(duplicates.sum()))
    else:
        pass
    selected = selected.loc[~duplicates]
    unmatched: int = len(names) - len(selected)
    if unmatched:
        logger.add_warning('Grid generators without a unique matching generation result', value=unmatched)
    else:
        pass
    if selected.empty:
        return pd.DataFrame()
    else:
        pass
    # A single common index is required before values can share a results table.
    first_key: str = str(selected.iloc[0]['key_id'])
    mapping: pd.DataFrame = solution.interval_mapping(first_key)
    if (mapping['interval_count'] != 1).any():
        logger.add_warning('Aggregated generation periods cannot be mapped as interval results')
        return pd.DataFrame()
    else:
        pass
    first_row: pd.Series = selected.iloc[0]
    compatible: pd.Series = ((selected['length'] == first_row['length']) &
                             (selected['period_offset'] == first_row['period_offset']))
    if not compatible.all():
        logger.add_warning('Generation series with different time axes were skipped', value=int((~compatible).sum()))
    else:
        pass
    selected = selected.loc[compatible]
    arrays: dict[str, np.ndarray] = solution.read_series_batch(selected['key_id'].astype(str).tolist(), SolutionPeriod.INTERVAL)
    positions: np.ndarray = pd.to_numeric(mapping['period_id']).to_numpy(dtype=int) - int(first_row['period_offset']) - 1
    values: np.ndarray = np.empty((len(mapping), len(selected)), dtype=float)
    column_names: list[str] = list()
    for column, row in enumerate(selected.itertuples(index=False)):
        values[:, column] = arrays[str(row.key_id)][positions]
        column_names.append(str(row.object))
    result: pd.DataFrame = pd.DataFrame(values, index=pd.DatetimeIndex(mapping['datetime']), columns=column_names)
    logger.add_warning('Only mean, first-band ST Schedule generation is mapped; other solution results remain separate')
    return result
