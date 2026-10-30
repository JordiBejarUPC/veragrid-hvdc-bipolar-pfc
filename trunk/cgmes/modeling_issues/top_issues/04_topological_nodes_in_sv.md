# Put TopologicalNodes in solved-state data

## The issue

A TopologicalNode describes the result of combining network connections after switch states are considered.
Yet in the CGMES 3 object definition, Terminal.TopologicalNode is assigned to the TP profile. This blurs the
line between network input and calculated topology.

```mermaid
flowchart LR
    E["Equipment"] --> T1{{"T1"}}
    T1 --> CN1(("CN1"))
    CN1 --> CALC["Calculate topology"]
    SW["Switch state"] --> CALC
    CALC --> TN["TopologicalNodes"]
    TN -. "currently in" .-> TP["TP profile"]
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```
## CGMES objects

- `Terminal.TopologicalNode`: [CGMES 3
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L28), [CGMES 2.4.15
  Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L28).
- `ConnectivityNode.TopologicalNode`: [CGMES 3
  ConnectivityNode](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L23).
- `SvSwitch.open`: [CGMES 3
  SvSwitch](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_switch.py#L17).

# Proposal

Please clarify which profile should carry calculated TopologicalNodes and how they relate to physical
connections and switch states. Consider treating them as solved-state output. Include an example showing the
input connections, switch states, and resulting topology.

Conversion paths: [bus construction](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1795), [terminal
lookup](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L590).

```mermaid
flowchart LR
    E["Equipment"] --> T1{{"T1"}}
    T1 --> CN1(("CN1"))
    CN1 --> CALC["Calculate topology"]
    SW["Switch state"] --> CALC
    CALC --> TN["TopologicalNodes"]
    TN --> SV["SV profile"]
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```
