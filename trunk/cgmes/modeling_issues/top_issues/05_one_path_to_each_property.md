# Give important values one clear path

## The issue

The same value can be reached in several ways. Nominal voltage, for example, may be on equipment, on its
VoltageLevel container, or on a node reached through a Terminal. Software needs fallback code to try these
paths and decide what to do when values disagree.

```mermaid
flowchart TD
    EQ["Equipment"] -->|BaseVoltage| BV["BaseVoltage<br/>nominalVoltage"]
    EQ -->|EquipmentContainer| EC["Container"]
    EC --> VL["VoltageLevel"]
    VL -->|BaseVoltage| BV
    EQ --> T1{{"T1"}}
    T1 --> CN1(("CN1"))
    CN1 --> VL
    T1 --> TN["TopologicalNode"]
    TN -->|BaseVoltage| BV
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```

This is a result of using intermediate polymorphic objects as valid final clases.
And a result of type-casting instead of final object usage for key property definition, such as the nominal voltage.

# Proposal

Specify one authoritative path for nominal voltage and other repeated values. Clarify which value wins
if multiple paths provide different values. Where possible, avoid requiring software to search several routes
for the same information.

Conversion paths: [voltage recovery](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L997), [terminal voltage
hints](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L347).

```mermaid
flowchart LR
    EQ["Equipment"] --> BV["BaseVoltage"]
    BV --> NV["nominalVoltage"]
```


## CGMES objects

- `ConductingEquipment.BaseVoltage`: [CGMES
  3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L18), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L18).
- `Equipment.EquipmentContainer`: [CGMES
  3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equipment.py#L23), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equipment.py#L17).
- `VoltageLevel.BaseVoltage`: [CGMES
  3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/voltage_level.py#L19), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/voltage_level.py#L18).
- `Terminal.ConnectivityNode`, `Terminal.TopologicalNode`: [CGMES 3
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L20).
- `TopologicalNode.BaseVoltage`, `BaseVoltage.nominalVoltage`: [CGMES 3
  TopologicalNode](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_node.py#L28),
  [BaseVoltage](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/base_voltage.py#L22).