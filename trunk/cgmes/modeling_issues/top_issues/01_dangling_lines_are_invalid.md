# Dangling lines should be illegal CGMES

## The issue

An ACLineSegment needs exactly two terminals, and both terminals need network connections. It is invalid if
one terminal has no connection node, or if the second terminal is missing altogether. Either case leaves the
line with an unattached end. This is an aberration in the network model, not a complete line connection.

Dangling lines are an ill consequence of the usage of boundary sets.

VeraGrid currently tries to repair this case by inventing a boundary bus and connecting an external grid to
it. This can make the case solvable, but it hides the missing connection and invents data that was not in
CGMES.

```mermaid
flowchart LR
    N(("CN1")) --> T1{{"T1"}}
    T1 --> L["ACLineSegment"]
    L --> T2{{"T2"}}
    T2 -. "missing connection" .-> X(("No CN"))
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
    style X fill:#fdd,stroke:#c00
```


# Proposal

Require exactly two terminals and a ConnectivityNode connection for each terminal of every
ACLineSegment in an exchanged network. Reject a line with a missing terminal just as clearly as a line whose
terminal has no node. Software should not need to fabricate a bus or an external grid to make an incomplete
line usable.

Please provide validation examples for both cases: a second terminal that has no ConnectivityNode, and an
ACLineSegment with only one terminal. Show that both are rejected. 

```mermaid
flowchart LR
    N1(("CN1")) --> T1{{"T1"}}
    T1 --> L["ACLineSegment"]
    L --> T2{{"T2"}}
    T2 --> N2(("CN2"))
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```


## CGMES objects

- `ACLineSegment`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/ac_line_segment.py#L14),
  [CGMES 2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/ac_line_segment.py#L14).
- `ConductingEquipment.Terminals`: [CGMES
  3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/conducting_equipment.py#L19), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/conducting_equipment.py#L17).
- `Terminal.ConnectivityNode`: [CGMES 3
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L20), [CGMES 2.4.15
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L20).