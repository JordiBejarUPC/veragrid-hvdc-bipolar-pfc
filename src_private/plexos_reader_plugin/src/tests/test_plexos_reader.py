"""Checks for PLEXOS reader profile handling."""

import zipfile
import struct
from pathlib import Path
import pandas as pd
import pytest
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices import Bus, Generator
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.multiverse import MultiVerse
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSavingOptions, save_veragrid_multiverse
from plexos_reader_plugin.conversion import convert_model, static_node_demand
from plexos_reader_plugin.plx_parser import PlxModel, PlxNode, PlxRegion, PlxZone, PlexosBattery
from plexos_reader_plugin.scenario_resolution import resolve_static_values, select_profile_path
from plexos_reader_plugin.profiles import get_periods_per_day, import_raw_node_demand, import_scenario_node_demand, parse_named_period_profile
from plexos_reader_plugin.solution import PlexosSolution, SolutionPeriod
from plexos_reader_plugin.solution_mapping import generator_generation


def test_generator_profile_fields(tmp_path: Path) -> None:
    """Keep the three generator profile references separate.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.nodes = dict()
    model.generators = dict()
    model.batteries = dict()
    model.storages = dict()
    model.waterways = dict()
    model.lines = dict()
    model.transformers = dict()
    model.branches = dict()
    model.zones = dict()
    model.regions = dict()
    model.branches_by_type = dict()
    model.data_profiles = dict()
    model.parse_issues = list()
    model.unresolved_properties = set()
    model.source_tables = {
        't_config': pd.DataFrame([{'element': 'Hydro Model', 'value': 'Volume'},
                                  {'element': 'Units', 'value': 'Metric'}]),
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'System'}, {'class_id': '2', 'name': 'Battery'}]),
        't_collection': pd.DataFrame([{'collection_id': '1', 'parent_class_id': '1', 'child_class_id': '2'}]),
        't_property': pd.DataFrame([{'collection_id': '1', 'name': 'Charge Efficiency', 'default_value': '85'}]),
    }
    model.load_profiles = False
    model.text_func = None
    progress: list[float] = list()
    model.prog_func = progress.append
    objects: pd.DataFrame = pd.DataFrame([
        {'class': 'Generator', 'name': 'G', 'category': 'Default'},
        {'class': 'Battery', 'name': 'B', 'category': 'Default'},
        {'class': 'Battery', 'name': 'C', 'category': 'Default'},
        {'class': 'Storage', 'name': 'Reservoir', 'category': 'Default'},
        {'class': 'Storage', 'name': 'Tail', 'category': 'Default'},
        {'class': 'Waterway', 'name': 'Channel', 'category': 'Default'},
        {'class': 'Node', 'name': 'N', 'category': 'Default'},
        {'class': 'Region', 'name': 'R', 'category': 'Default'},
        {'class': 'Zone', 'name': 'Z', 'category': 'Default'},
    ])
    memberships: pd.DataFrame = pd.DataFrame([
        {'parent_class': 'Generator', 'parent_object': 'G', 'child_class': 'Node',
         'child_object': 'N', 'collection': 'Nodes'},
        {'parent_class': 'Battery', 'parent_object': 'B', 'child_class': 'Node',
         'child_object': 'N', 'collection': 'Nodes'},
        {'parent_class': 'Node', 'parent_object': 'N', 'child_class': 'Region',
         'child_object': 'R', 'collection': 'Region'},
        {'parent_class': 'Node', 'parent_object': 'N', 'child_class': 'Zone',
         'child_object': 'Z', 'collection': 'Zone'},
        {'parent_class': 'Waterway', 'parent_object': 'Channel', 'child_class': 'Storage',
         'child_object': 'Reservoir', 'collection': 'Storage From'},
        {'parent_class': 'Waterway', 'parent_object': 'Channel', 'child_class': 'Storage',
         'child_object': 'Tail', 'collection': 'Storage To'},
    ])
    properties: pd.DataFrame = pd.DataFrame([
        {'child_class': 'Generator', 'child_object': 'G', 'property': 'Rating Factor', 'filename': 'rating', 'path': ''},
        {'child_class': 'Generator', 'child_object': 'G', 'property': 'Aux Fixed', 'filename': 'aux', 'path': ''},
        {'child_class': 'Generator', 'child_object': 'G', 'property': 'Must-Run Units', 'filename': 'must', 'path': ''},
        {'child_class': 'Generator', 'child_object': 'G', 'property': 'Units', 'filename': None, 'path': '', 'value': '3'},
        {'child_class': 'Generator', 'child_object': 'G', 'property': 'Max Capacity', 'filename': None, 'path': '', 'value': '100'},
        {'child_class': 'Generator', 'child_object': 'G', 'property': 'Min Stable Level', 'filename': None, 'path': '', 'value': '20'},
        {'child_class': 'Node', 'child_object': 'N', 'property': 'Load', 'filename': 'demand', 'path': '', 'value': '40'},
        {'child_class': 'Node', 'child_object': 'N', 'property': 'Fixed Load', 'filename': None, 'path': '', 'value': '5'},
        {'child_class': 'Node', 'child_object': 'N', 'property': 'Units', 'filename': None, 'path': '', 'value': '0'},
        {'child_class': 'Node', 'child_object': 'N', 'property': 'Load Participation Factor', 'filename': None, 'path': '', 'value': '0.25'},
        {'child_class': 'Region', 'child_object': 'R', 'property': 'Load', 'filename': 'regional', 'path': '', 'value': '0'},
        {'child_class': 'Zone', 'child_object': 'Z', 'property': 'Load Participation Factor', 'filename': None, 'path': '', 'value': '0.5'},
        {'child_class': 'Battery', 'child_object': 'B', 'property': 'Units', 'filename': None, 'path': '', 'value': '2'},
        {'child_class': 'Battery', 'child_object': 'B', 'property': 'Capacity', 'filename': None, 'path': '', 'value': '50'},
        {'child_class': 'Battery', 'child_object': 'B', 'property': 'Max Power', 'filename': None, 'path': '', 'value': '20'},
        {'child_class': 'Battery', 'child_object': 'B', 'property': 'Initial SoC', 'filename': None, 'path': '', 'value': '60'},
        {'child_class': 'Battery', 'child_object': 'B', 'property': 'Charge Efficiency', 'filename': None, 'path': '', 'value': '90'},
        {'child_class': 'Storage', 'child_object': 'Reservoir', 'property': 'Max Volume', 'filename': None, 'path': '', 'value': '100'},
        {'child_class': 'Storage', 'child_object': 'Reservoir', 'property': 'Min Volume', 'filename': None, 'path': '', 'value': '10'},
        {'child_class': 'Storage', 'child_object': 'Reservoir', 'property': 'Initial Volume', 'filename': None, 'path': '', 'value': '50'},
        {'child_class': 'Storage', 'child_object': 'Reservoir', 'property': 'Natural Inflow', 'filename': None, 'path': '', 'value': '12'},
        {'child_class': 'Storage', 'child_object': 'Reservoir', 'property': 'Natural Inflow Scalar', 'filename': None, 'path': '', 'value': '0.5'},
        {'child_class': 'Storage', 'child_object': 'Tail', 'property': 'Max Volume', 'filename': None, 'path': '', 'value': '200'},
        {'child_class': 'Waterway', 'child_object': 'Channel', 'property': 'Max Flow', 'filename': None, 'path': '', 'value': '25'},
    ])
    model.parse_data(objects, memberships, properties)
    assert model.generators['G'].rating_factor_prof == 'rating'
    assert model.generators['G'].aux_fixed_prof == 'aux'
    assert model.generators['G'].must_run_units_prof == 'must'
    assert model.generators['G'].node is model.nodes['N']
    assert model.batteries['C'].charge_efficiency == 85.0
    assert model.storages['Reservoir'].max_volume == 100.0
    assert model.generators['G'].units == 3.0
    assert model.generators['G'].p_max == 100.0
    assert model.nodes['N'].demand == 40.0
    assert model.nodes['N'].demand_prof == 'demand'
    assert model.nodes['N'].load == 5.0
    assert model.nodes['N'].participation_factor == 0.25
    assert model.regions['R'].demand_prof == 'regional'
    assert model.zones['Z'].participation_factor == 0.5
    assert progress[-1] == 100.0
    logger: Logger = Logger()
    circuit = convert_model(model, logger)
    assert circuit.generators[0].Pmax == 300.0
    assert circuit.generators[0].Pmin == 0.0
    assert circuit.generators[0].bus is circuit.buses[0]
    assert not circuit.buses[0].active
    assert circuit.buses[0].area.name == 'R'
    assert circuit.buses[0].zone.name == 'Z'
    assert circuit.loads[0].P == 5.0
    assert circuit.batteries[0].Enom == 100.0
    assert circuit.batteries[0].Pmax == 40.0
    assert circuit.batteries[0].Pmin == -40.0
    assert circuit.batteries[0].charge_efficiency == 0.9
    assert circuit.batteries[0].soc_0 == 0.6
    assert len(circuit.fluid_nodes) == 2
    assert circuit.fluid_nodes[0].max_level == pytest.approx(8.64)
    assert circuit.fluid_nodes[0].min_level == pytest.approx(0.864)
    assert circuit.fluid_nodes[0].initial_level == pytest.approx(4.32)
    assert circuit.fluid_nodes[0].inflow == pytest.approx(6.0)
    assert len(circuit.fluid_paths) == 1
    assert circuit.fluid_paths[0].source is circuit.fluid_nodes[0]
    assert circuit.fluid_paths[0].target is circuit.fluid_nodes[1]
    assert circuit.fluid_paths[0].max_flow == 25.0
    model.waterways['Channel'].traversal_time = 1.0
    assert len(convert_model(model, Logger()).fluid_paths) == 0
    model.waterways['Channel'].traversal_time = 0.0
    model.unresolved_properties.add(('Waterway', 'Channel', 'Max Flow'))
    assert len(convert_model(model, Logger()).fluid_paths) == 0
    model.unresolved_properties.remove(('Waterway', 'Channel', 'Max Flow'))
    model.storages['Reservoir'].inflow_profile = 'inflow.csv'
    assert convert_model(model, Logger()).fluid_nodes[0].inflow == 0.0
    model.storages['Reservoir'].inflow_profile = None
    model.source_tables['t_config'].loc[0, 'value'] = 'Energy'
    assert len(convert_model(model, Logger()).fluid_nodes) == 0
    model.source_tables['t_config'].loc[0, 'value'] = 'Volume'
    assert PlexosBattery(name='Default').charge_efficiency == 70.0
    model.nodes['N'].participation_factor = None
    model.nodes['N'].demand_prof = None
    model.regions['R'].demand_prof = None
    default_circuit: MultiCircuit = convert_model(model, Logger())
    assert [load.P for load in default_circuit.loads] == [5.0, 40.0]
    model.unresolved_properties.add(('Node', 'N', 'Load Participation Factor'))
    unresolved_circuit: MultiCircuit = convert_model(model, Logger())
    assert [load.P for load in unresolved_circuit.loads] == [5.0]


def test_archive_profile_backslashes(tmp_path: Path) -> None:
    """Read Windows-style profile paths from ZIP archives.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    archive_path: Path = tmp_path / 'model.zip'
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('profiles/load.csv', 'value\n42\n')
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.archive_directory = ''
    with zipfile.ZipFile(archive_path) as archive:
        profile: pd.DataFrame = model.load_profile('profiles\\load.csv', archive)
    assert profile['value'].iloc[0] == 42


