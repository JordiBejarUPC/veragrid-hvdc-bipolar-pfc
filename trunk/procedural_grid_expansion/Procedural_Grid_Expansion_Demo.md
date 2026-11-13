# Procedural Grid Expansion – Pareto demo (GB 99-bus)

Grid: `Grids_and_profiles/grids/pypsa-eur-great-britain-99-bus.veragrid`
(winter weekday snapshot, all 380 kV; GB4 = Northern Ireland, GB5 = mainland GB)

## Story
- **Offshore wind landing:** the Humber is where much of the UK's North Sea offshore wind comes ashore. Dogger Bank
  lands at Creyke Beck and Hornsea at Killingholme.
- **Industrial demand:** the Humber is the UK's largest industrial cluster. It plans to cut its emissions with
  hydrogen production around Saltend.
- **Scenario:** 2.5 GW of new offshore wind and a 600 MW electrolysis/industrial load. None of these sites is
  connected to the transmission grid yet.
- **Planner's question:** which existing substations to connect to, how many new lines to build, and how to trade
  investment cost (CAPEX) against network losses.
- **Answer:** Procedural grid expansion gives a Pareto set of connection alternatives.

## 1. Open the map
*File > Open* the grid, then select **Map diagram** in the **Diagrams** panel.

## 2. Add three substations (Humber / East Yorkshire)
For each row: drag **Substation** from the library onto the map near the Humber. In the *Substation designer*,
set the name and the exact lat/lon, and add **one 380 kV voltage level**. Then right-click the new substation >
**Generator** or **Load**, pick its bus, and set P/Q in the property editor.

| Substation | Lat, Lon | Device | P / Q |
|---|---|---|---|
| Creyke Beck (Dogger Bank landing) | 53.82, -0.43 | Generator (offshore wind) | 1200 MW / 0 MVAr |
| Killingholme (Hornsea landing) | 53.65, -0.25 | Generator (offshore wind) | 1300 MW / 0 MVAr |
| Saltend (Humber hydrogen / industrial hub) | 53.74, -0.24 | Load | 600 MW / 120 MVAr |

## 3. Generate the Pareto set
1. On the map, select the 3 new substations (Ctrl+click).
2. *Model > Procedural grid expansion*. The dialog is non-modal, so it stays open next to the main window.
3. Method: **Pareto**.
4. Top-N closest: **5** > **Compute candidates**.
5. Click **Generate** (about 1 min: 5 candidate subsets × 2 random seeds, one AC power flow each).

## 4. Explore the Pareto set
- The dialog plots **CAPEX (M€)** vs **losses (MW)**. Orange points are the Pareto front, grey points are dominated.
  Hover a point for its CAPEX, losses, max loading, new km and number of candidates connected.
- **Click a point**:
  - its lines and substations are added to the grid and drawn on the **Map diagram**;
  - its schematic, *Procedural Pareto alternative k*, is added to the **Diagrams** panel. The map stays on screen,
    so you can click point after point and compare them on the map.
- To see the schematic, select it in the Diagrams panel.
- Click another point: the previous alternative (map elements and schematic) is replaced.
- **Accept** keeps the alternative on screen and offers to register it as an investment group, with each branch's
  CAPEX filled in. **Close** the dialog to discard it; the grid goes back to its original state.

### Notes for the presenter
- CAPEX grows with length and rating: line = km × (1 M€/km + 0.0005 M€/km/MVA × rating). For example, a 2000 MVA
  line costs 2 M€/km.
- Cheaper alternatives connect fewer candidates and run hotter (up to ~160 % max loading). More expensive ones
  spread the 2.5 GW of offshore wind over more connections and cut losses.
