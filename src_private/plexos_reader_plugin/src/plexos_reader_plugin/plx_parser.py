# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.  
# SPDX-License-Identifier: MPL-2.0
import os
import posixpath
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from enum import Enum
import zipfile
from xml.etree import cElementTree as ElementTree
from VeraGridEngine.Devices import Bus, Generator, Load, Transformer2W, Line
from VeraGridEngine.Devices.multi_circuit import MultiCircuit


class XmlDictConfig(dict):
    """
    Note: need to add a root into if no exising
    Example usage:
    >>> tree = ElementTree.parse('your_file.xml')
    >>> root = tree.getroot()
    >>> xmldict = XmlDictConfig(root)
    Or, if you want to use an XML string:
    >>> root = ElementTree.XML(xml_string)
    >>> xmldict = XmlDictConfig(root)
    And then use xmldict for what it is... a dict.
    """

    __slots__ = ("text_to_remove",)

    def __init__(self, parent_element, text_to_remove=''):
        """

        :param parent_element:
        :param text_to_remove:
        """
        dict.__init__(self)
        self.text_to_remove = text_to_remove

        if parent_element.items():
            self.update_shim(dict(parent_element.items()))

        for element in parent_element:

            tag = element.tag.replace(self.text_to_remove, '')

            if len(element):

                a_dict = XmlDictConfig(element, self.text_to_remove)

                self.update_shim({tag: a_dict})

            elif element.items():  # items() is especialy for attributes

                element_attrib = element.items()

                if element.text:
                    element_attrib.append((tag, element.text))  # add tag:text if there exist

                self.update_shim({tag: dict(element_attrib)})
            else:
                self.update_shim({tag: element.text})

    def update_shim(self, a_dict):
        """

        :param a_dict:
        :return:
        """
        for og_key in a_dict.keys():  # keys() includes tag and attributes

            key = og_key.replace(self.text_to_remove, '')

            if key in self:
                value = self.pop(key)
                if type(value) is not list:
                    list_of_dicts = list()
                    list_of_dicts.append(value)
                    list_of_dicts.append(a_dict[key])
                    self.update({key: list_of_dicts})
                else:
                    value.append(a_dict[key])
                    self.update({key: value})
            else:
                self.update({key: a_dict[key]})  # it was self.update(aDict)


class PlxBusMode(Enum):
    PQ = 1
    PV = 2
    REF = 3
    NONE = 4
    STO_DISPATCH = 5  # Storage dispatch, in practice it is the same as REF


class PlxElement:
    __slots__ = ("name",)

    def __init__(self, name):
        """
        Generic element constructor
        :param name: Name of the element
        """
        self.name = name

    def __str__(self):
        return self.name


class PlxNode(PlxElement):
    __slots__ = (
        "zone",
        "region",
        "voltage",
        "units",
        "latitude",
        "longitude",
        "load",
        "load_prof",
        "demand",
        "demand_prof",
        "participation_factor",
        "participation_profile",
        "generators",
        "batteries",
        "key",
    )

    def __init__(self, name='', zone='', region='', voltage=0, latitude=0, longitude=0):

        PlxElement.__init__(self, name=name)

        self.zone = zone

        self.region = region

        self.voltage = voltage

        # PLEXOS Node Units defaults to one (in service).
        self.units = 1.0

        self.latitude = latitude

        self.longitude = longitude

        self.load = 0.0

        self.load_prof = None

        # Load and Fixed Load are separate PLEXOS properties.
        self.demand: float | None = None
        self.demand_prof = None
        self.participation_factor: float | None = None
        self.participation_profile: str | None = None

        self.generators = list()

        self.batteries = list()

        self.key = 0  # usually the PSS/e key...

        # get the PSS/e name if that'd be there (PSSNODE_NAME_KV)
        if '_' in self.name:
            self.key = self.name.split('_')[0]
            try:
                self.key = int(self.key)  # try to set it as an integer value
            except ValueError:
                pass


class PlxGenerator(PlxElement):
    __slots__ = (
        "category",
        "p_max",
        "p_min",
        "units",
        "node",
        "rating_factor_prof",
        "aux_fixed_prof",
        "must_run_units_prof",
        "head_storage",
        "tail_storage",
        "hydro_efficiency",
        "hydro_base",
        "hydro_ambiguous",
    )

    def __init__(self, name='', category='', p_max=0, p_min=0, node=None):
        PlxElement.__init__(self, name=name)

        self.category = category

        self.p_max = p_max

        self.p_min = p_min

        # PLEXOS stores maximum capacity per installed unit.
        self.units = 0.0

        self.node = None

        self.rating_factor_prof = None

        self.aux_fixed_prof = None

        self.must_run_units_prof = None
        self.head_storage: str | None = None
        self.tail_storage: str | None = None
        self.hydro_efficiency: float = 1.0
        self.hydro_base: float = 0.0
        self.hydro_ambiguous: bool = False


class PlexosBattery(PlxGenerator):
    __slots__ = ('capacity', 'max_load', 'initial_soc', 'min_soc', 'max_soc',
                 'charge_efficiency', 'discharge_efficiency')

    def __init__(self, name='', category=''):
        """

        :param name:
        :param category:
        """
        PlxGenerator.__init__(self, name=name, category=category)
        self.capacity: float = 0.0
        self.max_load: float | None = None
        self.initial_soc: float = 0.0
        self.min_soc: float = 0.0
        self.max_soc: float = 100.0
        # PLEXOS 9.1's property metadata specifies a 70% charging default.
        self.charge_efficiency: float = 70.0
        self.discharge_efficiency: float = 100.0


