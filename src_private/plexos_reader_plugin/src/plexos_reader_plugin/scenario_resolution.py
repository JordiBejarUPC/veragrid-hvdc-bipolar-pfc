"""Resolve unqualified static PLEXOS values for a selected model."""

from copy import copy
import pandas as pd
from plexos_reader_plugin.plx_parser import PlxModel


def describe_unresolved(model: PlxModel, rows: pd.DataFrame, reason: str) -> list[str]:
    """Describe unresolved records for electrical objects supported by the adapter.

    :param model: Parsed PLEXOS source.
    :param rows: Rows containing membership and property IDs.
    :param reason: Description of the unresolved qualifier.
    :return: Up to 20 individual notices.
    """
    tables: dict[str, pd.DataFrame] = model.source_tables
    memberships: pd.DataFrame = tables['t_membership'].set_index('membership_id')
    objects: pd.DataFrame = tables['t_object'].set_index('object_id')
    classes: pd.Series = tables['t_class'].set_index('class_id')['name']
    properties: pd.Series = tables['t_property'].set_index('property_id')['name']
    groups: pd.DataFrame = rows[['membership_id', 'property_id']].drop_duplicates().copy()
    groups['object_id'] = groups['membership_id'].map(memberships['child_object_id'])
    groups['class'] = groups['object_id'].map(objects['class_id']).map(classes)
    groups['object'] = groups['object_id'].map(objects['name'])
    groups['property'] = groups['property_id'].map(properties)
    groups = groups.loc[groups['class'].isin(('Node', 'Generator', 'Battery', 'Line', 'Transformer'))]
    notices: list[str] = list()
    for row in groups.head(20).itertuples(index=False):
        notices.append(f'{reason}: {row[3]} {row[4]}, {row[5]}')
    if len(groups) > 20:
        notices.append(f'{len(groups) - 20} further electrical properties omitted for {reason}')
    else:
        pass
    return notices


