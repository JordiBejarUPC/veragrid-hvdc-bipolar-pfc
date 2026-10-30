# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.  
# SPDX-License-Identifier: MPL-2.0
import math
import numpy as np
from datetime import datetime
from collections.abc import Mapping
from typing import Dict
import pyproj
from VeraGridEngine.Devices.Injections.battery import Battery
from VeraGridEngine.Devices.Injections.shunt import Shunt
from VeraGridEngine.Devices.Aggregation.branch_group import BranchGroup
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Branches.transformer import TransformerType, Transformer2W
from VeraGridEngine.Devices.Branches.hvdc_line import HvdcLine
from VeraGridEngine.enumerations import BuildStatus, GeneratorControlMode
from VeraGridEngine.Devices.Branches.line import SequenceLineType, Line
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Aggregation.country import Country
from VeraGridEngine.Devices.multi_circuit import MultiCircuit

from VeraGridEngine.Utils.optional_dependencies import optional_dependency_failure

# PyPSA is optional and can remain stale after a VeraGrid upgrade; validate its entry point here.
try:
    import pypsa
    from pypsa import Network

    PYPSA_AVAILABLE = True
    PYPSA_UNAVAILABLE_REASON: str = ""
except (ImportError, AttributeError, OSError, RuntimeError, ValueError, TypeError) as error:
    PYPSA_AVAILABLE = False
    PYPSA_UNAVAILABLE_REASON = optional_dependency_failure("pypsa", error)