class PlxLine(PlxElement):
    __slots__ = (
        "units",
        "node_from",
        "node_to",
        "r",
        "x",
        "rate_max",
        "rate_min",
        "coordinates",
        "rate_max_prof",
        "rate_min_prof",
    )

    def __init__(self, name='', units=1, node_from=None, node_to=None, r=0.0, x=0.0, rate_max=0.0, rate_min=0.0):
        """

        :param name:
        :param units: number of active units (if 0, then the line is not active)
        :param node_from:
        :param node_to:
        :param r:
        :param x:
        :param rate_max:
        :param rate_min:
        """
        PlxElement.__init__(self, name=name)

        self.units = units

        self.node_from = node_from

        self.node_to = node_to

        self.r = r

        self.x = x

        self.rate_max = rate_max

        self.rate_min = rate_min

        self.coordinates = list()

        self.rate_max_prof = None

        self.rate_min_prof = None

    def get_key(self, sep='-'):
        """
        Split the name in the plexos way to get the new key
        """
        vals = self.name.split('_')
        return vals[0] + sep + vals[3] + sep + vals[6]

    def get_highest_voltage(self):
        """
        Return the highest voltage at which this line is connected
        :return:
        """
        return max(self.node_from.voltage, self.node_to.voltage)

    def delete_zero_coordinates(self):
        """

        :return:
        """
        # delete_with_dialogue coordinates with zeros
        for k in range(len(self.coordinates) - 1, -1, -1):
            a, b = self.coordinates[k]
            if a == 0.0 or b == 0.0:
                self.coordinates.pop(k)

    def get_coordinates(self):
        """
        Get polyline of coordinates
        :return:
        """
        if len(self.coordinates) >= 2:
            locations = self.coordinates
        else:
            locations = [[self.node_from.latitude, self.node_from.longitude],
                         [self.node_to.latitude, self.node_to.longitude]]

        # delete_with_dialogue coordinates with zeros
        for k in range(len(locations) - 1, -1, -1):
            a, b = locations[k]
            if (a + b) <= 0:
                locations.pop(k)

        return locations


class PlxTransformer(PlxLine):
    __slots__ = ()

    def __init__(self, name=''):
        PlxLine.__init__(self, name=name)


class PlxZone(PlxElement):
    __slots__ = ('demand', 'demand_prof', 'load_scalar', 'load_scalar_prof', 'participation_factor', 'participation_profile')

    def __init__(self, name=''):
        PlxElement.__init__(self, name=name)
        self.demand: float | None = None
        self.demand_prof: str | None = None
        self.load_scalar: float | None = None
        self.load_scalar_prof: str | None = None
        self.participation_factor: float | None = None
        self.participation_profile: str | None = None


class PlxRegion(PlxElement):
    __slots__ = ('demand', 'demand_prof', 'load_scalar', 'load_scalar_prof', 'fixed_load', 'fixed_load_prof',
                 'fixed_generation', 'fixed_generation_prof')

    def __init__(self, name=''):
        PlxElement.__init__(self, name=name)
        self.demand: float | None = None
        self.demand_prof: str | None = None
        self.load_scalar: float | None = None
        self.load_scalar_prof: str | None = None
        self.fixed_load: float | None = None
        self.fixed_load_prof: str | None = None
        self.fixed_generation: float | None = None
        self.fixed_generation_prof: str | None = None


class PlxStorage(PlxElement):
    """PLEXOS hydro storage values in their source units."""

    __slots__ = ('units', 'min_volume', 'max_volume', 'initial_volume', 'natural_inflow', 'inflow_scalar',
                 'inflow_increment', 'min_volume_profile', 'max_volume_profile', 'initial_volume_profile',
                 'inflow_profile', 'inflow_scalar_profile', 'inflow_increment_profile')

    def __init__(self, name: str = '') -> None:
        """Initialize a storage object without assuming its hydro unit system.

        :param name: PLEXOS storage name.
        :return: None.
        """
        PlxElement.__init__(self, name=name)
        self.units: float = 1.0
        self.min_volume: float | None = None
        self.max_volume: float | None = None
        self.initial_volume: float | None = None
        self.natural_inflow: float | None = None
        self.inflow_scalar: float = 1.0
        self.inflow_increment: float = 0.0
        self.min_volume_profile: str | None = None
        self.max_volume_profile: str | None = None
        self.initial_volume_profile: str | None = None
        self.inflow_profile: str | None = None
        self.inflow_scalar_profile: str | None = None
        self.inflow_increment_profile: str | None = None


class PlxWaterway(PlxElement):
    """PLEXOS waterway with its static flow limits and storage endpoints."""

    __slots__ = ('storage_from', 'storage_to', 'min_flow', 'max_flow', 'input_scalar', 'output_scalar',
                 'traversal_time', 'profiled')

    def __init__(self, name: str = '') -> None:
        """Initialize the waterway with PLEXOS defaults.

        :param name: PLEXOS waterway name.
        :return: None.
        """
        PlxElement.__init__(self, name=name)
        self.storage_from: str | None = None
        self.storage_to: str | None = None
        self.min_flow: float = 0.0
        self.max_flow: float = 1e30
        self.input_scalar: float = 1.0
        self.output_scalar: float = 1.0
        self.traversal_time: float = 0.0
        self.profiled: bool = False


