"""Convert the available PLEXOS base model to VeraGrid devices."""

import math
import pandas as pd
from VeraGridEngine.Devices import Area, Battery, Bus, FluidNode, FluidPath, FluidTurbine, Generator, Line, Load, Transformer2W, Zone
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.basic_structures import Logger
from plexos_reader_plugin.plx_parser import PlxModel, PlxNode, PlxRegion, PlxZone


def static_node_demand(node: PlxNode, default_participation: float | None = None) -> float | None:
    """Resolve static input demand only when the required factors are known.

    :param node: PLEXOS node with its source memberships.
    :param default_participation: Proven PLEXOS default for this node, if available.
    :return: Node demand in MW, or None when it needs further resolution.
    """
    participation: float | None = node.participation_factor if node.participation_factor is not None else default_participation
    if participation is None or node.participation_profile is not None:
        return None
    else:
        pass
    region: PlxRegion | None = node.region if isinstance(node.region, PlxRegion) else None
    zone: PlxZone | None = node.zone if isinstance(node.zone, PlxZone) else None
    if region is not None:
        if (region.load_scalar_prof is not None or region.fixed_load_prof is not None or
                region.fixed_generation_prof is not None):
            return None
        else:
            region_scalar: float = 1.0 if region.load_scalar is None else region.load_scalar
            region_fixed: float = 0.0 if region.fixed_load is None else region.fixed_load
            region_generation: float = 0.0 if region.fixed_generation is None else region.fixed_generation
    else:
        region_scalar = 1.0
        region_fixed = 0.0
        region_generation = 0.0
    if node.demand_prof is not None:
        return None
    elif node.demand is not None:
        # Regional fixed load/generation distribution needs all node loads.
        if region_fixed != 0 or region_generation != 0:
            return None
        else:
            return node.demand * region_scalar * participation
    elif region is not None and region.demand is not None:
        if region.demand_prof is not None:
            return None
        elif zone is not None and (zone.participation_factor is None or zone.participation_profile is not None):
            return None
        else:
            zone_factor: float = 1.0 if zone is None else float(zone.participation_factor)
            return (region.demand * region_scalar + region_fixed - region_generation) * zone_factor * participation
    elif zone is not None and zone.demand is not None:
        if (zone.demand_prof is not None or zone.load_scalar_prof is not None or
                zone.participation_factor is None or zone.participation_profile is not None):
            return None
        else:
            zone_scalar: float = 1.0 if zone.load_scalar is None else zone.load_scalar
            return zone.demand * zone_scalar * zone.participation_factor * participation
    else:
        return None