class PyPSAParser:
    """
    PyPSAParser
    """

    __slots__ = (
        "pypsa_grid",
        "grid",
        "logger",
        "nt",
        "srid",
        "to_latlon_converter",
        "to_xy_converter",
        "countries",
        "buses",
        "line_types",
        "transformer_types",
    )

    def __init__(self, pypsa_grid: 'pypsa.Network', logger: Logger):
        """

        :param pypsa_grid:
        :param logger:
        """
        self.pypsa_grid = pypsa_grid
        self.grid = MultiCircuit(pypsa_grid.name)  # todo: PyPSA doesn't provide f_base
        self.logger = logger

        self.nt = len(pypsa_grid.snapshots)
        snapshot = pypsa_grid.snapshots[0]
        if isinstance(snapshot, datetime):
            start_time = snapshot
        else:
            # Static PyPSA networks can label snapshots with integers, so use a stable profile origin.
            start_time = datetime(2000, 1, 1)
        self.grid.create_profiles(self.nt, 1, 'h', start_time)  # todo: don't assume hourly intervals

        self.srid = self.pypsa_grid.srid  # EPSG number

        # geo_crs: EPSG:4326  # general geographic projection, not used for metric measures. "EPSG:4326" is the standard used by OSM and google maps
        # distance_crs: EPSG:3857  # projection for distance measurements only. Possible recommended values are "EPSG:3857" (used by OSM and Google Maps)
        # area_crs: ESRI:54009  # projection for area measurements only. Possible recommended values are Global Mollweide "ESRI:54009"
        self.to_latlon_converter = pyproj.Transformer.from_crs(self.srid, 4326, always_xy=False)
        self.to_xy_converter = pyproj.Transformer.from_crs(self.srid, 3857, always_xy=False)

        self.countries = self._parse_countries()
        self.buses = self._parse_buses()
        self.line_types = self._parse_line_types()
        self.transformer_types = self._parse_transformer_types()

    @staticmethod
    def _parse_date(raw: str) -> datetime:
        return datetime.strptime(raw, '%Y-%m-%d')

    @staticmethod
    def _finite_float(value: float | int, default: float) -> float:
        """Return a finite PyPSA scalar or the VeraGrid-safe default.

        :param value: PyPSA numeric field, which can use NaN or infinity for an unset value.
        :param default: Finite VeraGrid value used when the input is not finite.
        :return: Finite numeric value.
        """
        numeric_value: float = float(value)
        if math.isfinite(numeric_value):
            return numeric_value
        else:
            return default

    @staticmethod
    def _profile_capacity(data) -> float:
        """Select the finite PyPSA capacity that scales an availability profile.

        :param data: PyPSA component row containing nominal and expansion capacities.
        :return: Finite MW capacity associated with the time series.
        """
        for column_name in ["p_nom_opt", "p_nom", "p_nom_max"]:
            capacity = PyPSAParser._finite_float(data[column_name], 0.0)
            if capacity > 0.0:
                return capacity
            else:
                pass
        return 0.0

    @staticmethod
    def _finite_array(values: np.ndarray, default: float = 0.0) -> np.ndarray:
        """Replace non-finite PyPSA time-series values before profile creation.

        :param values: PyPSA profile values.
        :param default: Finite replacement for missing or unbounded values.
        :return: Finite profile values.
        """
        return np.nan_to_num(values, nan=default, posinf=default, neginf=default)

    @staticmethod
    def _is_active(data) -> bool:
        """
        Returns whether the given component is active. This feature is only
        supported by some PyPSA networks, e.g. those in the PyPSA-Eur models.
        :param data: the component data.
        """
        try:
            return not data['under_construction']
        except KeyError:
            return True

    def _parse_countries(self) -> "Mapping[str, Country]":
        """
        Parses the country data from the PyPSA network.
        :return: a mapping from country name to VeraGrid `Country` objects.
        """
        by_name = {}
        for name in self.pypsa_grid.meta.get('countries', list()):
            country = Country(name)
            self.grid.add_country(country)
            by_name[name] = country
        return by_name

    def _parse_buses(self) -> Dict[str, Bus]:
        """
        Parses the bus data from the PyPSA network.
        :return: a mapping from bus name to VeraGrid `Bus` objects.
        """

        by_name: Dict[str, Bus] = dict()
        for ix, data in self.pypsa_grid.buses.iterrows():
            active = self._is_active(data)
            is_slack = data['control'] == 'Slack'  # otherwise 'PQ' or 'PV'
            is_dc = data['carrier'] == 'DC'
            country_name = data.get('country', None)
            country = self.countries.get(country_name, None)

            # the longitude and latitude come stored in x, y depending on the projection (self.srid)
            x = self._finite_float(data['x'], 0.0)
            y = self._finite_float(data['y'], 0.0)
            lon, lat = self.to_latlon_converter.transform(xx=x, yy=y)
            x2, y2 = self.to_xy_converter.transform(xx=x, yy=y)

            bus = Bus(name=ix,
                      Vnom=self._finite_float(data['v_nom'], 1.0),
                      vmin=self._finite_float(data['v_mag_pu_min'], 0.9),
                      vmax=self._finite_float(data['v_mag_pu_max'], 1.1),
                      xpos=x2,
                      ypos=y2,
                      longitude=lon,
                      latitude=lat,
                      active=active,
                      is_slack=is_slack,
                      is_dc=is_dc,
                      country=country)
            self.grid.add_bus(bus)
            by_name[ix] = bus

        return by_name

    def _parse_generators(self):
        """
        Parses the generator row from the PyPSA network.
        """

        """
        'bus'
        'control'
        'type'
        'p_nom'
        'p_nom_mod'
        'p_nom_extendable'
        'p_nom_min'
        'p_nom_max'
        'p_min_pu'
        'p_max_pu'
        'p_set'
        'e_sum_min'
        'e_sum_max'
        'q_set'
        'sign'
        'carrier'
        'marginal_cost'
        'marginal_cost_quadratic'
        'active'
        'build_year'
        'lifetime'
        'capital_cost'
        'efficiency'
        'committable'
        'start_up_cost'
        'shut_down_cost'
        'stand_by_cost'
        'min_up_time'
        'min_down_time'
        'up_time_before'
        'down_time_before'
        'ramp_limit_up'
        'ramp_limit_down'
        'ramp_limit_start_up'
        'ramp_limit_shut_down'
        'weight'
        'p_nom_opt'        
        """

        for name, row in self.pypsa_grid.generators.iterrows():

            bus = self.buses[row['bus']]

            control_mode=GeneratorControlMode.V if row['control'] == 'PV' else GeneratorControlMode.Q

            Pmin = self._finite_float(row['p_nom_min'], -1e20)
            Pmax = self._finite_float(row['p_nom_max'], 1e20)

            elm = Generator(
                name=name,
                P=self._finite_float(row['p_set'], 0.0) * row['sign'],
                Q=self._finite_float(row['q_set'], 0.0) * row['sign'],
                control_mode=control_mode,
                active=row['active'],
                Snom=self._finite_float(row['p_nom'], 0.0),
                Pmin=Pmin,
                Pmax=Pmax,
                opex=self._finite_float(row['marginal_cost'], 0.0),
                Cost=self._finite_float(row['marginal_cost'], 0.0),
                Cost2=self._finite_float(row['marginal_cost_quadratic'], 0.0),
                capex=self._finite_float(row['capital_cost'], 0.0) * self._finite_float(row['p_nom'], 0.0),
                enabled_dispatch=bool(row['committable']),
            )

            elm.Cost2 = row.get('marginal_cost_quadratic', 0.0)
            elm.startup_cost = row.get('start_up_cost', 0.0)
            elm.shutdown_cost = row.get('shut_down_cost', 0.0)
            elm.min_time_up = row.get('min_up_time', 0.0)
            elm.min_time_down = row.get('min_down_time', 0.0)
            elm.ramp_up = row.get('ramp_limit_up', 1e20)
            elm.ramp_down = row.get('ramp_limit_down', 1e20)

            self.grid.add_generator(bus=bus, api_obj=elm)

            try:
                P_prof = self._finite_array(self.pypsa_grid.generators_t.p_max_pu[name].to_numpy())
                elm.active_prof.set(np.ones(self.nt, dtype=bool))
                elm.Pmax_prof.set(P_prof * self._profile_capacity(row))

            except KeyError:  # missing p_max_pu[ix]
                self.logger.add_warning(msg="No Generator P profile",
                                        device=name)

    def _parse_storage_units(self):
        """
        Parses the storage units data from the PyPSA network.
        """

        for name, row in self.pypsa_grid.storage_units.iterrows():

            bus = self.buses[row['bus']]
            p_set = self._finite_float(row['p_set'], 0.0)
            q_set = self._finite_float(row['q_set'], 0.0)

            if q_set > 0 or p_set > 0:
                power_factor = p_set / math.sqrt(q_set ** 2 + p_set ** 2)
            else:
                power_factor = 0.8

            control_mode=GeneratorControlMode.V if row['control'] == 'PV' else GeneratorControlMode.Q

            Pmin = self._finite_float(row['p_nom_min'], -1e20)
            Pmax = self._finite_float(row['p_nom_max'], 1e20)

            elm = Battery(
                name=name,
                P=self._finite_float(row['p_set'], 0.0) * row['sign'],
                power_factor=power_factor,
                control_mode=control_mode,
                Snom=self._finite_float(row['p_nom'], 0.0),
                active=row['active'],
                Pmin=Pmin,
                Pmax=Pmax,
                opex=self._finite_float(row['marginal_cost'], 0.0),
                Cost=self._finite_float(row['marginal_cost'], 0.0),
                capex=self._finite_float(row['capital_cost'], 0.0) * self._finite_float(row['p_nom'], 0.0),
                enabled_dispatch=bool(row.get('p_dispatch', True)),
            )

            elm.Enom = row.get('e_nom', 9999.0)
            elm.Cost2 = row.get('marginal_cost_quadratic', 0.0)
            elm.startup_cost = row.get('start_up_cost', 0.0)
            elm.shutdown_cost = row.get('shut_down_cost', 0.0)
            elm.min_time_up = row.get('min_up_time', 0.0)
            elm.min_time_down = row.get('min_down_time', 0.0)
            elm.ramp_up = row.get('ramp_limit_up', 1e20)
            elm.ramp_down = row.get('ramp_limit_down', 1e20)

            self.grid.add_battery(bus=bus, api_obj=elm)

            try:
                P_prof = self.pypsa_grid.generators_t.p_max_pu[name].to_numpy()
                elm.active_prof.set(np.ones(self.nt, dtype=bool))
                elm.Pmax_prof.set(P_prof * elm.Snom)

            except KeyError:  # missing p_max_pu[ix]
                self.logger.add_warning(msg="No Generator P profile",
                                        device=name)

    def _parse_stores(self):
        """
        Parses the stores data from the PyPSA network.
        """
        if len(self.pypsa_grid.stores) > 0:
            self.logger.add_warning('Stores not currently supported')

    def _parse_loads(self):
        """
        Parses the load data from the PyPSA network.
        """
        for ix, data in self.pypsa_grid.loads.iterrows():
            bus = self.buses[data['bus']]
            active = self._is_active(data)
            load = Load(name=ix,
                        P=self._finite_float(data['p_set'], 0.0),
                        Q=self._finite_float(data['q_set'], 0.0),
                        active=active)
            self.grid.add_load(bus, load)
            try:
                P_prof = self.pypsa_grid.loads_t.p_set[ix].to_numpy()
                load.active_prof = np.ones(self.nt, dtype=bool)
                load.P_prof = P_prof
            except KeyError:
                pass

    def _parse_line_types(self) -> Dict[str, SequenceLineType]:
        """
        Parses the line type data from the PyPSA network.
        :return: a mapping from type name to VeraGrid `SequenceLineType` objects.
        """
        by_name: Dict[str, SequenceLineType] = dict()
        for ix, data in self.pypsa_grid.line_types.iterrows():
            # Compute shunt susceptance in S/km from shunt capacitance in nF/km.
            omega = 2 * math.pi * data['f_nom']  # Hz
            b = data['c_per_length'] * omega * 1e-3  # in uS
            kind = SequenceLineType(name=ix, Imax=data['i_nom'], R=data['r_per_length'], X=data['x_per_length'], B=b)
            self.grid.add_sequence_line(kind)
            by_name[ix] = kind
        return by_name

    def _parse_lines(self):
        """
        Parses the line data from the PyPSA network.
        """
        w = 2.0 * np.pi * self.grid.fBase
        for ix, row in self.pypsa_grid.lines.iterrows():
            from_bus = self.buses[row['bus0']]
            to_bus = self.buses[row['bus1']]
            copy_count = int(row['num_parallel'])
            length = row['length']
            status = BuildStatus.Commissioned
            name = row.get('name', ix)

            if copy_count > 1:
                # More than onle line, make a group for later...
                group = BranchGroup(name=name)
                self.grid.add_branch_group(group)

                rate = row['s_nom'] / copy_count
            else:
                group = None
                rate = row['s_nom']

            for i in range(copy_count if copy_count > 1 else 1):
                elm = Line(
                    bus_from=from_bus,
                    bus_to=to_bus,
                    name=name,
                    code=name,
                    active=bool(row['active']),
                    length=length,
                    rate=rate,
                    opex=row['capital_cost'],
                    build_status=status
                )

                if group is not None:
                    elm.group = group

                template = self.line_types.get(row['type'], None)
                if template is None:
                    elm.R = row['r']
                    elm.X = row['x']
                    elm.B = row['b']
                    elm.fill_design_properties(
                        r_ohm=row['r'],
                        x_ohm=row['x'],
                        c_nf=row['b'] / w * 1e9,
                        freq=self.grid.fBase,
                        length=length,
                        Imax=0,
                        Sbase=self.grid.Sbase,
                    )
                    elm.rate = rate
                else:
                    elm.apply_template(obj=template, Sbase=self.grid.Sbase, freq=self.grid.fBase)

                self.grid.add_line(elm)

    def _parse_hvdc(self):
        """
        Parses the HVDC data from the PyPSA network.
        """
        for ix, data in self.pypsa_grid.links.iterrows():
            from_bus = self.buses[data['bus0']]
            to_bus = self.buses[data['bus1']]
            carrier = str(data['carrier']).lower()
            if carrier in ['', 'dc', 'hvdc']:
                active = self._is_active(data)
                self.grid.add_hvdc(
                    HvdcLine(bus_from=from_bus,
                             bus_to=to_bus,
                             name=ix,
                             active=active,
                             rate=data['p_nom'] * data['p_max_pu'],
                             Pset=data['p_set'],
                             opex=data['capital_cost'],
                             length=data['length'])
                )
            else:
                self.logger.add_warning(msg="Non-electric PyPSA link not imported", device=ix)

    def _parse_transformer_types(self) -> Dict[str, TransformerType]:
        """
        Parses the transformer type data from the PyPSA network.
        :return: a mapping from type name to VeraGrid `TransformerType` objects.
        """
        by_name: Dict[str, TransformerType] = dict()
        for ix, data in self.pypsa_grid.transformer_types.iterrows():
            kind = TransformerType(name=str(ix),
                                   hv_nominal_voltage=data['v_nom_0'],
                                   lv_nominal_voltage=data['v_nom_1'],
                                   nominal_power=data['s_nom'],
                                   iron_losses=data['pfe'],
                                   no_load_current=data['i0'],
                                   short_circuit_voltage=data['vsc'])
            self.grid.add_transformer_type(kind)
            by_name[ix] = kind
        return by_name

    def _parse_transformers(self):
        """
        Parses the transformer data from the PyPSA network.
        """
        for ix, data in self.pypsa_grid.transformers.iterrows():
            from_bus = self.buses[data['bus0']]
            to_bus = self.buses[data['bus1']]
            proto = Transformer2W(bus_from=from_bus,
                                  bus_to=to_bus,
                                  name=f'{ix}-proto',
                                  tap_module=data['tap_ratio'],
                                  tap_phase=data['phase_shift'])

            copy_count = int(data['num_parallel'])

            template = self.transformer_types.get(data['type'], None)

            if template is not None:
                proto.apply_template(obj=template, Sbase=self.grid.Sbase, logger=self.logger)
            else:
                proto.R = data['r']
                proto.X = data['x']
                proto.G = data['g']
                proto.B = data['b']
                if copy_count:
                    proto.rate = data['s_nom'] / copy_count

            for i in range(copy_count):
                transformer = proto.copy()
                transformer.name = f'{ix}-{i}'
                self.grid.add_transformer2w(transformer)

    def _parse_shunts(self):
        """
        Parses the shunt impedances row from the PyPSA network.
        """
        for name, row in self.pypsa_grid.shunt_impedances.iterrows():
            bus = self.buses[row['bus']]
            V2 = (bus.Vnom * 1e3) ** 2
            g = row['g']  # in Siemens
            b = row['b']  # in Siemens
            G = V2 * g * 1e-6  # in MW
            B = V2 * b * 1e-6  # in MVAr

            elm = Shunt(
                name=row['name'],
                G=G,
                B=B,
                active=bool(row["active"])
            )
            self.grid.add_shunt(bus=bus, api_obj=elm)

    def parse(self) -> MultiCircuit:
        """
        Parses the PyPSA network.
        :return: the VeraGrid circuit object.
        """
        self._parse_generators()
        self._parse_storage_units()
        self._parse_stores()
        self._parse_loads()
        self._parse_lines()
        self._parse_hvdc()
        self._parse_transformers()
        self._parse_shunts()
        return self.grid