def resolve_static_values(model: PlxModel, model_name: str,
                          as_of: pd.Timestamp | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Resolve unambiguous static records using selected scenario read orders.

    Properties with time, band, external-file or unsupported tag qualifiers are
    omitted entirely, including their base value, because they may be overridden.

    :param model: Parsed XML or ZIP model.
    :param model_name: Name of the PLEXOS Model object.
    :param as_of: Optional snapshot time for supported dated records.
    :return: Source data rows and descriptions of omitted property groups.
    """
    tables: dict[str, pd.DataFrame] = model.source_tables
    data: pd.DataFrame = tables['t_data'].copy()
    objects: pd.DataFrame = tables['t_object']
    classes: pd.DataFrame = tables['t_class']
    orders: pd.DataFrame = model.get_scenario_read_orders()
    orders = orders.loc[orders['model'] == model_name].copy()
    issues: list[str] = list()
    if orders.empty:
        issues.append('Selected model has no scenario memberships or does not exist: ' + model_name)
    else:
        pass
    selected_scenarios: pd.Series = orders['scenario']
    orders['effective_order'] = orders['model_order'].fillna(orders['scenario_order'])
    ambiguous_orders: pd.Series = orders['model_order_ambiguous'] | orders['effective_order'].isna()
    for name in orders.loc[ambiguous_orders, 'scenario']:
        issues.append('Ambiguous scenario read order: ' + str(name))
    orders = orders.loc[~ambiguous_orders]
    priorities: pd.Series = orders.drop_duplicates('scenario').set_index('scenario')['effective_order']
    object_names: pd.Series = objects.set_index('object_id')['name']
    object_classes: pd.Series = objects.set_index('object_id')['class_id'].map(classes.set_index('class_id')['name'])
    tags: pd.DataFrame = tables.get('t_tag', pd.DataFrame(columns=['data_id', 'object_id'])).copy()
    tags['class'] = tags['object_id'].map(object_classes)
    tags['name'] = tags['object_id'].map(object_names)
    scenario_tags: pd.DataFrame = tags.loc[tags['class'] == 'Scenario']
    scenario_counts: pd.Series = scenario_tags.groupby('data_id').size()
    scenario_names: pd.Series = scenario_tags.drop_duplicates('data_id').set_index('data_id')['name']
    data['scenario'] = data['data_id'].map(scenario_names)
    data['scenario_count'] = data['data_id'].map(scenario_counts).fillna(0)
    data['priority'] = data['scenario'].map(priorities)
    # Unselected scenario rows cannot change the chosen model.
    selected_ids: pd.Series = scenario_tags.loc[scenario_tags['name'].isin(selected_scenarios), 'data_id']
    data = data.loc[(data['scenario_count'] == 0) | data['data_id'].isin(selected_ids)].copy()
    data['unsupported'] = (data['scenario_count'] > 1) | ((data['scenario_count'] > 0) & data['priority'].isna())
    unsupported_tags: pd.Series = tags.loc[tags['class'] != 'Scenario', 'data_id']
    data.loc[data['data_id'].isin(unsupported_tags), 'unsupported'] = True
    date_from: pd.DataFrame | None = tables.get('t_date_from', None)
    data['effective_from'] = pd.NaT
    if as_of is not None and date_from is not None and 'data_id' in date_from.columns:
        date_counts: pd.Series = date_from.groupby('data_id').size()
        single_dates: pd.Series = date_from.loc[date_from['data_id'].map(date_counts) == 1].set_index('data_id')['date']
        raw_dates: pd.Series = data['data_id'].map(single_dates)
        data['effective_from'] = pd.to_datetime(raw_dates, errors='coerce')
        data.loc[(raw_dates.notna() & data['effective_from'].isna()) |
                 (data['data_id'].map(date_counts).fillna(0) > 1), 'unsupported'] = True
        data = data.loc[data['effective_from'].isna() | (data['effective_from'] <= as_of)].copy()
    elif date_from is not None and 'data_id' in date_from.columns:
        data.loc[data['data_id'].isin(date_from['data_id']), 'unsupported'] = True
    else:
        pass
    date_to: pd.DataFrame | None = tables.get('t_date_to', None)
    if as_of is not None and date_to is not None and 'data_id' in date_to.columns:
        end_counts: pd.Series = date_to.groupby('data_id').size()
        single_ends: pd.Series = date_to.loc[date_to['data_id'].map(end_counts) == 1].set_index('data_id')['date']
        raw_ends: pd.Series = data['data_id'].map(single_ends)
        end_times: pd.Series = pd.to_datetime(raw_ends, errors='coerce')
        midnight_ends: pd.Series = end_times.notna() & (end_times == end_times.dt.normalize())
        data.loc[(raw_ends.notna() & end_times.isna()) | midnight_ends |
                 (data['data_id'].map(end_counts).fillna(0) > 1) | (end_times == as_of), 'unsupported'] = True
        data = data.loc[end_times.isna() | midnight_ends | (end_times >= as_of)].copy()
    elif date_to is not None and 'data_id' in date_to.columns:
        data.loc[data['data_id'].isin(date_to['data_id']), 'unsupported'] = True
    else:
        pass
    for table_name in ('t_band', 't_pattern', 't_action_data'):
        qualifiers: pd.DataFrame | None = tables.get(table_name, None)
        if qualifiers is not None and 'data_id' in qualifiers.columns:
            data.loc[data['data_id'].isin(qualifiers['data_id']), 'unsupported'] = True
        else:
            pass
    # A qualified active row can change the property, so do not fall back to its base value.
    group_columns: list[str] = ['membership_id', 'property_id']
    blocked_rows: pd.DataFrame = data.loc[data['unsupported']].copy()
    blocked: pd.MultiIndex = pd.MultiIndex.from_frame(blocked_rows[group_columns])
    group_index: pd.MultiIndex = pd.MultiIndex.from_frame(data[group_columns])
    data = data.loc[~group_index.isin(blocked)].copy()
    if len(blocked) > 0:
        issues.append(f'{len(blocked.unique())} properties require time, band, profile or tag resolution')
        issues.extend(describe_unresolved(model, blocked_rows, 'Qualified property omitted'))
    else:
        pass
    # Scenario values override base values; equal-priority conflicts remain unresolved.
    data['priority'] = data['priority'].fillna(float('-inf'))
    data['max_priority'] = data.groupby(group_columns)['priority'].transform('max')
    winners: pd.DataFrame = data.loc[data['priority'] == data['max_priority']].copy()
    if as_of is not None:
        winners['effective_from'] = winners['effective_from'].fillna(pd.Timestamp.min)
        latest: pd.Series = winners.groupby(group_columns)['effective_from'].transform('max')
        winners = winners.loc[winners['effective_from'] == latest].copy()
    else:
        pass
    counts: pd.Series = winners.groupby(group_columns)['data_id'].transform('size')
    if (counts > 1).any():
        issues.append(f'{int((counts > 1).sum())} equally ranked records require tie resolution')
        issues.extend(describe_unresolved(model, winners.loc[counts > 1], 'Equal-priority property omitted'))
    else:
        pass
    winners = winners.loc[counts == 1, tables['t_data'].columns]
    return winners, issues


def build_model_variant(model: PlxModel, model_name: str,
                        as_of: pd.Timestamp | None = None) -> tuple[PlxModel, list[str]]:
    """Build independent convenience objects from a model's resolved static rows.

    :param model: Parsed PLEXOS source model.
    :param model_name: Name of the selected PLEXOS Model object.
    :param as_of: Optional snapshot time for supported dated records.
    :return: Model variant and unresolved-property notices.
    """
    tables: dict[str, pd.DataFrame] = model.source_tables
    objects: pd.DataFrame = tables['t_object']
    memberships: pd.DataFrame = tables['t_membership']
    classes: pd.Series = tables['t_class'].set_index('class_id')['name']
    names: pd.Series = objects.set_index('object_id')['name']
    categories: pd.Series = tables['t_category'].set_index('category_id')['name']
    collections: pd.Series = tables['t_collection'].set_index('collection_id')['name']
    properties: pd.Series = tables['t_property'].set_index('property_id')['name']
    selected, issues = resolve_static_values(model, model_name, as_of)

    # Rebuild the intermediate objects so variants never mutate one another.
    object_rows: pd.DataFrame = objects.copy()
    object_rows['class'] = object_rows['class_id'].map(classes)
    object_rows['category'] = object_rows['category_id'].map(categories)
    membership_rows: pd.DataFrame = memberships.copy()
    membership_rows['parent_class'] = membership_rows['parent_class_id'].map(classes)
    membership_rows['child_class'] = membership_rows['child_class_id'].map(classes)
    membership_rows['parent_object'] = membership_rows['parent_object_id'].map(names)
    membership_rows['child_object'] = membership_rows['child_object_id'].map(names)
    membership_rows['collection'] = membership_rows['collection_id'].map(collections)
    property_rows: pd.DataFrame = selected.merge(membership_rows, on='membership_id', how='left')
    property_rows['property'] = property_rows['property_id'].map(properties)
    property_rows['filename'] = None
    property_rows['path'] = None

    variant: PlxModel = copy(model)
    variant.name = model_name
    variant.nodes = dict()
    variant.generators = dict()
    variant.batteries = dict()
    variant.storages = dict()
    variant.waterways = dict()
    variant.lines = dict()
    variant.transformers = dict()
    variant.branches = dict()
    variant.zones = dict()
    variant.regions = dict()
    variant.branches_by_type = dict()
    variant.data_profiles = dict()
    variant.profile_issues = list()
    variant.parse_issues = list()
    variant.unresolved_properties = set()
    variant.load_profiles = False
    variant.text_func = None
    variant.prog_func = None
    variant.parse_data(object_rows, membership_rows, property_rows)
    return variant, issues


def select_profile_path(model: PlxModel, model_name: str | None, file_name: str) -> tuple[str | None, str]:
    """Select an unambiguous scenario-specific data-file path for a model.

    :param model: Parsed PLEXOS source model.
    :param model_name: Name of the selected PLEXOS Model object, or None for base data.
    :param file_name: Name of the referenced PLEXOS Data File object.
    :return: Selected path or ``None`` and a diagnostic if it cannot be selected.
    """
    options: pd.DataFrame = model.get_profile_options()
    options = options.loc[options['file_name'] == file_name].copy()
    if model_name is None:
        chosen: pd.DataFrame = options.loc[options['scenario'].isna()].copy()
        orders: pd.DataFrame = pd.DataFrame(columns=['scenario', 'model_order', 'scenario_order',
                                                     'model_order_ambiguous'])
    else:
        orders = model.get_scenario_read_orders()
        orders = orders.loc[orders['model'] == model_name].copy()
        chosen = options.loc[options['scenario'].isna() | options['scenario'].isin(orders['scenario'])].copy()
    if options.empty or (model_name is not None and orders.empty):
        return None, 'Data file or model scenarios not found: ' + file_name
    else:
        pass
    orders['effective_order'] = orders['model_order'].fillna(orders['scenario_order'])
    if chosen.empty:
        return None, 'No data-file path applies to the selected model: ' + file_name
    else:
        pass
    ambiguous: pd.Series = orders.loc[orders['model_order_ambiguous'] | orders['effective_order'].isna(), 'scenario']
    if chosen['scenario'].isin(ambiguous).any() or chosen['data_id'].duplicated(keep=False).any():
        return None, 'Ambiguous scenario tags or read orders for data file: ' + file_name
    else:
        pass
    for table_name in ('t_date_from', 't_date_to', 't_band', 't_pattern', 't_action_data'):
        qualifiers: pd.DataFrame | None = model.source_tables.get(table_name, None)
        if qualifiers is not None and 'data_id' in qualifiers.columns and chosen['data_id'].isin(qualifiers['data_id']).any():
            return None, 'Time or band qualified data-file paths require further resolution: ' + file_name
        else:
            pass
    priorities: pd.Series = orders.drop_duplicates('scenario').set_index('scenario')['effective_order']
    chosen['priority'] = chosen['scenario'].map(priorities).fillna(float('-inf'))
    highest: pd.DataFrame = chosen.loc[chosen['priority'] == chosen['priority'].max()]
    if len(highest) == 1:
        return str(highest.iloc[0]['path']), ''
    else:
        return None, 'Equal-priority data-file paths require tie resolution: ' + file_name
