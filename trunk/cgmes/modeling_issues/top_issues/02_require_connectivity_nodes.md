# Forbid using TopologicalNodes for network definitions

## The issue

If we allow the ConnectivityNode / TopologicalNode ambiguity, we create a legal vacuum that 
the parsers need to reconstruct. This also leads to incorrect or conflicting topology indications.
It also fosters the trust in the emitters topology processing which may be incorrect.

Allowing both types of nodes to coexist to find where equipment connects, 
software may need to follow either a ConnectivityNode or a TopologicalNode. 
Different conversion paths can prefer different ones. 
The same equipment can then be attached differently depending on which
reference is present or which import path is used.

Hence, making CGMES failure prone by design.

```mermaid
flowchart LR
    E["Equipment"] --> T1{{"T1"}}
    T1 --> CN1(("CN1"))
    T1 --> P["TopologicalNode"]
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```
## CGMES objects

- `Terminal.ConnectivityNode`,
  `Terminal.TopologicalNode`: [CGMES 3 Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L20),
  [CGMES 2.4.15 Terminal](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L20).
- `ConnectivityNode.TopologicalNode`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L23),
  [CGMES 2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/connectivity_node.py#L23).
- `TopologicalNode.ConnectivityNodes`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/topological_node.py#L30).

# Proposal

Connections must only follow a single graph path.

The connection should have one clear representation: every network terminal connects to a ConnectivityNode. 
Software should not need to choose between a physical node and a calculated node to discover the network connections.

Require ConnectivityNode references for all network connections. 
TopologicalNodes should be completely disregarded and never be host to any vital information 
for the topological composition of the network. Topological nodes belong in the SV, or other results' files.
Make the use of TopologicalNode illegal for anything other than (power flow) results. 


```mermaid
flowchart LR
    E["Equipment"] --> T1{{"T1"}}
    T1 --> CN1(("CN1"))
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```

At the power flow results for instance, we add the association of who is who:

```mermaid
flowchart LR
    E["TopologicalNode"] --> T1{{"T1"}} --> CN1(("CN1"))
    KEY["Circle: CN = ConnectivityNode<br/>Hexagon: T = Terminal"]
```