def pypsa2veragrid(network: 'pypsa.Network', logger: Logger) -> MultiCircuit:
    """

    :param network:
    :param logger:
    :return:
    """
    parser = PyPSAParser(network, logger)
    return parser.parse()


def parse_pypsa_netcdf(file_path: str, logger: Logger) -> MultiCircuit:
    """
    Parses the netCDF file using the PyPSA library.
    :param file_path: the file path
    :param logger: a logger to produce warnings and/or errors.
    :return: the VeraGrid circuit object
    """
    if not PYPSA_AVAILABLE:
        logger.add_error(f"PyPSA unavailable: {PYPSA_UNAVAILABLE_REASON}")
        return MultiCircuit('')
    else:
        network = Network()
        # Reader methods and their optional dependencies vary independently of the Network export.
        try:
            network.import_from_netcdf(file_path)
        except (ImportError, AttributeError) as error:
            logger.add_error(optional_dependency_failure("pypsa", error))
            return MultiCircuit('')
        else:
            return pypsa2veragrid(network, logger)


def parse_pypsa_hdf5(file_path: str, logger: Logger) -> MultiCircuit:
    """
    Parses the HDF5 store file using the PyPSA library.
    :param file_path: the file path
    :param logger: a logger to produce warnings and/or errors.
    :return: the VeraGrid circuit object
    """
    if not PYPSA_AVAILABLE:
        logger.add_error(f"PyPSA unavailable: {PYPSA_UNAVAILABLE_REASON}")
        return MultiCircuit('')
    else:
        network = Network()
        # Reader methods and their optional dependencies vary independently of the Network export.
        try:
            network.import_from_hdf5(file_path)
        except (ImportError, AttributeError) as error:
            logger.add_error(optional_dependency_failure("pypsa", error))
            return MultiCircuit('')
        else:
            return pypsa2veragrid(network, logger)