def test_static_regional_demand() -> None:
    """Allocate regional load only with known participation factors.

    :return: None.
    """
    node: PlxNode = PlxNode(name='N')
    region: PlxRegion = PlxRegion(name='R')
    zone: PlxZone = PlxZone(name='Z')
    node.region = region
    node.zone = zone
    node.participation_factor = 0.25
    region.demand = 100.0
    region.load_scalar = 1.2
    region.fixed_load = 10.0
    region.fixed_generation = 2.0
    assert static_node_demand(node) is None
    zone.participation_factor = 0.5
    assert static_node_demand(node) == 16.0
    region.demand_prof = 'time_series'
    assert static_node_demand(node) is None


def test_nested_and_ambiguous_archives(tmp_path: Path) -> None:
    """Resolve paths relative to the XML and reject ambiguous XML selection.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    archive_path: Path = tmp_path / 'case.zip'
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('folder/model.xml', '<root/>')
        archive.writestr('folder/profiles/load.csv', 'value\n9\n')
        archive.writestr('profiles/load.csv', 'value\n3\n')
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.archive_directory = 'folder'
    with zipfile.ZipFile(archive_path) as archive:
        profile: pd.DataFrame = model.load_profile('profiles/load.csv', archive)
    assert profile['value'].iloc[0] == 9
    with zipfile.ZipFile(archive_path, 'a') as archive:
        archive.writestr('other.xml', '<root/>')
    with pytest.raises(ValueError, match='Expected one XML model'):
        model.parse_zip(str(archive_path))


def test_solution_archive_reports_unsupported_format(tmp_path: Path) -> None:
    """Explain that a solution archive is not an input model.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    archive_path: Path = tmp_path / 'solution.zip'
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('solution.xml', '<SolutionDataset xmlns="http://tempuri.org/SolutionDataset.xsd"/>')
        archive.writestr('t_data_0.BIN', b'')
    with pytest.raises(ValueError, match='PLEXOS solution archive'):
        PlxModel(str(archive_path), load_profiles=False)


