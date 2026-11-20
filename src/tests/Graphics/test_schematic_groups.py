import json
import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Diagrams.diagram_group import DiagramGroup
from VeraGridEngine.Devices.Diagrams.schematic_diagram import SchematicDiagram
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.enumerations import DeviceType


def test_group_diagram_roundtrip_and_copy() -> None:
    """A saved group retains its membership, geometry, and independent copy."""
    first: Bus = Bus(name='first')
    second: Bus = Bus(name='second')
    diagram: SchematicDiagram = SchematicDiagram(name='grouped')
    diagram.update_graphic_location(api_object=first, x=10, y=20)
    diagram.update_graphic_location(api_object=second, x=40, y=50)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[first.idtag, second.idtag], x=25, y=35)
    group.x = 100
    diagram.add_group(group)
    assert diagram.groups == (group,)
    with pytest.raises(AttributeError):
        diagram.groups = tuple()

    # Exercise the same JSON boundary used by the VeraGrid archive.
    payload: dict = json.loads(json.dumps(diagram.get_data_dict()))
    restored: SchematicDiagram = SchematicDiagram()
    restored.parse_data(data=payload, obj_dict={DeviceType.BusDevice.value: {first.idtag: first, second.idtag: second}},
                        logger=Logger())
    assert restored.groups[0].get_data_dict() == group.get_data_dict()
    assert restored.query_point(first).x == 10
    rebound_first: Bus = Bus(name='copied first', idtag=first.idtag)
    rebound_second: Bus = Bus(name='copied second', idtag=second.idtag)
    copied: SchematicDiagram = restored.copy(obj_dict={DeviceType.BusDevice.value:
                                                       {first.idtag: rebound_first, second.idtag: rebound_second}})
    assert copied.query_point(rebound_first).api_object is rebound_first
    assert copied.groups[0].bus_ids == [rebound_first.idtag, rebound_second.idtag]
    copied.groups[0].bus_ids.remove(first.idtag)
    assert restored.groups[0].bus_ids == [first.idtag, second.idtag]
    copied.remove_group(copied.groups[0])
    assert not copied.groups and len(restored.groups) == 1

    missing_logger: Logger = Logger()
    restored.parse_data(data=payload, obj_dict={DeviceType.BusDevice.value: {first.idtag: first}},
                        logger=missing_logger)
    assert second.idtag in restored.groups[0].bus_ids
    assert any(entry.msg == 'Diagram group could not find bus' and entry.device == second.idtag
               for entry in missing_logger.entries)

    # Groups saved before custom colours were introduced still use the theme.
    del payload['groups'][0]['color']
    restored.parse_data(data=payload, obj_dict={DeviceType.BusDevice.value: {first.idtag: first, second.idtag: second}},
                        logger=Logger())
    assert restored.groups[0].color is None

    # Diagrams created before groups existed must still load.
    del payload['groups']
    restored.parse_data(data=payload, obj_dict={DeviceType.BusDevice.value: {first.idtag: first, second.idtag: second}},
                        logger=Logger())
    assert not restored.groups


def test_deleting_member_without_widget_preserves_displacement() -> None:
    """Dissolving a moved group preserves the remaining bus and its injection."""
    first: Bus = Bus(name='first')
    second: Bus = Bus(name='second')
    load: Load = Load(name='load')
    load.bus = second
    diagram: SchematicDiagram = SchematicDiagram(name='grouped')
    diagram.update_graphic_location(api_object=first, x=10, y=20)
    diagram.update_graphic_location(api_object=second, x=40, y=50)
    diagram.update_graphic_location(api_object=load, x=60, y=80)
    diagram.set_dock(load, {'owner_device_id': second.idtag, 'nexus_route_points': [(60, 80), (40, 50)]})
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[first.idtag, second.idtag], x=25, y=35)
    diagram.add_group(group)
    group.x += 50
    group.y += 30
    diagram.delete_device(first)
    assert not diagram.groups
    assert (diagram.query_point(second).x, diagram.query_point(second).y) == (90, 80)
    assert (diagram.query_point(load).x, diagram.query_point(load).y) == (110, 110)
    assert diagram.get_dock(load)['nexus_route_points'] == [(110, 110), (90, 80)]
