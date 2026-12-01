"""Read indexed result series from PLEXOS XML/binary solution archives."""

from enum import Enum
from pathlib import Path
import zipfile
from xml.etree import ElementTree
import numpy as np
import pandas as pd


class SolutionPeriod(Enum):
    """PLEXOS result period types used in solution archives."""

    INTERVAL = 0
    DAY = 1
    WEEK = 2
    MONTH = 3
    YEAR = 4


class PlexosSolution:
    """An indexed PLEXOS solution archive, read without extracting its binaries."""

    __slots__ = ('path', 'tables', 'binary_names')

    def __init__(self, path: Path) -> None:
        """Read solution metadata without loading the potentially large result arrays.

        :param path: PLEXOS solution ZIP archive.
        :return: None.
        """
        self.path: Path = path
        self.tables: dict[str, pd.DataFrame] = dict()
        self.binary_names: dict[int, str] = dict()
        records: dict[str, list[dict[str, str | None]]] = dict()
        with zipfile.ZipFile(path) as archive:
            xml_names: list[str] = [name for name in archive.namelist() if name.lower().endswith('.xml')]
            if len(xml_names) != 1:
                raise ValueError(f'Expected one solution XML file; found {len(xml_names)}')
            else:
                pass
            for name in archive.namelist():
                filename: str = name.rsplit('/', 1)[-1].lower()
                if filename.startswith('t_data_') and filename.endswith('.bin'):
                    period_text: str = filename[len('t_data_'):-len('.bin')]
                    if period_text.isdecimal():
                        period_id: int = int(period_text)
                        if period_id in self.binary_names:
                            raise ValueError(f'Duplicate solution binary for period type {period_id}')
                        else:
                            self.binary_names[period_id] = name
                    else:
                        pass
                else:
                    pass
            with archive.open(xml_names[0]) as source:
                context = ElementTree.iterparse(source, events=('start', 'end'))
                event, root = next(context)
                if root.tag.rsplit('}', 1)[-1] != 'SolutionDataset':
                    raise ValueError('The archive does not contain a PLEXOS SolutionDataset')
                else:
                    pass
                for event, element in context:
                    if event == 'end' and element.tag.rsplit('}', 1)[-1].startswith('t_'):
                        table_name: str = element.tag.rsplit('}', 1)[-1]
                        if table_name not in records:
                            records[table_name] = list()
                        else:
                            pass
                        records[table_name].append({child.tag.rsplit('}', 1)[-1]: child.text for child in element})
                        element.clear()
                    else:
                        pass
        for table_name, rows in records.items():
            self.tables[table_name] = pd.DataFrame(rows)
        if 't_key' not in self.tables or 't_key_index' not in self.tables:
            raise ValueError('Solution is missing result key or index records')
        else:
            pass

    def catalog(self) -> pd.DataFrame:
        """List indexed series with the source object and property names.

        :return: One row per indexed result series.
        """
        keys: pd.DataFrame = self.tables['t_key']
        index: pd.DataFrame = self.tables['t_key_index'].rename(columns={'period_type_id': 'period_type_id_index'})
        memberships: pd.DataFrame = self.tables['t_membership'].set_index('membership_id')
        objects: pd.DataFrame = self.tables['t_object'].set_index('object_id')
        properties: pd.DataFrame = self.tables['t_property'].set_index('property_id')
        classes: pd.Series = self.tables['t_class'].set_index('class_id')['name']
        collections: pd.Series = self.tables['t_collection'].set_index('collection_id')['name']
        catalog: pd.DataFrame = index.merge(keys, on='key_id', how='left')
        catalog['parent'] = catalog['membership_id'].map(memberships['parent_object_id']).map(objects['name'])
        catalog['object'] = catalog['membership_id'].map(memberships['child_object_id']).map(objects['name'])
        catalog['property'] = catalog['property_id'].map(properties['name'])
        catalog['parent_class'] = catalog['membership_id'].map(memberships['parent_class_id']).map(classes)
        catalog['object_class'] = catalog['membership_id'].map(memberships['child_class_id']).map(classes)
        catalog['collection'] = catalog['membership_id'].map(memberships['collection_id']).map(collections)
        return catalog

    def read_series_batch(self, key_ids: list[str], period: SolutionPeriod) -> dict[str, np.ndarray]:
        """Read several arrays in binary order using one decompression pass.

        :param key_ids: Distinct PLEXOS result key identifiers.
        :param period: Result period type.
        :return: Arrays indexed by result key.
        """
        results: dict[str, np.ndarray] = dict()
        if not key_ids:
            return results
        else:
            pass
        if len(set(key_ids)) != len(key_ids):
            raise ValueError('Result keys must be distinct')
        else:
            pass
        indexes: pd.DataFrame = self.tables['t_key_index']
        selected: pd.DataFrame = indexes.loc[(indexes['key_id'].isin(key_ids)) &
                                              (indexes['period_type_id'] == str(period.value))].copy()
        if len(selected) != len(key_ids) or selected['key_id'].duplicated().any():
            raise ValueError('One or more result keys have missing or duplicate indexes')
        else:
            pass
        binary_name: str | None = self.binary_names.get(period.value, None)
        if binary_name is None:
            raise ValueError('Solution binary is missing for the requested period')
        else:
            pass
        selected['byte_position'] = pd.to_numeric(selected['position'], errors='raise')
        selected = selected.sort_values('byte_position')
        with zipfile.ZipFile(self.path) as archive:
            size: int = archive.getinfo(binary_name).file_size
            with archive.open(binary_name) as source:
                for row in selected.itertuples(index=False):
                    position: int = int(row.byte_position)
                    length: int = int(row.length)
                    if position < 0 or position % 8 != 0 or length < 0 or position + length * 8 > size:
                        raise ValueError('Invalid result index range')
                    else:
                        source.seek(position)
                        payload: bytes = source.read(length * 8)
                        if len(payload) != length * 8:
                            raise ValueError('Result binary ended before the indexed series')
                        else:
                            results[str(row.key_id)] = np.frombuffer(payload, dtype='<f8').copy()
        return results

    def read_series(self, key_id: str, period: SolutionPeriod) -> np.ndarray:
        """Read one indexed array as little-endian 64-bit floating-point values.

        :param key_id: PLEXOS result key identifier.
        :param period: Result period type.
        :return: One-dimensional result array in stored order.
        """
        index: pd.DataFrame = self.tables['t_key_index']
        rows: pd.DataFrame = index.loc[(index['key_id'] == key_id) &
                                       (index['period_type_id'] == str(period.value))]
        if len(rows) != 1:
            raise ValueError(f'Expected one result index for key {key_id}, found {len(rows)}')
        else:
            pass
        position: int = int(rows.iloc[0]['position'])
        length: int = int(rows.iloc[0]['length'])
        binary_name: str | None = self.binary_names.get(period.value, None)
        if binary_name is None or position < 0 or position % 8 != 0 or length < 0:
            raise ValueError('Invalid result binary or index range')
        else:
            pass
        with zipfile.ZipFile(self.path) as archive:
            if position + length * 8 > archive.getinfo(binary_name).file_size:
                raise ValueError('Result index extends beyond its binary file')
            else:
                with archive.open(binary_name) as source:
                    source.seek(position)
                    payload: bytes = source.read(length * 8)
        if len(payload) != length * 8:
            raise ValueError('Result binary ended before the indexed series')
        else:
            return np.frombuffer(payload, dtype='<f8').copy()

    def interval_series(self, key_id: str) -> pd.Series:
        """Read an interval series when phase and calendar mappings are unambiguous.

        :param key_id: PLEXOS result key identifier.
        :return: Values indexed by interval start time.
        """
        keys: pd.DataFrame = self.tables['t_key']
        key: pd.DataFrame = keys.loc[keys['key_id'] == key_id]
        indexes: pd.DataFrame = self.tables['t_key_index']
        index: pd.DataFrame = indexes.loc[(indexes['key_id'] == key_id) & (indexes['period_type_id'] == '0')]
        if len(key) != 1 or len(index) != 1:
            raise ValueError('Expected exactly one interval result key and index')
        else:
            pass
        phase_name: str = 't_phase_' + str(key.iloc[0]['phase_id'])
        phase: pd.DataFrame | None = self.tables.get(phase_name, None)
        intervals: pd.DataFrame | None = self.tables.get('t_period_0', None)
        days: pd.DataFrame | None = self.tables.get('t_period_1', None)
        if phase is None or intervals is None or days is None:
            raise ValueError('Solution is missing phase or calendar tables')
        else:
            pass
        count: int = int(index.iloc[0]['length'])
        offset: int = int(index.iloc[0]['period_offset'])
        period_ids: list[str] = [str(offset + i + 1) for i in range(count)]
        selected: pd.DataFrame = phase.loc[phase['period_id'].isin(period_ids)].copy()
        if len(selected) != count or selected['period_id'].duplicated().any():
            raise ValueError('Phase periods do not map one-to-one to intervals')
        else:
            pass
        interval_by_period: pd.Series = selected.set_index('period_id')['interval_id']
        interval_rows: pd.DataFrame = intervals.set_index('interval_id').reindex(interval_by_period.reindex(period_ids).values)
        day_dates: pd.Series = days.set_index('day_id')['date']
        calendar_dates: pd.Series = pd.to_datetime(interval_rows['day_id'].map(day_dates), errors='coerce')
        times: pd.Series = interval_rows['datetime'].str.extract(r'(\d{1,2}:\d{2}:\d{2})', expand=False)
        timestamps: pd.DatetimeIndex = pd.DatetimeIndex(calendar_dates + pd.to_timedelta(times, errors='coerce'))
        if timestamps.isna().any() or timestamps.has_duplicates or not timestamps.is_monotonic_increasing:
            raise ValueError('Solution interval timestamps are incomplete or ambiguous')
        else:
            return pd.Series(self.read_series(key_id, SolutionPeriod.INTERVAL), index=timestamps, name=key_id)

    def interval_mapping(self, key_id: str) -> pd.DataFrame:
        """Map stored solution periods to their source intervals without disaggregation.

        A period value can appear against several intervals. The ``interval_count``
        column identifies this case; the repeated values are references to one
        aggregate, not independent interval results.

        :param key_id: PLEXOS result key identifier.
        :return: Source interval IDs, period IDs, start times and stored values.
        """
        keys: pd.DataFrame = self.tables['t_key']
        key: pd.DataFrame = keys.loc[keys['key_id'] == key_id]
        indexes: pd.DataFrame = self.tables['t_key_index']
        index: pd.DataFrame = indexes.loc[(indexes['key_id'] == key_id) & (indexes['period_type_id'] == '0')]
        if len(key) != 1 or len(index) != 1:
            raise ValueError('Expected exactly one interval result key and index')
        else:
            pass
        phase: pd.DataFrame | None = self.tables.get('t_phase_' + str(key.iloc[0]['phase_id']), None)
        intervals: pd.DataFrame | None = self.tables.get('t_period_0', None)
        days: pd.DataFrame | None = self.tables.get('t_period_1', None)
        if phase is None or intervals is None or days is None:
            raise ValueError('Solution is missing phase or calendar tables')
        else:
            pass
        count: int = int(index.iloc[0]['length'])
        offset: int = int(index.iloc[0]['period_offset'])
        period_ids: list[str] = [str(offset + i + 1) for i in range(count)]
        selected: pd.DataFrame = phase.loc[phase['period_id'].isin(period_ids)].copy()
        if set(selected['period_id']) != set(period_ids) or selected['interval_id'].duplicated().any():
            raise ValueError('Phase interval mapping is incomplete or ambiguous')
        else:
            pass
        stored: pd.Series = pd.Series(self.read_series(key_id, SolutionPeriod.INTERVAL), index=period_ids)
        selected['value'] = selected['period_id'].map(stored)
        selected['interval_count'] = selected.groupby('period_id')['interval_id'].transform('size')
        selected['interval_number'] = pd.to_numeric(selected['interval_id'], errors='raise')
        selected = selected.sort_values('interval_number')
        calendar: pd.DataFrame = intervals.set_index('interval_id').reindex(selected['interval_id'])
        date_by_day: pd.Series = days.set_index('day_id')['date']
        dates: pd.Series = pd.to_datetime(calendar['day_id'].map(date_by_day), errors='coerce')
        times: pd.Series = calendar['datetime'].str.extract(r'(\d{1,2}:\d{2}:\d{2})', expand=False)
        timestamps: pd.DatetimeIndex = pd.DatetimeIndex(dates + pd.to_timedelta(times, errors='coerce'))
        if timestamps.isna().any() or timestamps.has_duplicates or not timestamps.is_monotonic_increasing:
            raise ValueError('Solution interval timestamps are incomplete or ambiguous')
        else:
            selected['datetime'] = timestamps
            return selected[['interval_id', 'period_id', 'datetime', 'value', 'interval_count']].reset_index(drop=True)