def test_solution_series_index(tmp_path: Path) -> None:
    """Read an indexed solution array and reject an out-of-range record.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    path: Path = tmp_path / 'solution.zip'
    xml: str = '''<SolutionDataset>
<t_object><object_id>1</object_id><name>System</name></t_object>
<t_object><object_id>2</object_id><name>Unit A</name></t_object>
<t_class><class_id>1</class_id><name>System</name></t_class>
<t_class><class_id>2</class_id><name>Generator</name></t_class>
<t_collection><collection_id>1</collection_id><name>Generators</name></t_collection>
<t_membership><membership_id>1</membership_id><parent_object_id>1</parent_object_id><child_object_id>2</child_object_id><parent_class_id>1</parent_class_id><child_class_id>2</child_class_id><collection_id>1</collection_id></t_membership>
<t_unit><unit_id>1</unit_id><value>MW</value></t_unit>
<t_property><property_id>1</property_id><name>Generation</name><unit_id>1</unit_id></t_property>
<t_key><key_id>1</key_id><membership_id>1</membership_id><property_id>1</property_id><phase_id>4</phase_id><sample_id>0</sample_id><band_id>1</band_id><timeslice_id>0</timeslice_id></t_key>
<t_key_index><key_id>1</key_id><period_type_id>0</period_type_id><position>8</position><length>2</length><period_offset>10</period_offset></t_key_index>
<t_phase_4><period_id>11</period_id><interval_id>21</interval_id></t_phase_4>
<t_phase_4><period_id>12</period_id><interval_id>22</interval_id></t_phase_4>
<t_period_0><interval_id>21</interval_id><day_id>1</day_id><datetime>01/04/2024 00:00:00</datetime></t_period_0>
<t_period_0><interval_id>22</interval_id><day_id>1</day_id><datetime>01/04/2024 01:00:00</datetime></t_period_0>
<t_period_1><day_id>1</day_id><date>2024-04-01T00:00:00</date></t_period_1>
</SolutionDataset>'''
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('solution.xml', xml)
        archive.writestr('t_data_0.BIN', struct.pack('<3d', 99.0, 1.5, 2.5))
    solution: PlexosSolution = PlexosSolution(path)
    assert solution.catalog().iloc[0]['object'] == 'Unit A'
    assert solution.catalog().iloc[0]['property'] == 'Generation'
    assert solution.catalog().iloc[0]['object_class'] == 'Generator'
    assert solution.read_series('1', SolutionPeriod.INTERVAL).tolist() == [1.5, 2.5]
    assert solution.read_series_batch(['1'], SolutionPeriod.INTERVAL)['1'].tolist() == [1.5, 2.5]
    series: pd.Series = solution.interval_series('1')
    assert series.index[0] == pd.Timestamp('2024-04-01 00:00')
    assert series.index[1] == pd.Timestamp('2024-04-01 01:00')
    assert series.tolist() == [1.5, 2.5]
    circuit: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name='Bus')
    circuit.add_bus(bus)
    circuit.add_generator(bus, Generator(name='Unit A'))
    mapped_generation: pd.DataFrame = generator_generation(solution, circuit, Logger())
    assert mapped_generation['Unit A'].tolist() == [1.5, 2.5]
    solution.tables['t_phase_4'] = pd.concat([solution.tables['t_phase_4'],
                                             pd.DataFrame([{'period_id': '12', 'interval_id': '23'}])], ignore_index=True)
    solution.tables['t_period_0'] = pd.concat([solution.tables['t_period_0'],
                                              pd.DataFrame([{'interval_id': '23', 'day_id': '1',
                                                             'datetime': '01/04/2024 02:00:00'}])], ignore_index=True)
    mapped: pd.DataFrame = solution.interval_mapping('1')
    assert mapped['value'].tolist() == [1.5, 2.5, 2.5]
    assert mapped['interval_count'].tolist() == [1, 2, 2]
    with pytest.raises(ValueError, match='one-to-one'):
        solution.interval_series('1')
    solution.tables['t_key_index'].loc[0, 'length'] = '3'
    with pytest.raises(ValueError, match='beyond'):
        solution.read_series('1', SolutionPeriod.INTERVAL)


def test_scenario_profile_options() -> None:
    """Keep scenario-specific filenames separate for a single data file.

    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Data File'},
                                 {'class_id': '2', 'name': 'Scenario'}]),
        't_object': pd.DataFrame([{'object_id': '10', 'class_id': '1', 'name': 'Demand'},
                                  {'object_id': '20', 'class_id': '2', 'name': 'Wet'},
                                  {'object_id': '21', 'class_id': '2', 'name': 'Dry'}]),
        't_membership': pd.DataFrame([{'membership_id': '3', 'child_object_id': '10'}]),
        't_data': pd.DataFrame([{'data_id': '4', 'membership_id': '3'},
                                {'data_id': '5', 'membership_id': '3'}]),
        't_text': pd.DataFrame([{'data_id': '4', 'value': 'wet.csv'},
                                {'data_id': '5', 'value': 'dry.csv'}]),
        't_tag': pd.DataFrame([{'data_id': '4', 'object_id': '20'},
                               {'data_id': '5', 'object_id': '21'}]),
    }
    options: pd.DataFrame = model.get_profile_options().set_index('scenario')
    assert options.loc['Wet', 'path'] == 'wet.csv'
    assert options.loc['Dry', 'path'] == 'dry.csv'


