# Associate each injection to a node, never to a branch

## The issue

A load or generator should not be connected to a (dangling) line or other branch as a substitute for that node.

When a connection node is missing or unclear, software may have to infer how an injection relates to a branch.
That makes the electrical network ambiguous: power injections belong at nodes, while branches connect pairs of
nodes.

```mermaid
flowchart LR
    I["Load or generator"] --> T1{{"T1"}} ---> L["ACLineSegment"]
    L --- T3{{"T3"}}
    T3 --> CN2(("CN2"))
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```

This is possible in CGMES, but goes against electrotechnical theory, which always requires a connection node.

Hence, proper software would have to invent the missing node or disregards the load or generator and the AcLineSegment.

# Proposal

Forbid the association of shunt (loads, generators, etc.) or branch elements without 
connectivity nodes to connect them.

```mermaid
flowchart LR
    I["Load or generator"] --> T1{{"T1"}}
    T1 --> CN1(("CN1"))
    CN1 --- T2{{"T2"}}
    T2 --- B["Branch"]
    B --- T3{{"T3"}}
    T3 --- CN2(("CN2"))
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```

## CGMES objects

- `Terminal.ConductingEquipment`, `Terminal.ConnectivityNode`: [CGMES 3
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L18), [CGMES 2.4.15
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L18).
- `EnergyConsumer.p`, `EnergyConsumer.q`: [CGMES 3
  EnergyConsumer](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/energy_consumer.py#L20).
- `RotatingMachine.p`, `RotatingMachine.q`: [CGMES 3
  RotatingMachine](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/rotating_machine.py#L24).
- `ACLineSegment`: [CGMES 3
  ACLineSegment](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ac_line_segment.py#L14).