class PlxModel:
    __slots__ = (
        "file_name",
        "load_profiles",
        "text_func",
        "prog_func",
        "directory",
        "archive_directory",
        "name",
        "nodes",
        "generators",
        "batteries",
        "storages",
        "waterways",
        "lines",
        "transformers",
        "branches",
        "zones",
        "regions",
        "branches_by_type",
        "data_profiles",
        "source_tables",
        "profile_issues",
        "parse_issues",
        "unresolved_properties",
    )

    def __init__(self, fname, load_profiles=True, text_func=None, prog_func=None):
        """
        Plexos model
        :param fname: plexos file name (either .zip or .xml)
        :param load_profiles: load profiles associated
        :param text_func: function pointer to print text
        :param prog_func: function pointer to show the progress
        """

        # name of the project file
        self.file_name = fname
        self.load_profiles = load_profiles
        self.text_func = text_func
        self.prog_func = prog_func

        # directory of this project
        self.directory = os.path.dirname(self.file_name)
        self.archive_directory: str = ''

        # name of this instance
        self.name = ''

        # dictionary of nodes
        self.nodes = dict()

        # dictionary of generators
        self.generators = dict()

        # dictionary of batteries
        self.batteries = dict()

        # Hydro storages are separate from electrical Battery objects.
        self.storages: dict[str, PlxStorage] = dict()
        self.waterways: dict[str, PlxWaterway] = dict()

        # dictionary of lines
        self.lines = dict()

        # dictionary of transformers
        self.transformers = dict()

        # dictionary of lines and transformers all together
        self.branches = dict()

        # dictionary of zones
        self.zones = dict()

        # dictionary of regions
        self.regions = dict()

        # dictionary of transformers od/or lines. dict['line']['line name']
        self.branches_by_type = dict()

        # dictionary of data profiles. The profiles are loaded on the fly
        self.data_profiles = dict()

        # Retain source records, including properties not understood by the adapter.
        self.source_tables: dict[str, pd.DataFrame] = dict()
        self.profile_issues: list[str] = list()
        self.parse_issues: list[str] = list()
        self.unresolved_properties: set[tuple[str, str, str]] = set()

        # load the project file
        self.load_project_file(fname=self.file_name)

    def load_project_file(self, fname):
        """
        Load a PLEXOS project file
        :param fname: name of the plexos project file (*.zip, *.xml)
        """
        # split the file name path into name and extension
        filename, file_extension = os.path.splitext(fname)
        file_extension = file_extension.lower()

        # parse the file information
        if file_extension == '.xml':
            objects2, memberships2, data = self.parse_xml(fname=self.file_name)
            zip_file_pointer = None

        elif file_extension == '.zip':
            objects2, memberships2, data, zip_file_pointer = self.parse_zip(fname=self.file_name)

        else:
            raise Exception('File type not supported: ' + fname)

        # convert the xml data into objects for this class
        try:
            self.parse_data(objects=objects2,
                            memberships=memberships2,
                            properties=data,
                            zip_file_pointer=zip_file_pointer)
        finally:
            if zip_file_pointer is not None:
                zip_file_pointer.close()

    def load_profile(self, path, zip_file_pointer=None):
        """
        Attempt loading the profile
        :param path: relative or absolute path
        :param zip_file_pointer: pointer to open zip file is the file ins inside a zip file
        :return: DataFrame
        """
        if zip_file_pointer is not None:
            # create a buffer to read the file
            path2 = path.replace('\\', '/')
            relative_path = posixpath.normpath(posixpath.join(self.archive_directory, path2))
            if relative_path in zip_file_pointer.namelist():
                path2 = relative_path
            else:
                pass
            try:
                with zip_file_pointer.open(path2) as final_path:
                    df = pd.read_csv(final_path)
                return df
            except KeyError:
                self.profile_issues.append('Profile file missing from archive: ' + path2)
                return None

        else:
            if ':' in path:
                final_path = path
            else:
                final_path = os.path.join(self.directory, path.replace('\\', os.sep))

            if os.path.exists(final_path):
                df = pd.read_csv(final_path)
                return df
            else:
                self.profile_issues.append('Profile file not found: ' + final_path)
                return None

    def load_profile_if_necessary(self, key, path, zip_file_pointer=None):
        """
        Load a profile is necessary
        :param key: object property type
        :param path: relative or absolute path where to find the file
        :param zip_file_pointer: pointer to open zip file is the file ins inside a zip file
        :return: Nothing
        """

        if key not in self.data_profiles.keys():

            df = self.load_profile(path=path, zip_file_pointer=zip_file_pointer)

            if df is not None:
                self.data_profiles[key] = df
                return df
            else:
                # the profile does not exist
                return False
        else:
            # the profile exists
            return self.data_profiles[key]

    def parse_zip(self, fname):
        """
        Parse zip file with the plexos xml and the profiles utilized
        :param fname: zip file name
        :return: Nothing
        """
        # open the zip file
        zip_file_pointer = zipfile.ZipFile(fname)

        # Refuse to choose arbitrarily when an archive contains multiple XML files.
        names = [name for name in zip_file_pointer.namelist() if name.lower().endswith('.xml')]
        if len(names) != 1:
            zip_file_pointer.close()
            raise ValueError(f'Expected one XML model in {fname}; found {len(names)}')
        else:
            try:
                self.archive_directory = posixpath.dirname(names[0])
                objects2, memberships2, data = self.parse_xml(names[0], zip_file_pointer=zip_file_pointer)
            except Exception:
                zip_file_pointer.close()
                raise

        return objects2, memberships2, data, zip_file_pointer

    @staticmethod
    def parse_excel(fname):
        """
        Parse excel export of the plexos file
        :param fname: complete path to the file
        """
        excel = pd.ExcelFile(fname)

        print('Reading objects...')
        objects = excel.parse(sheet_name='Objects')

        print('Reading Memberships...')
        memberships = excel.parse(sheet_name='Memberships')

        print('Reading Properties...')
        properties = excel.parse(sheet_name='Properties')
        properties.rename(columns={'filename': 'path'}, inplace=True)
        excel.close()

        # file_dict = {row['child_object']: row['filename'] for i, row in properties.iterrows()}

        return objects, memberships, properties

    def parse_xml(self, fname, zip_file_pointer=None):
        """
        Parse PLEXOS file
        :param fname: xml PLEXOS file name
        :param zip_file_pointer: pointer to a zip file, if not none, the file will be read from within a zip file
        """
        if self.text_func is None:
            print('Parsing plexos xml', fname, '...')
        else:
            self.text_func('Parsing plexos xml ' + fname)

        # read xml tree from file or from zip-file pointer
        if zip_file_pointer is not None:
            with zip_file_pointer.open(fname) as file_pointer:
                xtree = ElementTree.parse(file_pointer)
        else:
            xtree = ElementTree.parse(fname)

        # get xml root node
        root = xtree.getroot()

        # Solution archives have result indexes and binary data, not input-model tables.
        root_name = root.tag.rsplit('}', 1)[-1]
        if root_name == 'SolutionDataset':
            raise ValueError('This is a PLEXOS solution archive, not an input model. '
                             'It contains simulation results in t_data_*.BIN; '
                             'solution import is not supported yet. Select the input model XML or ZIP.')
        else:
            pass

        # text to delete: {http://tempuri.org/MasterDataSet.xsd}
        # this is a very annoying text that is present in all the xml nodes
        text_to_remove = root.tag[root.tag.find("{"):root.tag.find("}") + 1]

        # pass the XML file to a dictionary
        xmldict = XmlDictConfig(root, text_to_remove=text_to_remove)

        # Keep each original table before joins can multiply or discard rows.
        for table_name, table_rows in xmldict.items():
            if isinstance(table_rows, list):
                self.source_tables[table_name] = pd.DataFrame(table_rows)
            elif isinstance(table_rows, dict):
                self.source_tables[table_name] = pd.DataFrame([table_rows])
            else:
                pass

        # pass the dictionaries to Pandas DataFrames
        classes = self.source_tables['t_class']
        category = self.source_tables['t_category']
        collections = self.source_tables['t_collection']

        """
        objects 
        class	GUID	name	category
        """
        objects = self.source_tables['t_object']
        objects2 = objects.copy()
        objects2['class_id'] = objects2['class_id'].map(classes.set_index('class_id')['name'])
        objects2['category_id'] = objects2['category_id'].map(category.set_index('category_id')['name'])
        objects2.rename(columns={'class_id': 'class', 'category_id': 'category'}, inplace=True)

        """
        Membership
        parent_class	child_class	   collection	parent_object	child_object
        """
        memberships = self.source_tables['t_membership']

        memberships2 = memberships.copy()
        memberships2['parent_class_id'] = memberships2['parent_class_id'].map(classes.set_index('class_id')['name'])
        memberships2['child_class_id'] = memberships2['child_class_id'].map(classes.set_index('class_id')['name'])
        memberships2['parent_object_id'] = memberships2['parent_object_id'].map(objects.set_index('object_id')['name'])
        memberships2['child_object_id'] = memberships2['child_object_id'].map(objects.set_index('object_id')['name'])
        memberships2['collection_id'] = memberships2['collection_id'].map(
            collections.set_index('collection_id')['name'])
        memberships2.rename(columns={'parent_class_id': 'parent_class',
                                     'child_class_id': 'child_class',
                                     'parent_object_id': 'parent_object',
                                     'child_object_id': 'child_object',
                                     'collection_id': 'collection'}, inplace=True)

        """
        Properties
        parent_class	child_class	collection	parent_object	child_object	property	band_id	value	units	
        date_from	date_to	pattern	action	expression	filename	scenario	memo	period_type_id
        """
        data = self.source_tables['t_data']
        tag = self.source_tables.get('t_tag', pd.DataFrame(columns=['data_id', 'object_id']))
        text = self.source_tables.get('t_text', pd.DataFrame(columns=['data_id', 'value'])).copy()
        text.rename(columns={'value': 'path'}, inplace=True)

        properties = self.source_tables['t_property']

        # Scenario-tagged values need explicit scenario selection; do not use them as base values.
        tag_classes = tag['object_id'].map(objects.set_index('object_id')['class_id'])
        tag_classes = tag_classes.map(classes.set_index('class_id')['name'])
        scenario_ids = tag.loc[tag_classes == 'Scenario', 'data_id']
        data = data.loc[~data['data_id'].isin(scenario_ids)].copy()
        file_tags = tag.loc[tag_classes == 'Data File']

        # A dated or repeated base property cannot be reduced to the last XML row.
        group_columns: list[str] = ['membership_id', 'property_id']
        unresolved: pd.Series = data.duplicated(group_columns, keep=False)
        for table_name in ('t_date_from', 't_date_to', 't_band', 't_pattern', 't_action_data'):
            qualifier: pd.DataFrame | None = self.source_tables.get(table_name, None)
            if qualifier is not None and 'data_id' in qualifier.columns:
                unresolved = unresolved | data['data_id'].isin(qualifier['data_id'])
            else:
                pass
        unresolved_groups: pd.MultiIndex = pd.MultiIndex.from_frame(data.loc[unresolved, group_columns])
        if len(unresolved_groups) > 0:
            self.parse_issues.append(f'{len(unresolved_groups.unique())} base properties have multiple or qualified '
                                     'records and were not assigned a static value')
            unresolved_rows: pd.DataFrame = data.loc[unresolved, group_columns].drop_duplicates()
            unresolved_rows = unresolved_rows.merge(memberships2[['membership_id', 'child_class', 'child_object']],
                                                     on='membership_id', how='left')
            unresolved_rows['property'] = unresolved_rows['property_id'].map(properties.set_index('property_id')['name'])
            for record in unresolved_rows.itertuples(index=False):
                self.unresolved_properties.add((record.child_class, record.child_object, record.property))
            for record in unresolved_rows.head(20).itertuples(index=False):
                self.parse_issues.append(f'Unresolved {record.child_class} {record.child_object}: {record.property}')
            if len(unresolved_rows) > 20:
                self.parse_issues.append(f'{len(unresolved_rows) - 20} further unresolved properties')
            else:
                pass
            data = data.loc[~pd.MultiIndex.from_frame(data[group_columns]).isin(unresolved_groups)]
        else:
            pass

        data = pd.merge(data, memberships2, on='membership_id')
        data = pd.merge(data, text, on='data_id', how='left')
        data = pd.merge(data, file_tags, on='data_id', how='left')
        data['property_id'] = data['property_id'].map(properties.set_index('property_id')['name'])
        data['object_id'] = data['object_id'].map(objects.set_index('object_id')['name'])
        data.rename(columns={'property_id': 'property', 'object_id': 'filename'}, inplace=True)

        return objects2, memberships2, data

    def parse_data(self, objects, memberships, properties, zip_file_pointer=None):
        """
        Pass the loaded DataFrames to model objects
        :param objects: Objects DataFrame
        :param memberships: Memberships DataFrame
        :param properties: Properties DataFrame
        :param zip_file_pointer: zip file pointer. If not None the data will be read from a zip file
        :return: Nothing
        """
        # create the objects
        if self.text_func is None:
            print('Reading plexos xml file...', end='')
        else:
            self.text_func('Reading plexos xml file... ')

        # Battery defaults differ between PLEXOS versions; use this model's metadata.
        battery_defaults: dict[str, float] = dict()
        class_table: pd.DataFrame | None = self.source_tables.get('t_class', None)
        collection_table: pd.DataFrame | None = self.source_tables.get('t_collection', None)
        property_table: pd.DataFrame | None = self.source_tables.get('t_property', None)
        if (class_table is not None and collection_table is not None and property_table is not None and
                'parent_class_id' in collection_table.columns and 'child_class_id' in collection_table.columns and
                'collection_id' in property_table.columns):
            class_names: pd.Series = class_table.set_index('class_id')['name']
            battery_collections: pd.Series = collection_table.loc[
                (collection_table['parent_class_id'].map(class_names) == 'System') &
                (collection_table['child_class_id'].map(class_names) == 'Battery'), 'collection_id']
            if 'default_value' in property_table.columns:
                default_rows: pd.DataFrame = property_table.loc[property_table['collection_id'].isin(battery_collections)]
                for _, default_row in default_rows.iterrows():
                    try:
                        battery_defaults[str(default_row['name'])] = float(default_row['default_value'])
                    except (ValueError, TypeError):
                        pass
            else:
                pass
        else:
            pass

        for i, row in objects.iterrows():

            if row['class'] == 'Generator':
                elm = PlxGenerator(name=row['name'], category=row['category'])
                self.generators[elm.name] = elm

            elif row['class'] == 'Battery':
                elm = PlexosBattery(name=row['name'], category=row['category'])
                elm.initial_soc = battery_defaults.get('Initial SoC', elm.initial_soc)
                elm.min_soc = battery_defaults.get('Min SoC', elm.min_soc)
                elm.max_soc = battery_defaults.get('Max SoC', elm.max_soc)
                elm.charge_efficiency = battery_defaults.get('Charge Efficiency', elm.charge_efficiency)
                elm.discharge_efficiency = battery_defaults.get('Discharge Efficiency', elm.discharge_efficiency)
                self.batteries[elm.name] = elm

            elif row['class'] == 'Storage':
                storage: PlxStorage = PlxStorage(name=row['name'])
                self.storages[storage.name] = storage

            elif row['class'] == 'Waterway':
                waterway: PlxWaterway = PlxWaterway(name=row['name'])
                self.waterways[waterway.name] = waterway

            elif row['class'] == 'Node':
                elm = PlxNode(name=row['name'], zone=row['category'])
                self.nodes[elm.name] = elm

            elif row['class'] == 'Line':
                elm = PlxLine(name=row['name'])
                self.lines[elm.name] = elm
                self.branches[elm.name] = elm

            elif row['class'] == 'Transformer':
                elm = PlxTransformer(name=row['name'])
                self.transformers[elm.name] = elm
                self.branches[elm.name] = elm

            elif row['class'] == 'Zone':
                elm = PlxZone(name=row['name'])
                self.zones[elm.name] = elm

            elif row['class'] == 'Region':
                elm = PlxRegion(name=row['name'])
                self.regions[elm.name] = elm

        # store the Branches by type
        self.branches_by_type['Line'] = self.lines
        self.branches_by_type['Transformer'] = self.transformers

        # parse the memberships (node of the elements, region of the nodes, etc...)
        for i, row in memberships.iterrows():
            cls = row['parent_class']
            name = row['parent_object']
            member = row['child_object']

            if cls in ['Line', 'Transformer']:
                if row['collection'] == 'Node From':
                    self.branches_by_type[cls][name].node_from = self.nodes[member]
                elif row['collection'] == 'Node To':
                    self.branches_by_type[cls][name].node_to = self.nodes[member]

            elif cls == 'Node':
                if row['collection'] == 'Region':
                    self.nodes[name].region = self.regions[member]
                elif row['collection'] == 'Zone':
                    self.nodes[name].zone = self.zones[member]

            elif cls == 'Generator':
                if row['collection'] in ('Schema', 'Nodes') and row['child_class'] == 'Node':
                    self.generators[name].node = self.nodes[member]
                    self.nodes[member].generators.append(self.generators[name])
                elif row['collection'] == 'Head Storage' and row['child_class'] == 'Storage':
                    self.generators[name].hydro_ambiguous = (self.generators[name].hydro_ambiguous or
                                                               self.generators[name].head_storage is not None)
                    self.generators[name].head_storage = member
                elif row['collection'] == 'Tail Storage' and row['child_class'] == 'Storage':
                    self.generators[name].hydro_ambiguous = (self.generators[name].hydro_ambiguous or
                                                               self.generators[name].tail_storage is not None)
                    self.generators[name].tail_storage = member
                else:
                    pass

            elif cls == 'Battery':
                if row['collection'] == 'Nodes' and row['child_class'] == 'Node':
                    self.batteries[name].node = self.nodes[member]
                    self.nodes[member].batteries.append(self.batteries[name])

            elif cls == 'Waterway' and row['child_class'] == 'Storage':
                if row['collection'] == 'Storage From':
                    self.waterways[name].profiled = self.waterways[name].profiled or self.waterways[name].storage_from is not None
                    self.waterways[name].storage_from = member
                elif row['collection'] == 'Storage To':
                    self.waterways[name].profiled = self.waterways[name].profiled or self.waterways[name].storage_to is not None
                    self.waterways[name].storage_to = member
                else:
                    pass

        # make dictionary of file objects -> file paths
        files_info = properties[properties['child_class'] == 'Data File']
        file_dict: dict[str, str] = dict()
        for file_name, rows in files_info.groupby('child_object'):
            paths = rows['path'].dropna().unique()
            if len(paths) == 1:
                file_dict[file_name] = paths[0]
            else:
                pass

        # parse the properties of the objects

        if self.text_func is not None:  # show progress
            self.text_func('Parsing properties')

        used_profiles = set()
        for i, row in properties.iterrows():
            cls = row['child_class']
            name = row['child_object']
            prop = row['property']
            file_obj = row['filename']

            if isinstance(file_obj, float):
                if np.isnan(file_obj):
                    file_obj = None

            if cls == 'Node':

                if prop == 'Units':
                    self.nodes[name].units = float(row['value'])

                elif prop == 'Voltage':
                    self.nodes[name].voltage = float(row['value'])

                elif prop == 'Load Participation Factor':
                    self.nodes[name].participation_factor = float(row['value'])
                    self.nodes[name].participation_profile = file_obj

                elif prop == 'Fixed Load':
                    self.nodes[name].load = float(row['value'])

                    if file_obj is not None:
                        self.nodes[name].load_prof = file_obj
                        used_profiles.add(file_obj)

                elif prop == 'Load':
                    self.nodes[name].demand = float(row['value'])

                    if file_obj is not None:
                        self.nodes[name].demand_prof = file_obj
                        used_profiles.add(file_obj)

            elif cls in ['Line', 'Transformer']:

                if prop == 'Units':
                    self.branches_by_type[cls][name].units = float(row['value'])

                elif prop == 'Resistance':
                    self.branches_by_type[cls][name].r = float(row['value'])

                elif prop == 'Reactance':
                    self.branches_by_type[cls][name].x = float(row['value'])

                elif prop == 'Max Flow':
                    self.branches_by_type[cls][name].rate_max = float(row['value'])

                    if file_obj is not None:
                        self.branches_by_type[cls][name].rate_max_prof = file_obj
                        used_profiles.add(file_obj)

                elif prop == 'Min Flow':
                    self.branches_by_type[cls][name].rate_min = float(row['value'])

                    if file_obj is not None:
                        self.branches_by_type[cls][name].rate_min_prof = file_obj
                        used_profiles.add(file_obj)

            elif cls in ('Region', 'Zone'):
                if cls == 'Region':
                    area: PlxRegion | PlxZone = self.regions[name]
                else:
                    area = self.zones[name]
                if prop == 'Load':
                    area.demand = float(row['value'])
                    area.demand_prof = file_obj
                elif prop == 'Load Scalar':
                    area.load_scalar = float(row['value'])
                    area.load_scalar_prof = file_obj
                elif cls == 'Region' and prop == 'Fixed Load':
                    self.regions[name].fixed_load = float(row['value'])
                    self.regions[name].fixed_load_prof = file_obj
                elif cls == 'Region' and prop == 'Fixed Generation':
                    self.regions[name].fixed_generation = float(row['value'])
                    self.regions[name].fixed_generation_prof = file_obj
                elif cls == 'Zone' and prop == 'Load Participation Factor':
                    self.zones[name].participation_factor = float(row['value'])
                    self.zones[name].participation_profile = file_obj
                else:
                    pass

            elif cls == 'Generator':

                if prop == 'Units':
                    self.generators[name].units = float(row['value'])

                elif prop == 'Max Capacity':
                    self.generators[name].p_max = float(row['value'])

                elif prop == 'Min Stable Level':
                    self.generators[name].p_min = float(row['value'])

                elif prop == 'Efficiency Incr':
                    self.generators[name].hydro_efficiency = float(row['value'])
                    self.generators[name].hydro_ambiguous = self.generators[name].hydro_ambiguous or file_obj is not None

                elif prop == 'Efficiency Base':
                    self.generators[name].hydro_base = float(row['value'])
                    self.generators[name].hydro_ambiguous = self.generators[name].hydro_ambiguous or file_obj is not None

                elif prop in ('Load Point', 'Head Effects Method'):
                    self.generators[name].hydro_ambiguous = True

                elif prop == 'Rating Factor':
                    if file_obj is not None:
                        self.generators[name].rating_factor_prof = file_obj
                        used_profiles.add(file_obj)

                elif prop == 'Aux Fixed':
                    if file_obj is not None:
                        self.generators[name].aux_fixed_prof = file_obj
                        used_profiles.add(file_obj)

                elif prop == 'Must-Run Units':
                    if file_obj is not None:
                        self.generators[name].must_run_units_prof = file_obj
                        used_profiles.add(file_obj)

            elif cls == 'Battery':
                battery: PlexosBattery = self.batteries[name]
                if prop == 'Units':
                    battery.units = float(row['value'])
                elif prop == 'Capacity':
                    battery.capacity = float(row['value'])
                elif prop == 'Max Power':
                    battery.p_max = float(row['value'])
                elif prop == 'Max Load':
                    battery.max_load = float(row['value'])
                elif prop == 'Initial SoC':
                    battery.initial_soc = float(row['value'])
                elif prop == 'Min SoC':
                    battery.min_soc = float(row['value'])
                elif prop == 'Max SoC':
                    battery.max_soc = float(row['value'])
                elif prop == 'Charge Efficiency':
                    battery.charge_efficiency = float(row['value'])
                elif prop == 'Discharge Efficiency':
                    battery.discharge_efficiency = float(row['value'])
                else:
                    pass

            elif cls == 'Storage':
                storage = self.storages[name]
                if prop == 'Units':
                    storage.units = float(row['value'])
                elif prop == 'Min Volume':
                    storage.min_volume = float(row['value'])
                    storage.min_volume_profile = file_obj
                elif prop == 'Max Volume':
                    storage.max_volume = float(row['value'])
                    storage.max_volume_profile = file_obj
                elif prop == 'Initial Volume':
                    storage.initial_volume = float(row['value'])
                    storage.initial_volume_profile = file_obj
                elif prop == 'Natural Inflow':
                    storage.natural_inflow = float(row['value'])
                    storage.inflow_profile = file_obj
                elif prop == 'Natural Inflow Scalar':
                    storage.inflow_scalar = float(row['value'])
                    storage.inflow_scalar_profile = file_obj
                elif prop == 'Natural Inflow Incr':
                    storage.inflow_increment = float(row['value'])
                    storage.inflow_increment_profile = file_obj
                else:
                    pass

            elif cls == 'Waterway':
                waterway = self.waterways[name]
                if prop == 'Min Flow':
                    waterway.min_flow = float(row['value'])
                    waterway.profiled = waterway.profiled or file_obj is not None
                elif prop == 'Max Flow':
                    waterway.max_flow = float(row['value'])
                    waterway.profiled = waterway.profiled or file_obj is not None
                elif prop == 'Input Scalar':
                    waterway.input_scalar = float(row['value'])
                    waterway.profiled = waterway.profiled or file_obj is not None
                elif prop == 'Output Scalar':
                    waterway.output_scalar = float(row['value'])
                    waterway.profiled = waterway.profiled or file_obj is not None
                elif prop == 'Traversal Time':
                    waterway.traversal_time = float(row['value'])
                    waterway.profiled = waterway.profiled or file_obj is not None
                else:
                    pass

            if self.prog_func is not None:
                self.prog_func((i + 1) / properties.shape[0] * 100)

        # load the profiles that are used
        if self.load_profiles:
            if self.text_func is not None:
                self.text_func('Loading input profiles')

            for i, file_obj in enumerate(used_profiles):
                path = file_dict.get(file_obj, None)
                if isinstance(path, str) and path:
                    self.load_profile_if_necessary(key=file_obj,
                                                   path=path,
                                                   zip_file_pointer=zip_file_pointer)
                else:
                    self.profile_issues.append('No unambiguous base file for profile: ' + str(file_obj))
                # show progress
                if self.prog_func is not None:
                    self.prog_func((i + 1) / len(used_profiles) * 100)
        else:
            if self.text_func is not None:
                self.text_func('Skipping input profiles')

    def get_profile_options(self) -> pd.DataFrame:
        """List data-file paths and their associated scenario names.

        :return: Source data IDs, file names, paths and scenario names.
        """
        data: pd.DataFrame | None = self.source_tables.get('t_data', None)
        memberships: pd.DataFrame | None = self.source_tables.get('t_membership', None)
        objects: pd.DataFrame | None = self.source_tables.get('t_object', None)
        classes: pd.DataFrame | None = self.source_tables.get('t_class', None)
        texts: pd.DataFrame | None = self.source_tables.get('t_text', None)
        tags: pd.DataFrame | None = self.source_tables.get('t_tag', None)
        if data is None or memberships is None or objects is None or classes is None or texts is None:
            result: pd.DataFrame = pd.DataFrame(columns=['data_id', 'file_name', 'path', 'scenario'])
        else:
            class_names: pd.Series = classes.set_index('class_id')['name']
            object_classes: pd.Series = objects.set_index('object_id')['class_id'].map(class_names)
            object_names: pd.Series = objects.set_index('object_id')['name']
            file_ids: pd.Series = memberships.set_index('membership_id')['child_object_id']
            result = data[['data_id', 'membership_id']].copy()
            result['file_id'] = result['membership_id'].map(file_ids)
            result = result.loc[result['file_id'].map(object_classes) == 'Data File']
            result['file_name'] = result['file_id'].map(object_names)
            result = result.merge(texts[['data_id', 'value']], on='data_id', how='inner')
            result = result.rename(columns={'value': 'path'})
            if tags is None:
                result['scenario'] = None
            else:
                scenario_tags: pd.DataFrame = tags.loc[tags['object_id'].map(object_classes) == 'Scenario'].copy()
                scenario_tags['scenario'] = scenario_tags['object_id'].map(object_names)
                result = result.merge(scenario_tags[['data_id', 'scenario']], on='data_id', how='left')
            result = result[['data_id', 'file_name', 'path', 'scenario']]
        return result

    def get_model_scenarios(self) -> pd.DataFrame:
        """List the scenario objects associated with each PLEXOS model.

        :return: Model and scenario names in source membership order.
        """
        memberships: pd.DataFrame | None = self.source_tables.get('t_membership', None)
        objects: pd.DataFrame | None = self.source_tables.get('t_object', None)
        classes: pd.DataFrame | None = self.source_tables.get('t_class', None)
        collections: pd.DataFrame | None = self.source_tables.get('t_collection', None)
        if memberships is None or objects is None or classes is None or collections is None:
            result: pd.DataFrame = pd.DataFrame(columns=['model', 'scenario'])
        else:
            class_names: pd.Series = classes.set_index('class_id')['name']
            collection_names: pd.Series = collections.set_index('collection_id')['name']
            object_names: pd.Series = objects.set_index('object_id')['name']
            selected: pd.Series = ((memberships['parent_class_id'].map(class_names) == 'Model') &
                                   (memberships['child_class_id'].map(class_names) == 'Scenario') &
                                   (memberships['collection_id'].map(collection_names) == 'Scenarios'))
            result = memberships.loc[selected, ['parent_object_id', 'child_object_id']].copy()
            result['model'] = result['parent_object_id'].map(object_names)
            result['scenario'] = result['child_object_id'].map(object_names)
            result = result[['model', 'scenario']]
        return result

    def get_scenario_read_orders(self) -> pd.DataFrame:
        """Return scenario and model-specific read orders without resolving conflicts.

        :return: Membership IDs, model and scenario names, and their read orders.
        """
        memberships: pd.DataFrame | None = self.source_tables.get('t_membership', None)
        objects: pd.DataFrame | None = self.source_tables.get('t_object', None)
        classes: pd.DataFrame | None = self.source_tables.get('t_class', None)
        collections: pd.DataFrame | None = self.source_tables.get('t_collection', None)
        attributes: pd.DataFrame | None = self.source_tables.get('t_attribute', None)
        attribute_data: pd.DataFrame | None = self.source_tables.get('t_attribute_data', None)
        properties: pd.DataFrame | None = self.source_tables.get('t_property', None)
        data: pd.DataFrame | None = self.source_tables.get('t_data', None)
        columns: list[str] = ['membership_id', 'model', 'scenario', 'scenario_order', 'model_order',
                              'model_order_ambiguous']
        if memberships is None or objects is None or classes is None or collections is None:
            result: pd.DataFrame = pd.DataFrame(columns=columns)
        else:
            class_names: pd.Series = classes.set_index('class_id')['name']
            collection_names: pd.Series = collections.set_index('collection_id')['name']
            object_names: pd.Series = objects.set_index('object_id')['name']
            selected: pd.Series = ((memberships['parent_class_id'].map(class_names) == 'Model') &
                                   (memberships['child_class_id'].map(class_names) == 'Scenario') &
                                   (memberships['collection_id'].map(collection_names) == 'Scenarios'))
            result = memberships.loc[selected, ['membership_id', 'parent_object_id', 'child_object_id']].copy()
            result['model'] = result['parent_object_id'].map(object_names)
            result['scenario'] = result['child_object_id'].map(object_names)
            result['scenario_order'] = 0.0
            result['model_order'] = np.nan
            result['model_order_ambiguous'] = False
            if attributes is not None and attribute_data is not None:
                scenario_attribute: pd.Series = ((attributes['name'] == 'Read Order') &
                                                 (attributes['class_id'].map(class_names) == 'Scenario'))
                attribute_ids: pd.Series = attributes.loc[scenario_attribute, 'attribute_id']
                orders: pd.DataFrame = attribute_data.loc[attribute_data['attribute_id'].isin(attribute_ids)]
                counts: pd.Series = orders.groupby('object_id')['value'].count()
                unique_orders: pd.Series = orders.loc[orders['object_id'].map(counts) == 1].set_index('object_id')['value']
                supplied: pd.Series = result['child_object_id'].map(unique_orders)
                result.loc[supplied.notna(), 'scenario_order'] = pd.to_numeric(supplied[supplied.notna()], errors='coerce')
                result.loc[result['child_object_id'].map(counts).fillna(0) > 1, 'scenario_order'] = np.nan
            else:
                pass
            if properties is not None and data is not None:
                model_collections: pd.Series = collections.loc[
                    (collections['parent_class_id'].map(class_names) == 'Model') &
                    (collections['child_class_id'].map(class_names) == 'Scenario') &
                    (collections['name'] == 'Scenarios'), 'collection_id']
                order_ids: pd.Series = properties.loc[(properties['name'] == 'Read Order') &
                                                       properties['collection_id'].isin(model_collections), 'property_id']
                overrides: pd.DataFrame = data.loc[data['property_id'].isin(order_ids)]
                override_counts: pd.Series = overrides.groupby('membership_id')['value'].count()
                unique_overrides: pd.Series = overrides.loc[
                    overrides['membership_id'].map(override_counts) == 1].set_index('membership_id')['value']
                result['model_order'] = pd.to_numeric(result['membership_id'].map(unique_overrides), errors='coerce')
                result['model_order_ambiguous'] = result['membership_id'].map(override_counts).fillna(0) > 1
            else:
                pass
            result = result[columns]
        return result

    def get_buses_dictionary(self):
        """
        Get dictionary relating the bus name to the latitude, longitude, voltage and name
        >>> bus_dict[name]
        >>> latitude, longitude, voltage, name
        :return: dictionary
        """
        return {b.name: (b.latitude, b.longitude, b.voltage, b.name) for b in self.nodes.values()}

    def get_all_branches_dictionary(self):
        """
        Returns a dictionary with all the Branches by the name
        :return: dictionary name -> object
        """
        z = self.lines.copy()  # start with x's keys and values
        z.update(self.transformers)
        return z

    def get_branch_ratings(self, n=None):
        """
        Get DataFrame with the dynamic branch ratings
        :param n: number of time steps to extrapolate the profile
        :return: DataFrame
        """

        """
        plexos index
        M1-D1-P1
        M4-D1-P1

        M1-3
        M4-5
        M6-8
        M9-10
        M11-12
        """

        # merge the max rating profiles for each of the Branches with profiles
        df = None
        for name, branch in self.get_all_branches_dictionary().items():

            if branch.rate_max_prof is not None:
                profile = self.data_profiles[branch.rate_max_prof].set_index('Pattern')
                new_df = profile[[name]]
                if df is None:
                    df = new_df
                else:
                    df = pd.concat([df, new_df], axis=1, sort=False)

        if n is None:
            return df

        # generate dates from the stupid plexos index
        for i, val in enumerate(df.index.values):
            m = val.replace('M', '').split('-')[0]
            df.index.values[i] = datetime(2000, int(m), 1)

        # generate new index according to the number of elements n
        new_index = [datetime(2000, 1, 1) + timedelta(hours=i) for i in range(n)]

        # forward fill...
        df2 = df.reindex(new_index).ffill()

        return df2