def test_model_scenario_memberships() -> None:
    """Retain combined scenarios as memberships of their source model.

    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Model'},
                                 {'class_id': '2', 'name': 'Scenario'}]),
        't_collection': pd.DataFrame([{'collection_id': '1', 'name': 'Scenarios'}]),
        't_object': pd.DataFrame([{'object_id': '1', 'name': 'Study'},
                                  {'object_id': '2', 'name': 'Climate'},
                                  {'object_id': '3', 'name': 'Policy'}]),
        't_membership': pd.DataFrame([
            {'parent_class_id': '1', 'child_class_id': '2', 'collection_id': '1',
             'parent_object_id': '1', 'child_object_id': '2'},
            {'parent_class_id': '1', 'child_class_id': '2', 'collection_id': '1',
             'parent_object_id': '1', 'child_object_id': '3'},
        ]),
    }
    memberships: pd.DataFrame = model.get_model_scenarios()
    assert memberships['model'].tolist() == ['Study', 'Study']
    assert memberships['scenario'].tolist() == ['Climate', 'Policy']


def test_scenario_read_order_sources() -> None:
    """Keep scenario order and model-specific overrides distinct.

    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Model'},
                                 {'class_id': '2', 'name': 'Scenario'}]),
        't_collection': pd.DataFrame([{'collection_id': '3', 'name': 'Scenarios',
                                       'parent_class_id': '1', 'child_class_id': '2'}]),
        't_object': pd.DataFrame([{'object_id': '4', 'name': 'Study'},
                                  {'object_id': '5', 'name': 'Climate'},
                                  {'object_id': '6', 'name': 'Policy'}]),
        't_membership': pd.DataFrame([
            {'membership_id': '7', 'parent_class_id': '1', 'child_class_id': '2',
             'collection_id': '3', 'parent_object_id': '4', 'child_object_id': '5'},
            {'membership_id': '8', 'parent_class_id': '1', 'child_class_id': '2',
             'collection_id': '3', 'parent_object_id': '4', 'child_object_id': '6'},
        ]),
        't_attribute': pd.DataFrame([{'attribute_id': '9', 'class_id': '2', 'name': 'Read Order'}]),
        't_attribute_data': pd.DataFrame([{'attribute_id': '9', 'object_id': '5', 'value': '2'}]),
        't_property': pd.DataFrame([{'property_id': '10', 'collection_id': '3', 'name': 'Read Order'}]),
        't_data': pd.DataFrame([{'membership_id': '7', 'property_id': '10', 'value': '4'},
                                {'membership_id': '8', 'property_id': '10', 'value': '5'},
                                {'membership_id': '8', 'property_id': '10', 'value': '6'}]),
    }
    orders: pd.DataFrame = model.get_scenario_read_orders().set_index('scenario')
    assert orders.loc['Climate', 'scenario_order'] == 2
    assert orders.loc['Climate', 'model_order'] == 4
    assert orders.loc['Policy', 'scenario_order'] == 0
    assert bool(orders.loc['Policy', 'model_order_ambiguous'])