def convert_model(model: PlxModel, logger: Logger, scenario_applied: bool = False) -> MultiCircuit:
    """Convert the recognized static records without requiring results files.

    :param model: Parsed PLEXOS model.
    :param logger: Destination for conversion limitations and omissions.
    :param scenario_applied: Whether unambiguous scenario overrides were applied.
    :return: VeraGrid circuit for review.
    """
    circuit: MultiCircuit = MultiCircuit()
    circuit.name = model.name if scenario_applied else 'PLEXOS import'
    buses: dict[str, Bus] = dict()
    areas: dict[str, Area] = dict()
    zones: dict[str, Zone] = dict()
    if scenario_applied:
        logger.add_warning('Only unambiguous static scenario values are applied; time-dependent properties are not fully resolved')
    else:
        logger.add_warning('Scenario overrides and most time-dependent properties are not applied')
    logger.add_warning('Generator dispatch, reactive power and branch MVA ratings are not supplied by this import')
    logger.add_warning('PLEXOS impedance base is not verified; check branch impedances before running power flow')
    for issue in model.parse_issues:
        logger.add_warning(issue)
    # Physical-volume reservoirs can use VeraGrid's fluid units directly after conversion.
    tables: dict[str, pd.DataFrame] = model.source_tables
    config: pd.DataFrame = tables.get('t_config', pd.DataFrame(columns=['element', 'value']))
    hydro_settings: pd.Series = config.loc[config['element'] == 'Hydro Model', 'value']
    unit_settings: pd.Series = config.loc[config['element'] == 'Units', 'value']
    hydro_model: str = str(hydro_settings.iloc[0]) if len(hydro_settings) == 1 else ''
    metric: bool = len(unit_settings) == 1 and str(unit_settings.iloc[0]).casefold() == 'metric'
    objects: pd.DataFrame = tables.get('t_object', pd.DataFrame(columns=['object_id', 'class_id', 'name']))
    classes: pd.DataFrame = tables.get('t_class', pd.DataFrame(columns=['class_id', 'name']))
    attributes: pd.DataFrame = tables.get('t_attribute', pd.DataFrame(columns=['attribute_id', 'class_id', 'name']))
    attribute_data: pd.DataFrame = tables.get('t_attribute_data',
                                               pd.DataFrame(columns=['object_id', 'attribute_id', 'value']))
    class_names: pd.Series = classes.set_index('class_id')['name']
    storage_ids: pd.Series = objects.loc[objects['class_id'].map(class_names) == 'Storage'].set_index('name')['object_id']
    model_ids: pd.Series = attributes.loc[(attributes['class_id'].map(class_names) == 'Storage') &
                                           (attributes['name'] == 'Model'), 'attribute_id']
    storage_models: pd.DataFrame = attribute_data.loc[attribute_data['attribute_id'].isin(model_ids)]
    for name, storage in model.storages.items():
        object_id: str | None = storage_ids.get(name, None)
        overrides: pd.Series = storage_models.loc[storage_models['object_id'] == object_id, 'value']
        override: str = str(overrides.iloc[0]) if len(overrides) == 1 else '0'
        volume_model: bool = (len(overrides) <= 1 and
                              (override in ('3', '3.0') or
                               (override in ('0', '0.0') and hydro_model.casefold() == 'volume')))
        unresolved: bool = any(('Storage', name, prop) in model.unresolved_properties
                               for prop in ('Units', 'Min Volume', 'Max Volume', 'Initial Volume'))
        if (metric and volume_model and storage.units == 1 and storage.max_volume is not None and
                storage.min_volume_profile is None and storage.max_volume_profile is None and
                storage.initial_volume_profile is None and not unresolved):
            minimum: float = 0.0 if storage.min_volume is None else storage.min_volume
            initial: float = 0.0 if storage.initial_volume is None else storage.initial_volume
            if 0 <= minimum <= initial <= storage.max_volume:
                unresolved_inflow: bool = any(('Storage', name, prop) in model.unresolved_properties
                                              for prop in ('Natural Inflow', 'Natural Inflow Scalar',
                                                           'Natural Inflow Incr'))
                if (storage.inflow_profile is None and storage.inflow_scalar_profile is None and
                        storage.inflow_increment_profile is None and not unresolved_inflow and
                        storage.inflow_increment == 0):
                    natural_inflow: float = 0.0 if storage.natural_inflow is None else storage.natural_inflow
                    inflow: float = natural_inflow * storage.inflow_scalar
                else:
                    inflow = 0.0
                    logger.add_warning('Hydro inflow needs profile, increment or qualifier resolution', device=name)
                # One cumec-day is 0.0864 hm³, VeraGrid's reservoir-volume unit.
                reservoir: FluidNode = FluidNode(name=name, min_level=minimum * 0.0864,
                                                  max_level=storage.max_volume * 0.0864,
                                                  current_level=initial * 0.0864, inflow=inflow)
                circuit.add_fluid_node(reservoir)
            else:
                logger.add_warning('Hydro reservoir has invalid volume bounds; skipped', device=name)
        else:
            logger.add_warning('Hydro storage needs unit, status or volume resolution; skipped', device=name)
    # Waterway flow uses the database hydro units, not an individual storage override.
    reservoirs: dict[str, FluidNode] = {node.name: node for node in circuit.fluid_nodes}
    waterway_ids: pd.Series = objects.loc[objects['class_id'].map(class_names) == 'Waterway'].set_index('name')['object_id']
    control_ids: pd.Series = attributes.loc[(attributes['class_id'].map(class_names) == 'Waterway') &
                                             (attributes['name'] == 'Flow Control'), 'attribute_id']
    controls: pd.DataFrame = attribute_data.loc[attribute_data['attribute_id'].isin(control_ids)]
    memberships: pd.DataFrame = tables.get('t_membership', pd.DataFrame(columns=['membership_id', 'parent_object_id',
                                                                                 'parent_class_id', 'child_class_id']))
    data: pd.DataFrame = tables.get('t_data', pd.DataFrame(columns=['data_id', 'membership_id']))
    tags: pd.DataFrame = tables.get('t_tag', pd.DataFrame(columns=['data_id', 'object_id']))
    object_classes: pd.Series = objects.set_index('object_id')['class_id'].map(class_names)
    scenario_ids: pd.Series = tags.loc[tags['object_id'].map(object_classes) == 'Scenario', 'data_id']
    source_memberships: pd.DataFrame = memberships.loc[(memberships['parent_class_id'].map(class_names) == 'Waterway') &
                                                        (memberships['child_class_id'].map(class_names) == 'Storage')]
    qualified_memberships: pd.Series = data.loc[~data['data_id'].isin(scenario_ids), 'membership_id']
    qualified_waterways: set[str] = set(source_memberships.loc[
        source_memberships['membership_id'].isin(qualified_memberships), 'parent_object_id'])
    for name, waterway in model.waterways.items():
        waterway_id: str | None = waterway_ids.get(name, None)
        settings: pd.Series = controls.loc[controls['object_id'] == waterway_id, 'value']
        economic: bool = len(settings) == 0 or (len(settings) == 1 and str(settings.iloc[0]) in ('0', '0.0'))
        unresolved_flow: bool = any(('Waterway', name, prop) in model.unresolved_properties
                                    for prop in ('Min Flow', 'Max Flow', 'Input Scalar', 'Output Scalar', 'Traversal Time'))
        source: FluidNode | None = reservoirs.get(waterway.storage_from, None)
        target: FluidNode | None = reservoirs.get(waterway.storage_to, None)
        if (metric and hydro_model.casefold() == 'volume' and source is not None and target is not None and
                economic and waterway_id not in qualified_waterways and not waterway.profiled and not unresolved_flow and
                waterway.traversal_time == 0 and waterway.input_scalar == 1 and waterway.output_scalar == 1 and
                0 <= waterway.min_flow <= waterway.max_flow):
            path: FluidPath = FluidPath(name=name, source=source, target=target,
                                        min_flow=waterway.min_flow, max_flow=waterway.max_flow)
            circuit.add_fluid_path(path)
        else:
            logger.add_warning('Waterway needs endpoint, unit or flow-constraint resolution; skipped', device=name)
    for name in model.regions:
        area: Area = Area(name=name)
        areas[name] = area
        circuit.add_area(area)
    for name in model.zones:
        zone: Zone = Zone(name=name)
        zones[name] = zone
        circuit.add_zone(zone)
    # PLEXOS defaults participation to one for a region containing one node.
    region_counts: dict[str, int] = dict()
    for node in model.nodes.values():
        if isinstance(node.region, PlxRegion):
            region_counts[node.region.name] = region_counts.get(node.region.name, 0) + 1
        else:
            pass
    for name, node in model.nodes.items():
        area_for_node: Area | None = None
        zone_for_node: Zone | None = None
        if isinstance(node.region, PlxRegion):
            area_for_node = areas.get(node.region.name, None)
        else:
            pass
        if isinstance(node.zone, PlxZone):
            zone_for_node = zones.get(node.zone.name, None)
        else:
            pass
        bus: Bus = Bus(name=name, Vnom=node.voltage, latitude=node.latitude, longitude=node.longitude,
                       active=node.units > 0, area=area_for_node, zone=zone_for_node)
        buses[name] = bus
        circuit.add_bus(bus)
        if node.voltage <= 0:
            logger.add_warning('Node has no positive nominal voltage', device=name)
        else:
            pass
        if node.load != 0:
            circuit.add_load(bus, Load(name='Fixed Load@' + name, P=node.load))
        else:
            pass
        default_participation: float | None = None
        if (not scenario_applied and isinstance(node.region, PlxRegion) and region_counts[node.region.name] == 1 and
                ('Node', name, 'Load Participation Factor') not in model.unresolved_properties):
            default_participation = 1.0
        else:
            pass
        demand: float | None = static_node_demand(node, default_participation)
        if demand is not None:
            if demand != 0:
                circuit.add_load(bus, Load(name='Demand@' + name, P=demand))
            else:
                pass
        elif node.demand is not None or node.demand_prof is not None or isinstance(node.region, PlxRegion) or isinstance(node.zone, PlxZone):
            logger.add_warning('Node demand needs profile, scenario or participation resolution', device=name)
        else:
            pass
    head_counts: dict[str, int] = dict()
    for source_generator in model.generators.values():
        if source_generator.head_storage is not None:
            head_counts[source_generator.head_storage] = head_counts.get(source_generator.head_storage, 0) + 1
        else:
            pass
    generator_ids: pd.Series = objects.loc[objects['class_id'].map(class_names) == 'Generator'].set_index('name')['object_id']
    hydro_memberships: pd.DataFrame = memberships.loc[(memberships['parent_class_id'].map(class_names) == 'Generator') &
                                                       (memberships['child_class_id'].map(class_names) == 'Storage')]
    qualified_generators: set[str] = set(hydro_memberships.loc[
        hydro_memberships['membership_id'].isin(qualified_memberships), 'parent_object_id'])
    outflow_nodes: set[str] = set(path.source.name for path in circuit.fluid_paths)
    for name, source in model.generators.items():
        if source.node is None or source.node.name not in buses:
            logger.add_warning('Generator has no linked node; skipped', device=name)
        else:
            # Minimum stable output applies only to committed units, not every installed unit.
            generator: Generator = Generator(name=name, Pmin=0.0,
                                             Pmax=source.p_max * source.units, active=source.units > 0)
            circuit.add_generator(buses[source.node.name], generator)
            if source.head_storage is not None:
                reservoir = reservoirs.get(source.head_storage, None)
                generator_id: str | None = generator_ids.get(name, None)
                unresolved_hydro: bool = any(('Generator', name, prop) in model.unresolved_properties
                                             for prop in ('Efficiency Incr', 'Efficiency Base', 'Load Point',
                                                          'Head Effects Method', 'Units', 'Max Capacity'))
                # VeraGrid's current hydro formulation handles one terminal turbine per reservoir.
                if (metric and reservoir is not None and source.tail_storage is None and
                        head_counts[source.head_storage] == 1 and source.head_storage not in outflow_nodes and
                        generator_id not in qualified_generators and not source.hydro_ambiguous and
                        not unresolved_hydro and source.hydro_base == 0 and math.isfinite(source.hydro_efficiency) and
                        source.hydro_efficiency > 0 and math.isfinite(generator.Pmax) and generator.Pmax > 0):
                    turbine: FluidTurbine = FluidTurbine(name=name, plant=reservoir, generator=generator,
                                                         efficiency=1.0,
                                                         max_flow_rate=generator.Pmax / source.hydro_efficiency)
                    circuit.add_fluid_turbine(turbine)
                else:
                    logger.add_warning('Hydro generator needs topology or efficiency resolution', device=name)
            else:
                pass
            if source.p_min != 0:
                logger.add_warning('Minimum stable output omitted: unit commitment is not represented',
                                   device=name, value=source.p_min)
            else:
                pass
    for name, source in model.batteries.items():
        if source.node is None or source.node.name not in buses:
            logger.add_warning('Battery has no linked node; skipped', device=name)
        elif not (0 <= source.min_soc <= source.initial_soc <= source.max_soc <= 100 and
                  0 <= source.charge_efficiency <= 100 and 0 <= source.discharge_efficiency <= 100):
            logger.add_warning('Battery state of charge or efficiency is invalid; skipped', device=name)
        else:
            max_load: float = source.p_max if source.max_load is None else source.max_load
            battery: Battery = Battery(name=name, active=source.units > 0,
                                       Pmin=-max_load * source.units, Pmax=source.p_max * source.units,
                                       Enom=source.capacity * source.units, soc=source.initial_soc / 100,
                                       min_soc=source.min_soc / 100, max_soc=source.max_soc / 100,
                                       charge_efficiency=source.charge_efficiency / 100,
                                       discharge_efficiency=source.discharge_efficiency / 100)
            circuit.add_battery(buses[source.node.name], battery)
    for branch_group in (model.lines, model.transformers):
        for name, source in branch_group.items():
            if source.node_from is None or source.node_to is None:
                logger.add_warning('Branch has missing endpoints; skipped', device=name)
            else:
                bus_from: Bus | None = buses.get(source.node_from.name, None)
                bus_to: Bus | None = buses.get(source.node_to.name, None)
                if bus_from is None or bus_to is None:
                    logger.add_warning('Branch endpoints are not present; skipped', device=name)
                else:
                    valid: bool = source.x != 0 and bus_from.Vnom > 0 and bus_to.Vnom > 0
                    if not valid:
                        logger.add_warning('Branch disabled: missing reactance or nominal voltage', device=name)
                    else:
                        pass
                    if branch_group is model.lines:
                        circuit.add_line(Line(bus_from=bus_from, bus_to=bus_to, name=name, r=source.r,
                                              x=source.x, active=bool(source.units) and valid), logger=logger)
                    else:
                        circuit.add_transformer2w(Transformer2W(bus_from=bus_from, bus_to=bus_to, name=name,
                                                                r=source.r, x=source.x,
                                                                active=bool(source.units) and valid))
    return circuit