def get_st_generation_sent_out(plexos_results_folder):
    """
    Get the generation auxiliary use from a PLEXOS results folder
    :param plexos_results_folder: PLEXOS results folder
    :return: pandas DataFrame with the generation dispatch
    """
    fname = os.path.join(plexos_results_folder, 'Interval', 'ST Generator.Generation Sent Out.csv')

    df = pd.read_csv(fname, index_col='DATETIME')
    df = pd.read_csv(fname, index_col='DATETIME')

    return df


def get_st_node_load(plexos_results_folder, parse_dates=False):
    """
    Get the node load use from a PLEXOS results folder
    :param plexos_results_folder: PLEXOS results folder
    :param parse_dates: Parse the dates?
    :return: pandas DataFrame with the node load
    """
    fname = os.path.join(plexos_results_folder, 'Interval', 'ST Node.Load.csv')

    if parse_dates:
        df = pd.read_csv(fname, index_col='DATETIME', parse_dates=True, dayfirst=True)
    else:
        df = pd.read_csv(fname, index_col='DATETIME')

    return df


def plx_to_veragrid(mdl: PlxModel, plexos_results_folder, time_indices=None, text_func=None, prog_func=None):
    """
    Reads plexos model with results and creates a VeraGrid model
    :param mdl: Plexos model instance
    :param plexos_results_folder: plexos results folder
    :param time_indices: time indices to sample
    :param text_func:
    :param prog_func:
    :return: MultiCircuit instance
    """
    gen_df = get_st_generation_sent_out(plexos_results_folder=plexos_results_folder)
    load_df = get_st_node_load(plexos_results_folder=plexos_results_folder)
    rating_df = mdl.get_branch_ratings(n=load_df.shape[0])

    circuit = MultiCircuit()
    circuit.name = 'Grid from PLEXOS model'
    circuit.comments = 'Grid from PLEXOS model'
    # keep the time profile

    if 'DATETIME' in gen_df.columns.values:
        t = pd.to_datetime(gen_df['DATETIME']).values
    else:
        t = gen_df.index.values

    if time_indices is not None:
        circuit.time_profile = t[time_indices]
    else:
        circuit.time_profile = t

    n_total = len(mdl.nodes) + len(mdl.generators) + len(mdl.branches)
    nn = 0

    # add the buses and the loads (in plexos there is only one load per bus)
    bus_dict = dict()
    for name, elm in mdl.nodes.items():
        bus = Bus(name=name, Vnom=elm.voltage,
                  latitude=elm.longitude,
                  longitude=-elm.latitude,
                  area=elm.region.name,
                  zone=elm.zone.name)

        # add the bus to the buses dictionary
        bus_dict[name] = bus

        # add the bus to the circuit
        bus.ensure_profiles_exist(circuit.time_profile)
        circuit.add_bus(bus)

        # add the load and its profile if it is not zero
        if name in load_df.columns.values:
            if time_indices is not None:
                load_profile = load_df[name].values[time_indices]
            else:
                load_profile = load_df[name].values

            if (load_profile != 0).any():
                load = Load(name='Load@' + name,
                            P=elm.load,
                            Q=elm.load * 0.8, )
                load.P_prof = load_profile
                load.Q_prof = load_profile * 0.8
                load.ensure_profiles_exist(circuit.time_profile)
                circuit.add_load(bus, load)

        if text_func is not None:
            text_func("Creating VeraGrid model: Buses")

        if prog_func is not None:
            prog_func((nn / n_total) * 100)
        nn += 1

    # add the generators
    for name, elm in mdl.generators.items():
        if name in gen_df.columns.values:

            if time_indices is not None:
                gen_profile = gen_df[name].values[time_indices]
            else:
                gen_profile = gen_df[name].values

            gen = Generator(name=name,
                            Pmin=elm.p_min,
                            Pmax=elm.p_max)
            gen.P_prof = gen_profile
            bus = bus_dict[elm.node.name]
            gen.ensure_profiles_exist(circuit.time_profile)
            circuit.add_generator(bus, gen)

        if text_func is not None:
            text_func("Creating VeraGrid model: Buses")

        if prog_func is not None:
            prog_func((nn / n_total) * 100)
        nn += 1

    # add the lines
    for name, elm in mdl.lines.items():
        bus_f = bus_dict[elm.node_from.name]
        bus_t = bus_dict[elm.node_to.name]

        if name in rating_df.columns.values:
            profile = rating_df[name].values
            rating = profile.max()
        else:
            profile = None
            rating = elm.rate_max

        br = Line(bus_from=bus_f,
                  bus_to=bus_t,
                  name=name,
                  active=elm.units,
                  r=elm.r,
                  x=elm.x,
                  rate=rating)
        br.rate_prof = profile
        br.ensure_profiles_exist(circuit.time_profile)
        circuit.add_line(br)

        if text_func is not None:
            text_func("Creating VeraGrid model: Buses")

        if prog_func is not None:
            prog_func(nn / n_total * 100)
        nn += 1

    # add the transformers
    for name, elm in mdl.transformers.items():
        bus_f = bus_dict[elm.node_from.name]
        bus_t = bus_dict[elm.node_to.name]

        if name in rating_df.columns.values:
            profile = rating_df[name].values
            rating = profile.max()
        else:
            profile = None
            rating = elm.rate_max

        br = Transformer2W(bus_from=bus_f,
                           bus_to=bus_t,
                           name=name,
                           active=elm.units,
                           r=elm.r,
                           x=elm.x,
                           rate=rating)
        br.rate_prof = profile
        br.ensure_profiles_exist(circuit.time_profile)
        circuit.add_transformer2w(br)

        if text_func is not None:
            text_func("Creating VeraGrid model: Buses")

        if prog_func is not None:
            prog_func(nn / n_total * 100)
        nn += 1

    return circuit
