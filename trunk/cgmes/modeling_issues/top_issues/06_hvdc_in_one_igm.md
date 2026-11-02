# Keep an HVDC connection in one IGM

## The issue

An HVDC link is one physical connection between AC networks. Splitting its DC line and converters across
separate IGMs can leave each model with only part of the link. A consumer then has to find and join the
missing pieces.

Keep the complete HVDC connection in one IGM, including both converters, their AC terminals, and the DC
network between them.

```mermaid
flowchart LR
    subgraph IGM1["IGM 1"]
        A["AC network A"] --- C1["Converter 1"]
        C1 --- DCT1{{"DCT1"}}
        DCT1 --- L["DCLineSegment"]
    end
    subgraph IGM2["IGM 2"]
        DCT2{{"DCT2"}} --- C2["Converter 2"]
        C2 --- B["AC network B"]
    end
    L -. "connection split across IGMs" .- DCT2
    KEY["Hexagon: DCT = DC terminal"]
```
## CGMES objects

- `DCLineSegment`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/dc_line_segment.py#L11), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/dc_line_segment.py#L11).
- `ACDCConverter.DCTerminals`, `ACDCConverter.PccTerminal`: [CGMES
  3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converter.py#L25), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converter.py#L26).
- `ACDCConverterDCTerminal.DCConductingEquipment`: [CGMES
  3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_converterdc_terminal.py#L14), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_converterdc_terminal.py#L15).
- `FullModel.DependentOn`: [CGMES 3](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/full_model.py#L32), [CGMES
  2.4.15](../../../../src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/full_model.py#L32).

# Proposal

Please require the complete HVDC connection to be present in one IGM. Publish an example showing both AC
endpoints, both converters, and every DC connection in that model. A model with only one end should fail
validation.

```mermaid
flowchart LR
    subgraph IGM["One IGM"]
        A["AC network A"] --- C1["Converter 1"]
        C1 --- DCT1{{"DCT1"}}
        DCT1 --- L["DCLineSegment"]
        L --- DCT2{{"DCT2"}}
        DCT2 --- C2["Converter 2"]
        C2 --- B["AC network B"]
    end
    KEY["Hexagon: DCT = DC terminal"]
```