def test_static_scenario_resolution() -> None:
    """Apply priority and refuse a dated override instead of using stale base data.

    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Model'},
                                 {'class_id': '2', 'name': 'Scenario'}]),
        't_collection': pd.DataFrame([{'collection_id': '3', 'name': 'Scenarios',
                                       'parent_class_id': '1', 'child_class_id': '2'}]),
        't_object': pd.DataFrame([{'object_id': '4', 'class_id': '1', 'name': 'Study'},
                                  {'object_id': '5', 'class_id': '2', 'name': 'Low'},
                                  {'object_id': '6', 'class_id': '2', 'name': 'High'}]),
        't_membership': pd.DataFrame([
            {'membership_id': '7', 'parent_class_id': '1', 'child_class_id': '2',
             'collection_id': '3', 'parent_object_id': '4', 'child_object_id': '5'},
            {'membership_id': '8', 'parent_class_id': '1', 'child_class_id': '2',
             'collection_id': '3', 'parent_object_id': '4', 'child_object_id': '6'},
        ]),
        't_attribute': pd.DataFrame([{'attribute_id': '9', 'class_id': '2', 'name': 'Read Order'}]),
        't_attribute_data': pd.DataFrame([{'attribute_id': '9', 'object_id': '5', 'value': '1'},
                                          {'attribute_id': '9', 'object_id': '6', 'value': '2'}]),
        't_property': pd.DataFrame([{'property_id': '10', 'collection_id': '3', 'name': 'Read Order'}]),
        't_data': pd.DataFrame([
            {'data_id': '1', 'membership_id': '20', 'property_id': '30', 'value': '10'},
            {'data_id': '2', 'membership_id': '20', 'property_id': '30', 'value': '20'},
            {'data_id': '3', 'membership_id': '20', 'property_id': '30', 'value': '30'},
            {'data_id': '4', 'membership_id': '20', 'property_id': '31', 'value': '40'},
            {'data_id': '5', 'membership_id': '20', 'property_id': '31', 'value': '50'},
        ]),
        't_tag': pd.DataFrame([{'data_id': '2', 'object_id': '5'}, {'data_id': '3', 'object_id': '6'},
                               {'data_id': '5', 'object_id': '6'}]),
        't_date_from': pd.DataFrame([{'data_id': '5', 'date': '2030-01-01'}]),
    }
    values, issues = resolve_static_values(model, 'Study')
    assert values['data_id'].tolist() == ['3']
    assert any('properties require' in issue for issue in issues)
    dated_values, dated_issues = resolve_static_values(model, 'Study', pd.Timestamp('2030-01-02'))
    assert set(dated_values['data_id']) == {'3', '5'}
    assert not dated_issues
    before_values, before_issues = resolve_static_values(model, 'Study', pd.Timestamp('2029-12-31'))
    assert set(before_values['data_id']) == {'3', '4'}
    assert not before_issues
    model.source_tables['t_date_to'] = pd.DataFrame([{'data_id': '5', 'date': '2030-01-03T12:00:00'}])
    during_values, _ = resolve_static_values(model, 'Study', pd.Timestamp('2030-01-03 11:00'))
    assert set(during_values['data_id']) == {'3', '5'}
    after_values, _ = resolve_static_values(model, 'Study', pd.Timestamp('2030-01-03 13:00'))
    assert set(after_values['data_id']) == {'3', '4'}
    boundary_values, boundary_issues = resolve_static_values(model, 'Study', pd.Timestamp('2030-01-03 12:00'))
    assert set(boundary_values['data_id']) == {'3'}
    assert boundary_issues


def test_scenario_profile_path() -> None:
    """Select the profile belonging to the active model's scenario.

    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Model'}, {'class_id': '2', 'name': 'Scenario'},
                                 {'class_id': '3', 'name': 'Data File'}]),
        't_collection': pd.DataFrame([{'collection_id': '4', 'name': 'Scenarios',
                                       'parent_class_id': '1', 'child_class_id': '2'}]),
        't_object': pd.DataFrame([{'object_id': '5', 'class_id': '1', 'name': 'Study'},
                                  {'object_id': '6', 'class_id': '2', 'name': 'Wet'},
                                  {'object_id': '7', 'class_id': '2', 'name': 'Dry'},
                                  {'object_id': '8', 'class_id': '3', 'name': 'Demand'}]),
        't_membership': pd.DataFrame([
            {'membership_id': '9', 'parent_class_id': '1', 'child_class_id': '2', 'collection_id': '4',
             'parent_object_id': '5', 'child_object_id': '6'},
            {'membership_id': '10', 'parent_class_id': '1', 'child_class_id': '3', 'collection_id': '0',
             'parent_object_id': '5', 'child_object_id': '8'},
        ]),
        't_data': pd.DataFrame([{'data_id': '11', 'membership_id': '10'},
                                {'data_id': '12', 'membership_id': '10'}]),
        't_text': pd.DataFrame([{'data_id': '11', 'value': 'wet.csv'}, {'data_id': '12', 'value': 'dry.csv'}]),
        't_tag': pd.DataFrame([{'data_id': '11', 'object_id': '6'}, {'data_id': '12', 'object_id': '7'}]),
    }
    path, issue = select_profile_path(model, 'Study', 'Demand')
    assert path == 'wet.csv'
    assert issue == ''


