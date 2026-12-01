"""Read supported PLEXOS names-in-columns time series."""

import zipfile
from copy import copy
import numpy as np
import pandas as pd
from VeraGridEngine.Devices import Bus, Load
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ActionType
from plexos_reader_plugin.plx_parser import PlxModel, PlxNode, PlxRegion
from plexos_reader_plugin.conversion import static_node_demand
from plexos_reader_plugin.scenario_resolution import select_profile_path


def parse_named_period_profile(frame: pd.DataFrame, periods_per_day: int) -> pd.DataFrame:
    """Interpret explicit YEAR, MONTH, DAY and one-based PERIOD columns.

    PLEXOS defines period 1 at midnight for this format. The resolution must
    be supplied from the data-file or horizon settings rather than inferred
    from incomplete days.

    :param frame: CSV data with date columns and named object columns.
    :param periods_per_day: Number of equally spaced periods in a day.
    :return: Numeric object columns indexed by period start.
    """
    if periods_per_day <= 0 or 86400 % periods_per_day != 0:
        raise ValueError('Periods per day must divide 86400 seconds')
    else:
        pass
    lookup: dict[str, str] = {str(column).casefold(): column for column in frame.columns}
    required: tuple[str, ...] = ('year', 'month', 'day', 'period')
    if any(key not in lookup for key in required):
        raise ValueError('Expected YEAR, MONTH, DAY and PERIOD columns')
    else:
        pass
    dates: pd.DataFrame = frame[[lookup['year'], lookup['month'], lookup['day']]].copy()
    dates.columns = ['year', 'month', 'day']
    period: pd.Series = pd.to_numeric(frame[lookup['period']], errors='raise')
    if period.isna().any() or ((period % 1) != 0).any() or (period < 1).any() or (period > periods_per_day).any():
        raise ValueError('Invalid period numbers')
    else:
        pass
    times: pd.DatetimeIndex = pd.DatetimeIndex(pd.to_datetime(dates, errors='raise') +
                                               pd.to_timedelta((period - 1) * (86400 // periods_per_day), unit='s'))
    if times.has_duplicates or not times.is_monotonic_increasing:
        raise ValueError('Profile times must be unique and increasing')
    else:
        pass
    values: pd.DataFrame = frame.drop(columns=[lookup[key] for key in required]).copy()
    values = values.apply(pd.to_numeric, errors='raise')
    values.index = times
    return values


def get_periods_per_day(model: PlxModel, model_name: str | None, file_name: str) -> tuple[int | None, str]:
    """Find the data-file resolution, falling back to the model's horizon.

    :param model: Parsed PLEXOS XML or ZIP model.
    :param model_name: Selected PLEXOS Model name, or None for base data.
    :param file_name: Referenced Data File object name.
    :return: Periods per day or ``None`` and a diagnostic on ambiguity.
    """
    tables: dict[str, pd.DataFrame] = model.source_tables
    objects: pd.DataFrame = tables['t_object']
    classes: pd.Series = tables['t_class'].set_index('class_id')['name']
    attributes: pd.DataFrame = tables.get('t_attribute',
                                          pd.DataFrame(columns=['attribute_id', 'class_id', 'name', 'default_value']))
    values: pd.DataFrame = tables.get('t_attribute_data', pd.DataFrame(columns=['object_id', 'attribute_id', 'value']))
    memberships: pd.DataFrame = tables['t_membership']
    object_classes: pd.Series = objects['class_id'].map(classes)
    model_ids: pd.Series = objects.loc[(object_classes == 'Model') & (objects['name'] == model_name), 'object_id']
    file_ids: pd.Series = objects.loc[(object_classes == 'Data File') & (objects['name'] == file_name), 'object_id']
    if (model_name is not None and len(model_ids) != 1) or len(file_ids) != 1:
        return None, 'Model or data file is missing or ambiguous'
    else:
        pass
    # A nonzero Data File setting overrides the horizon resolution.
    for class_name in ('Data File', 'Horizon'):
        if class_name == 'Data File':
            object_id: str = file_ids.iloc[0]
        elif model_name is None:
            return None, 'Base data file does not specify Periods per Day'
        else:
            horizons: pd.Series = memberships.loc[(memberships['parent_object_id'] == model_ids.iloc[0]) &
                                                   (memberships['child_class_id'].map(classes) == 'Horizon'),
                                                   'child_object_id']
            if len(horizons) != 1:
                return None, 'Model horizon is missing or ambiguous'
            else:
                object_id = horizons.iloc[0]
        setting: pd.DataFrame = attributes.loc[(attributes['class_id'].map(classes) == class_name) &
                                                (attributes['name'] == 'Periods per Day')]
        if len(setting) != 1:
            return None, 'Periods per Day metadata is missing or ambiguous for ' + class_name
        else:
            pass
        attribute_id: str = setting.iloc[0]['attribute_id']
        supplied: pd.Series = values.loc[(values['object_id'] == object_id) &
                                         (values['attribute_id'] == attribute_id), 'value']
        if len(supplied) > 1:
            return None, 'Multiple Periods per Day values for ' + class_name
        else:
            raw: str = str(supplied.iloc[0]) if len(supplied) == 1 else str(setting.iloc[0]['default_value'])
        try:
            numeric: float = float(raw)
        except ValueError:
            return None, 'Invalid Periods per Day for ' + class_name
        if numeric < 0 or not numeric.is_integer():
            return None, 'Invalid Periods per Day for ' + class_name
        elif numeric > 0:
            return int(numeric), ''
        else:
            pass
    return None, 'No positive Periods per Day setting'


def import_raw_node_demand(model: PlxModel, model_name: str | None, circuit: MultiCircuit, logger: Logger,
                           scenario_name: str | None = None, scenario_periods: int | None = None) -> int:
    """Import unambiguous node demand inputs as unscaled VeraGrid load profiles.

    :param model: Parsed source, including base data-file references.
    :param model_name: Selected PLEXOS Model name, or None for scaled base data.
    :param circuit: Circuit to receive demand inputs.
    :param logger: Destination for limitations and skipped records.
    :param scenario_name: Optional PLEXOS Scenario whose file override is imported.
    :param scenario_periods: Unambiguous resolution for that scenario's file.
    :return: Number of node profiles imported.
    """
    if model_name is not None:
        logger.add_warning('Node demand profiles are raw inputs: region and participation scaling, fixed generation, '
                           'scenario-dependent node overrides, time shifts and missing-value methods are not applied')
    else:
        pass
    tables: dict[str, pd.DataFrame] = model.source_tables
    memberships: pd.DataFrame = tables['t_membership'].set_index('membership_id')
    properties: pd.DataFrame = tables['t_property'].set_index('property_id')
    objects: pd.DataFrame = tables['t_object'].set_index('object_id')
    classes: pd.Series = tables['t_class'].set_index('class_id')['name']
    data: pd.DataFrame = tables['t_data'].copy()
    data['property'] = data['property_id'].map(properties['name'])
    data['child_id'] = data['membership_id'].map(memberships['child_object_id'])
    data['class'] = data['child_id'].map(objects['class_id']).map(classes)
    unsafe_nodes: set[str] = set()
    if scenario_name is not None:
        tags: pd.DataFrame = tables.get('t_tag', pd.DataFrame(columns=['data_id', 'object_id']))
        scenario_ids: pd.Index = objects.index[(objects['name'] == scenario_name) &
                                               (objects['class_id'].map(classes) == 'Scenario')]
        scenario_data: pd.Series = tags.loc[tags['object_id'].isin(scenario_ids), 'data_id']
        overrides: pd.DataFrame = data.loc[data['data_id'].isin(scenario_data)]
        node_overrides: pd.DataFrame = overrides.loc[(overrides['class'] == 'Node') &
                                                      (overrides['property'].isin(('Load', 'Load Participation Factor')))]
        region_overrides: pd.DataFrame = overrides.loc[(overrides['class'] == 'Region') &
                                                        (overrides['property'].isin(('Load Scalar', 'Fixed Load',
                                                                                    'Fixed Generation')))]
        unsafe_nodes.update(node_overrides['child_id'].map(objects['name']).dropna())
        affected_regions: set[str] = set(region_overrides['child_id'].map(objects['name']).dropna())
        for node in model.nodes.values():
            if isinstance(node.region, PlxRegion) and node.region.name in affected_regions:
                unsafe_nodes.add(node.name)
            else:
                pass
    else:
        pass
    node_rows: pd.DataFrame = data.loc[(data['class'] == 'Node') & (data['property'] == 'Load')]
    counts: pd.Series = node_rows.groupby('child_id').size()
    node_names: pd.Series = objects['name']
    unique_names: set[str] = set(node_rows.loc[node_rows['child_id'].map(counts) == 1, 'child_id'].map(node_names))
    files: dict[str, list[str]] = dict()
    for name, node in model.nodes.items():
        if node.demand_prof is not None and name in unique_names and name not in unsafe_nodes:
            if node.demand_prof not in files:
                files[node.demand_prof] = list()
            else:
                pass
            files[node.demand_prof].append(name)
        elif node.demand_prof is not None:
            logger.add_warning('Multiple node load records; profile skipped', device=name)
        else:
            pass
    buses: dict[str, Bus] = {bus.name: bus for bus in circuit.buses}
    imported: int = 0
    region_counts: dict[str, int] = dict()
    for node in model.nodes.values():
        if isinstance(node.region, PlxRegion):
            region_counts[node.region.name] = region_counts.get(node.region.name, 0) + 1
        else:
            pass
    for file_name, node_list in files.items():
        if scenario_name is None:
            path, problem = select_profile_path(model, model_name, file_name)
            periods, period_problem = get_periods_per_day(model, model_name, file_name)
        else:
            options: pd.DataFrame = model.get_profile_options()
            options = options.loc[(options['file_name'] == file_name) & (options['scenario'] == scenario_name)]
            qualified: bool = False
            all_tags: pd.DataFrame = tables.get('t_tag', pd.DataFrame(columns=['data_id', 'object_id']))
            tag_counts: pd.Series = all_tags.groupby('data_id').size()
            if (options['data_id'].map(tag_counts).fillna(0) != 1).any():
                qualified = True
            else:
                pass
            for table_name in ('t_date_from', 't_date_to', 't_band', 't_pattern', 't_action_data'):
                qualifier: pd.DataFrame | None = tables.get(table_name, None)
                if qualifier is not None and 'data_id' in qualifier.columns:
                    qualified = qualified or options['data_id'].isin(qualifier['data_id']).any()
                else:
                    pass
            if len(options) == 1 and not qualified:
                path = str(options.iloc[0]['path'])
                problem = ''
            else:
                path = None
                problem = 'Scenario data-file path is missing or ambiguous'
            periods = scenario_periods
            period_problem = 'Scenario data-file resolution is ambiguous'
        # Time Shift changes timestamps; do not silently import a shifted series.
        file_ids: pd.Index = objects.index[(objects['name'] == file_name) &
                                           (objects['class_id'].map(classes) == 'Data File')]
        attributes: pd.DataFrame = tables.get('t_attribute',
                                              pd.DataFrame(columns=['attribute_id', 'class_id', 'name']))
        shift_ids: pd.Series = attributes.loc[(attributes['class_id'].map(classes) == 'Data File') &
                                              (attributes['name'] == 'Time Shift'), 'attribute_id']
        attribute_values: pd.DataFrame = tables.get('t_attribute_data',
                                                    pd.DataFrame(columns=['object_id', 'attribute_id', 'value']))
        shifts: pd.Series = attribute_values.loc[attribute_values['object_id'].isin(file_ids) &
                                                 attribute_values['attribute_id'].isin(shift_ids), 'value']
        shifted: bool = len(shifts) > 1 or (len(shifts) == 1 and str(shifts.iloc[0]) not in ('0', '0.0'))
        if path is None or periods is None:
            logger.add_warning(problem or period_problem, device=file_name)
        elif model_name is None and shifted:
            logger.add_warning('Time-shifted demand profile needs further resolution', device=file_name)
        else:
            try:
                if model.file_name.lower().endswith('.zip'):
                    with zipfile.ZipFile(model.file_name) as archive:
                        frame: pd.DataFrame | None = model.load_profile(path, archive)
                else:
                    frame = model.load_profile(path)
                if frame is None:
                    logger.add_warning('Profile file missing', device=file_name, value=path)
                else:
                    series: pd.DataFrame = parse_named_period_profile(frame, periods)
                    expected: pd.Timedelta = pd.Timedelta(seconds=86400 // periods)
                    if len(series) < 2 or not (series.index[1:] - series.index[:-1] == expected).all():
                        logger.add_warning('Demand profile has gaps or insufficient time points', device=file_name)
                    elif circuit.time_profile is not None and not circuit.time_profile.equals(series.index):
                        logger.add_warning('Demand profile time axis differs from circuit', device=file_name)
                    else:
                        columns: dict[str, str] = {str(column).casefold(): column for column in series.columns}
                        prepared: list[tuple[Bus, Load]] = list()
                        for name in node_list:
                            column: str | None = columns.get(name.casefold(), None)
                            bus: Bus | None = buses.get(name, None)
                            if column is None or bus is None:
                                logger.add_warning('Node demand column or bus missing', device=name)
                            elif not np.isfinite(series[column].to_numpy(dtype=float)).all():
                                logger.add_warning('Node demand contains missing or non-finite values', device=name)
                            elif model_name is None:
                                node: PlxNode = model.nodes[name]
                                sample: PlxNode = copy(node)
                                sample.demand = 1.0
                                sample.demand_prof = None
                                default_factor: float | None = None
                                if (isinstance(node.region, PlxRegion) and region_counts[node.region.name] == 1 and
                                        ('Node', name, 'Load Participation Factor') not in model.unresolved_properties):
                                    default_factor = 1.0
                                else:
                                    pass
                                factor: float | None = static_node_demand(sample, default_factor)
                                region_name: str = node.region.name if isinstance(node.region, PlxRegion) else ''
                                unresolved_scaling: bool = any(
                                    (('Node', name, 'Load Participation Factor') in model.unresolved_properties,
                                     ('Region', region_name, 'Load Scalar') in model.unresolved_properties,
                                     ('Region', region_name, 'Fixed Load') in model.unresolved_properties,
                                     ('Region', region_name, 'Fixed Generation') in model.unresolved_properties))
                                if factor is None or unresolved_scaling:
                                    logger.add_warning('Node demand profile needs scaling resolution', device=name)
                                else:
                                    values_array: np.ndarray = series[column].to_numpy(dtype=float) * factor
                                    load: Load = Load(name='Demand@' + name, P=float(values_array[0]))
                                    load.ensure_profiles_exist(series.index)
                                    load.P_prof.set(values_array)
                                    prepared.append((bus, load))
                            else:
                                values_array: np.ndarray = series[column].to_numpy(dtype=float)
                                load: Load = Load(name='Demand@' + name, P=float(values_array[0]))
                                load.ensure_profiles_exist(series.index)
                                load.P_prof.set(values_array)
                                prepared.append((bus, load))
                        if prepared and circuit.time_profile is None:
                            circuit.time_profile = series.index
                            circuit.ensure_profiles_exist()
                        else:
                            pass
                        for bus, load in prepared:
                            circuit.add_load(bus, load)
                            imported += 1
            except (OSError, ValueError, KeyError) as error:
                logger.add_warning('Could not read node demand profile', device=file_name, value=str(error))
    return imported


def import_scenario_node_demand(model: PlxModel, circuit: MultiCircuit, logger: Logger) -> list[MultiCircuit]:
    """Prepare individual tagged demand overrides as multiverse deltas.

    :param model: Parsed PLEXOS model.
    :param circuit: Base circuit to receive the shared time axis.
    :param logger: Destination for omissions and limitations.
    :return: Deltas named after PLEXOS Scenario tags.
    """
    files: set[str] = set(node.demand_prof for node in model.nodes.values() if node.demand_prof is not None)
    options: pd.DataFrame = model.get_profile_options()
    options = options.loc[options['file_name'].isin(files) & options['scenario'].notna()]
    files = set(options['file_name'])
    objects: pd.DataFrame = model.source_tables['t_object']
    classes: pd.Series = model.source_tables['t_class'].set_index('class_id')['name']
    models: pd.Series = objects.loc[objects['class_id'].map(classes) == 'Model', 'name']
    # A tag is not a complete simulation configuration; every referenced model
    # must agree on the source file's resolution before it can share an axis.
    file_periods: dict[str, int] = dict()
    for file_name in files:
        explicit, issue = get_periods_per_day(model, None, file_name)
        if explicit is not None:
            file_periods[file_name] = explicit
        else:
            resolutions: set[int] = set()
            complete: bool = len(models) > 0
            for model_name in models:
                periods, problem = get_periods_per_day(model, str(model_name), file_name)
                if periods is None:
                    complete = False
                else:
                    resolutions.add(periods)
            if complete and len(resolutions) == 1:
                file_periods[file_name] = resolutions.pop()
            else:
                logger.add_warning('Scenario demand profile resolution differs across configurations', device=file_name)
    deltas: list[MultiCircuit] = list()
    for scenario_name in options['scenario'].drop_duplicates():
        scenario_options: pd.DataFrame = options.loc[options['scenario'] == scenario_name]
        scenario_files: set[str] = set(scenario_options['file_name'])
        resolutions = set(file_periods[name] for name in scenario_files if name in file_periods)
        if len(resolutions) != 1 or any(name not in file_periods for name in scenario_files):
            logger.add_warning('Scenario demand profiles have incompatible resolutions', device=str(scenario_name))
        else:
            delta: MultiCircuit = MultiCircuit(name=str(scenario_name) + ' (demand only)')
            delta.buses = list(circuit.buses)
            delta.time_profile = circuit.time_profile
            count: int = import_raw_node_demand(model, None, delta, logger, str(scenario_name), resolutions.pop())
            existing: dict[tuple[str, str], list[Load]] = dict()
            for load in circuit.loads:
                if load.bus is not None:
                    key: tuple[str, str] = (load.name, load.bus.idtag)
                    if key not in existing:
                        existing[key] = list()
                    else:
                        pass
                    existing[key].append(load)
                else:
                    pass
            usable: list[Load] = list()
            for load in delta.loads:
                key = (load.name, load.bus.idtag)
                matches: list[Load] = existing.get(key, list())
                if len(matches) == 1:
                    # Preserve the base identity so checkout changes only P and its profile.
                    load.idtag = matches[0].idtag
                    load.action = ActionType.Modify
                    load.set_diff_change('P', True)
                    usable.append(load)
                elif len(matches) == 0:
                    load.action = ActionType.Add
                    usable.append(load)
                else:
                    logger.add_warning('Multiple base loads match scenario demand', device=load.name)
            delta.loads = usable
            count = len(usable)
            if count > 0:
                if circuit.time_profile is None:
                    circuit.time_profile = delta.time_profile
                    circuit.ensure_profiles_exist()
                else:
                    pass
                delta.buses = list()
                deltas.append(delta)
            else:
                pass
    if deltas:
        logger.add_warning('Scenario alternatives contain demand profiles only; other scenario overrides are not applied')
    else:
        pass
    return deltas
