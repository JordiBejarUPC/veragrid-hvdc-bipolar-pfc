# Remove the boundary set

## The issue

The boundary set is a separate collection of objects that other models depend on. A model may not be usable
until the matching boundary data has been found and joined to it. This adds files, references, and failure
cases to every exchange.

Exchange a complete network model without a separate boundary set. Keep connection nodes and network equipment
together in the model that uses them.

```mermaid
flowchart LR
    M["IGM"] -->|depends on| B["Boundary set"]
    M --> J["Join objects before use"]
    B --> J
```
## CGMES objects

- `FullModel.DependentOn`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L32), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L32).
- `BoundaryPoint.ConnectivityNode`: [CGMES 3 BoundaryPoint](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/boundary_point.py#L25).
- `ConnectivityNode.BoundaryPoint`: [CGMES 3
  ConnectivityNode](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/connectivity_node.py#L21).
- `Terminal.ConnectivityNode`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L20), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L20).

# Proposal

Please remove the separate boundary set and its dependency requirement. Define how complete network models
identify connections at area borders without boundary files or boundary-only objects. Publish a complete
example that can be loaded and checked on its own.

```mermaid
flowchart LR
    M["Complete network model"] --> CN1(("CN1"))
    CN1 --- E["Network equipment"]
    M --> R["Use directly; no boundary set"]
    KEY["Circle = ConnectivityNode"]
```