def test_names_in_columns_periods() -> None:
    """Use one-based periods starting at midnight and reject duplicate times.

    :return: None.
    """
    source: pd.DataFrame = pd.DataFrame({'YEAR': [2025, 2025], 'MONTH': [1, 1], 'DAY': [1, 1],
                                         'Period': [1, 2], 'Node': [10.0, 20.0]})
    values: pd.DataFrame = parse_named_period_profile(source, 24)
    assert values.index[0] == pd.Timestamp('2025-01-01 00:00')
    assert values.index[1] == pd.Timestamp('2025-01-01 01:00')
    assert values['Node'].tolist() == [10.0, 20.0]
    source.loc[1, 'Period'] = 1
    with pytest.raises(ValueError, match='unique'):
        parse_named_period_profile(source, 24)


def test_profile_period_resolution() -> None:
    """Use a data-file override and fall back to its model horizon.

    :return: None.
    """
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Model'}, {'class_id': '2', 'name': 'Data File'},
                                 {'class_id': '3', 'name': 'Horizon'}]),
        't_object': pd.DataFrame([{'object_id': '4', 'class_id': '1', 'name': 'Study'},
                                  {'object_id': '5', 'class_id': '2', 'name': 'Demand'},
                                  {'object_id': '6', 'class_id': '3', 'name': 'Horizon'}]),
        't_membership': pd.DataFrame([{'parent_object_id': '4', 'child_class_id': '3', 'child_object_id': '6'}]),
        't_attribute': pd.DataFrame([{'attribute_id': '7', 'class_id': '2', 'name': 'Periods per Day', 'default_value': '0'},
                                     {'attribute_id': '8', 'class_id': '3', 'name': 'Periods per Day', 'default_value': '24'}]),
        't_attribute_data': pd.DataFrame([{'object_id': '6', 'attribute_id': '8', 'value': '48'}]),
    }
    periods, issue = get_periods_per_day(model, 'Study', 'Demand')
    assert periods == 48 and issue == ''
    model.source_tables['t_attribute_data'] = pd.concat([model.source_tables['t_attribute_data'],
                                                        pd.DataFrame([{'object_id': '5', 'attribute_id': '7', 'value': '24'}])])
    periods, issue = get_periods_per_day(model, 'Study', 'Demand')
    assert periods == 24 and issue == ''


def test_import_node_demand_profiles(tmp_path: Path) -> None:
    """Import a selected profile and skip a node with missing values.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    archive_path: Path = tmp_path / 'case.zip'
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('demand.csv', 'YEAR,MONTH,DAY,Period,A,B\n2025,1,1,1,10,\n2025,1,1,2,20,5\n')
    model: PlxModel = PlxModel.__new__(PlxModel)
    model.file_name = str(archive_path)
    model.archive_directory = ''
    model.profile_issues = list()
    node_a: PlxNode = PlxNode(name='A')
    node_b: PlxNode = PlxNode(name='B')
    node_a.demand_prof = 'Demand'
    node_b.demand_prof = 'Demand'
    model.nodes = {'A': node_a, 'B': node_b}
    model.source_tables = {
        't_class': pd.DataFrame([{'class_id': '1', 'name': 'Model'}, {'class_id': '2', 'name': 'Scenario'},
                                 {'class_id': '3', 'name': 'Data File'}, {'class_id': '4', 'name': 'Node'},
                                 {'class_id': '5', 'name': 'Horizon'}]),
        't_collection': pd.DataFrame([{'collection_id': '1', 'name': 'Scenarios',
                                       'parent_class_id': '1', 'child_class_id': '2'}]),
        't_object': pd.DataFrame([{'object_id': '1', 'class_id': '1', 'name': 'Study'},
                                  {'object_id': '2', 'class_id': '2', 'name': 'Climate'},
                                  {'object_id': '3', 'class_id': '3', 'name': 'Demand'},
                                  {'object_id': '4', 'class_id': '4', 'name': 'A'},
                                  {'object_id': '5', 'class_id': '4', 'name': 'B'},
                                  {'object_id': '6', 'class_id': '5', 'name': 'Horizon'}]),
        't_membership': pd.DataFrame([
            {'membership_id': '1', 'parent_class_id': '1', 'child_class_id': '2', 'collection_id': '1',
             'parent_object_id': '1', 'child_object_id': '2'},
            {'membership_id': '2', 'parent_class_id': '1', 'child_class_id': '3', 'collection_id': '0',
             'parent_object_id': '1', 'child_object_id': '3'},
            {'membership_id': '3', 'parent_class_id': '1', 'child_class_id': '4', 'collection_id': '0',
             'parent_object_id': '1', 'child_object_id': '4'},
            {'membership_id': '4', 'parent_class_id': '1', 'child_class_id': '4', 'collection_id': '0',
             'parent_object_id': '1', 'child_object_id': '5'},
            {'membership_id': '5', 'parent_class_id': '1', 'child_class_id': '5', 'collection_id': '0',
             'parent_object_id': '1', 'child_object_id': '6'}]),
        't_attribute': pd.DataFrame([{'attribute_id': '1', 'class_id': '3', 'name': 'Periods per Day', 'default_value': '0'},
                                     {'attribute_id': '2', 'class_id': '5', 'name': 'Periods per Day', 'default_value': '24'}]),
        't_property': pd.DataFrame([{'property_id': '1', 'collection_id': '0', 'name': 'Load'},
                                    {'property_id': '2', 'collection_id': '0', 'name': 'Filename'}]),
        't_data': pd.DataFrame([{'data_id': '1', 'membership_id': '2', 'property_id': '2', 'value': '0'},
                                {'data_id': '2', 'membership_id': '3', 'property_id': '1', 'value': '0'},
                                {'data_id': '3', 'membership_id': '4', 'property_id': '1', 'value': '0'}]),
        't_text': pd.DataFrame([{'data_id': '1', 'value': 'demand.csv'}]),
        't_tag': pd.DataFrame([{'data_id': '1', 'object_id': '2'}]),
    }
    circuit: MultiCircuit = MultiCircuit()
    circuit.add_bus(Bus(name='A'))
    circuit.add_bus(Bus(name='B'))
    logger: Logger = Logger()
    imported: int = import_raw_node_demand(model, 'Study', circuit, logger)
    assert imported == 1
    assert len(circuit.loads) == 1
    assert circuit.loads[0].P_prof.toarray().tolist() == [10.0, 20.0]
    assert circuit.time_profile[0] == pd.Timestamp('2025-01-01')
    # The automatic base import uses only the untagged path and applies participation.
    model.source_tables['t_tag'] = pd.DataFrame(columns=['data_id', 'object_id'])
    model.source_tables['t_attribute_data'] = pd.DataFrame([
        {'object_id': '3', 'attribute_id': '1', 'value': '24'}])
    model.unresolved_properties = set()
    node_a.participation_factor = 0.5
    base_circuit: MultiCircuit = MultiCircuit()
    base_circuit.add_bus(Bus(name='A'))
    base_circuit.add_bus(Bus(name='B'))
    assert import_raw_node_demand(model, None, base_circuit, Logger()) == 1
    assert base_circuit.loads[0].P_prof.toarray().tolist() == [5.0, 10.0]
    model.source_tables['t_tag'] = pd.DataFrame([{'data_id': '1', 'object_id': '2'}])
    scenario_base: MultiCircuit = MultiCircuit()
    scenario_base.add_bus(Bus(name='A'))
    scenario_base.add_bus(Bus(name='B'))
    deltas: list[MultiCircuit] = import_scenario_node_demand(model, scenario_base, Logger())
    assert len(deltas) == 1
    assert len(scenario_base.loads) == 0
    universe: MultiVerse = MultiVerse(current_model=scenario_base)
    child = universe.create_node(data=deltas[0], parent_id=universe.current_node.node_id)
    restored: MultiCircuit = universe.checkout(child)
    assert restored.loads[0].P_prof.toarray().tolist() == [5.0, 10.0]
    assert restored.loads[0].bus.idtag == restored.buses[0].idtag
    output: Path = tmp_path / 'scenarios.veragrid'
    save_veragrid_multiverse(str(output), universe, FileSavingOptions(scn_idx=0))
    opener: FileOpen = FileOpen(str(output))
    opener.open()
    assert opener.multiverse is not None
    saved_child = opener.multiverse.get_node(child.node_id)
    saved_grid: MultiCircuit = opener.multiverse.checkout(saved_child)
    assert saved_grid.loads[0].P_prof.toarray().tolist() == [5.0, 10.0]
    assert saved_grid.loads[0].bus.idtag == saved_grid.buses[0].idtag
    # A scenario file overrides the existing load rather than adding a second one.
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('demand.csv', 'YEAR,MONTH,DAY,Period,A,B\n2025,1,1,1,20,\n2025,1,1,2,40,5\n')
    override_deltas: list[MultiCircuit] = import_scenario_node_demand(model, base_circuit, Logger())
    assert len(override_deltas) == 1
    override_universe: MultiVerse = MultiVerse(current_model=base_circuit)
    override_child = override_universe.create_node(data=override_deltas[0],
                                                   parent_id=override_universe.current_node.node_id)
    override_grid: MultiCircuit = override_universe.checkout(override_child)
    assert len(override_grid.loads) == 1
    assert base_circuit.loads[0].P_prof.toarray().tolist() == [5.0, 10.0]
    assert override_grid.loads[0].P_prof.toarray().tolist() == [10.0, 20.0]
    assert override_grid.loads[0].idtag == base_circuit.loads[0].idtag
    override_output: Path = tmp_path / 'override.veragrid'
    save_veragrid_multiverse(str(override_output), override_universe, FileSavingOptions(scn_idx=0))
    override_opener: FileOpen = FileOpen(str(override_output))
    override_opener.open()
    assert override_opener.multiverse is not None
    saved_override: MultiCircuit = override_opener.multiverse.checkout(
        override_opener.multiverse.get_node(override_child.node_id))
    assert len(saved_override.loads) == 1
    assert saved_override.loads[0].P_prof.toarray().tolist() == [10.0, 20.0]
    model.source_tables['t_tag'] = pd.DataFrame([{'data_id': '1', 'object_id': '2'},
                                                 {'data_id': '1', 'object_id': '3'}])
    ambiguous_base: MultiCircuit = MultiCircuit()
    ambiguous_base.add_bus(Bus(name='A'))
    ambiguous_base.add_bus(Bus(name='B'))
    assert import_scenario_node_demand(model, ambiguous_base, Logger()) == list()
    model.source_tables['t_tag'] = pd.DataFrame([{'data_id': '1', 'object_id': '2'}])
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.writestr('demand.csv', 'YEAR,MONTH,DAY,Period,A,B\n2025,1,1,1,,\n2025,1,1,2,,\n')
    empty_circuit: MultiCircuit = MultiCircuit()
    empty_circuit.add_bus(Bus(name='A'))
    empty_circuit.add_bus(Bus(name='B'))
    assert import_raw_node_demand(model, 'Study', empty_circuit, Logger()) == 0
    assert empty_circuit.time_profile is None
    assert len(empty_circuit.loads) == 0


def test_scenario_values_do_not_override_base(tmp_path: Path) -> None:
    """Preserve scenario records while reading the untagged base value.

    :param tmp_path: Temporary directory supplied by pytest.
    :return: None.
    """
    source: Path = tmp_path / 'case.xml'
    source.write_text('''<MasterDataSet>
<t_class><class_id>1</class_id><name>System</name></t_class>
<t_class><class_id>2</class_id><name>Node</name></t_class>
<t_class><class_id>3</class_id><name>Scenario</name></t_class>
<t_category><category_id>1</category_id><name>Default</name></t_category>
<t_collection><collection_id>1</collection_id><name>Nodes</name></t_collection>
<t_object><object_id>1</object_id><class_id>1</class_id><name>System</name><category_id>1</category_id></t_object>
<t_object><object_id>2</object_id><class_id>2</class_id><name>Bus</name><category_id>1</category_id></t_object>
<t_object><object_id>3</object_id><class_id>3</class_id><name>Alternate</name><category_id>1</category_id></t_object>
<t_membership><membership_id>1</membership_id><parent_class_id>1</parent_class_id><parent_object_id>1</parent_object_id><child_class_id>2</child_class_id><child_object_id>2</child_object_id><collection_id>1</collection_id></t_membership>
<t_property><property_id>1</property_id><name>Voltage</name></t_property>
<t_data><data_id>1</data_id><membership_id>1</membership_id><property_id>1</property_id><value>220</value></t_data>
<t_data><data_id>2</data_id><membership_id>1</membership_id><property_id>1</property_id><value>110</value></t_data>
<t_tag><data_id>2</data_id><object_id>3</object_id></t_tag>
</MasterDataSet>''', encoding='utf-8')
    model: PlxModel = PlxModel(str(source), load_profiles=False)
    assert model.nodes['Bus'].voltage == 220.0
    assert len(model.source_tables['t_data']) == 2
    assert model.source_tables['t_tag'].iloc[0]['object_id'] == '3'
    logger: Logger = Logger()
    circuit = convert_model(model, logger)
    assert len(circuit.buses) == 1
    assert circuit.buses[0].Vnom == 220.0
    assert logger.has_logs()

    # A dated base record must not silently overwrite an undated value.
    xml: str = source.read_text(encoding='utf-8')
    xml = xml.replace('</MasterDataSet>', '<t_data><data_id>4</data_id><membership_id>1</membership_id>'
                      '<property_id>1</property_id><value>400</value></t_data>'
                      '<t_date_from><data_id>4</data_id><date>2030-01-01</date></t_date_from>'
                      '</MasterDataSet>')
    source.write_text(xml, encoding='utf-8')
    dated: PlxModel = PlxModel(str(source), load_profiles=False)
    assert dated.nodes['Bus'].voltage != 400.0
    assert len(dated.source_tables['t_data']) == 3
    assert ('Node', 'Bus', 'Voltage') in dated.unresolved_properties
    assert any('Node Bus: Voltage' in issue for issue in dated.parse_issues)
