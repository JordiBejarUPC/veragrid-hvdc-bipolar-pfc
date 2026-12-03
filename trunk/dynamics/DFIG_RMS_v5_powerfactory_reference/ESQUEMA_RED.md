# Esquema de red del DFIG RMS v5

Este esquema describe el modelo `DFIG_RMS_v5_Export.pfd`. Los datos se extrajeron con PowerFactory 2024 en VM100, en el trabajo `a3a50bb8efd24467b2bb124a3e892bf3`. La copia temporal del proyecto se borró al terminar. Las potencias del flujo de carga son totales trifásicos. Proceden de la ejecución equilibrada de `02_power_flow.json`.

El proyecto tiene dos redes. `Grid` es el sistema de transmisión a 120 kV con dos cargas a 25 kV. `DFIG` contiene la planta eólica, su red colectora y el modelo compuesto de control `RMS`.

## Diagrama unifilar

```
                     AC Voltage Source (ElmVac, referencia)
                     1,0 pu ∠0°, Z1 = 1 + j9 Ω
                                  │
          ═══════════════════ BUS2 (120 kV) ════════════════════
               │                  │                      │
          Line 50 km        Line(2) 75 km          Line(4) 100 km
               │                  │                      │
     ═══ BUS4 (120 kV) ═══        │                      │
        │             │           │                      │
        │       Line(1) 50 km     │                      │
        │             │           │                      │
        │      ═══════════ BUS3 (120 kV) ═══════         │
        │                 │                 │            │
        │                 │           Line(3) 50 km      │
        │                 │                 │            │
        │                 │         ═══════════ BUS1 (120 kV) ═══
        │                 │                        │
     LoadTx1        2-Winding Transformer    Breaker/Switch (cerrado)
     50 MVA         50 MVA                         │
     120/25 Dyn1    120/25 Dyn1          ═══ POI (120 kV) ═══          ┐
        │                 │                        │                   │
  ═══ BUS7 (25 kV)  ═══ BUS5 (25 kV)        WPTx 75 MVA                │
        │                 │                 120/66 kV YNd1             │
      Load1         General Load                   │                   │
  30 MW + 15 Mvar   30 MW + 15 Mvar     ═══ CollectorGrid (66 kV) ═══  │
                                                   │                   │
                                          Line(6) 1 km (cable)         │
                                                   │                   │
                                         ═══ MV (66 kV) ═══            │ red
                                                   │                   │ "DFIG"
                                            WTTx 75 MVA                │
                                            66/0,575 kV Dyn11          │
                                                   │                   │
                              ═════════════ LV (0,575 kV) ═════════    │
                                │            │             │           │
                             Filter1      Filter2    Series Reactor    │
                                                       (Z ≈ 0)         │
                                                           │           │
                         ═══ SeriesReactor (0,575 kV) ═══  ◄ V_Grid,   │
                                │                 │          I_GSC,    │
                              choke             stator       I_Stator  │
                                │                 │                    │
                   ═══ DFIG_GSC_Bus ═══  ═══ DFIG_Stator__Bus ═══      │
                                │                 │    ◄ V_stator      │
                          GSC (ElmGenstat)  Stator (ElmGenstat)        │
                          10 MW             20 MW                      ┘
```

Las cinco líneas de 120 kV forman una malla entre BUS2, BUS4, BUS3 y BUS1:

| Línea | Desde | Hasta | Longitud |
|---|---|---|---|
| `Line` | BUS2 | BUS4 | 50 km |
| `Line(1)` | BUS4 | BUS3 | 50 km |
| `Line(2)` | BUS2 | BUS3 | 75 km |
| `Line(3)` | BUS3 | BUS1 | 50 km |
| `Line(4)` | BUS2 | BUS1 | 100 km |

La planta se conecta a la malla en BUS1, a través del interruptor `Breaker/Switch` y del nudo POI.

## Barras

| Barra | Red | Un (kV) | U (pu) | Ángulo (°) |
|---|---|---|---|---|
| BUS2 | Grid | 120 | 1,0000 | 0,00 |
| BUS4 | Grid | 120 | 0,9679 | -2,00 |
| BUS3 | Grid | 120 | 0,9794 | -1,47 |
| BUS1 | Grid | 120 | 1,0169 | 0,57 |
| BUS5 | Grid | 25 | 0,9202 | -37,43 |
| BUS7 | Grid | 25 | 0,9078 | -38,11 |
| POI | DFIG | 120 | 1,0169 | 0,57 |
| CollectorGrid | DFIG | 66 | 1,0455 | -26,89 |
| MV | DFIG | 66 | 1,0467 | -26,86 |
| LV | DFIG | 0,575 | 1,0515 | 4,17 |
| SeriesReactor | DFIG | 0,575 | 1,0515 | 4,17 |
| DFIG_GSC_Bus | DFIG | 0,575 | 1,0515 | 5,11 |
| DFIG_Stator__Bus | DFIG | 0,575 | 1,0534 | 6,23 |

Los grupos horarios de los transformadores (YNd1 y Dyn11 en la planta, Dyn1 en las cargas) explican los saltos de unos 30° en los ángulos.

## Ramas

### Líneas

Las líneas de 120 kV usan el tipo `TransmissionLine`. El cable colector usa el tipo `CollectorGrid`.

| Tipo | Un (kV) | R1 (Ω/km) | X1 (Ω/km) | B1 (µS/km) | R0 (Ω/km) | X0 (Ω/km) | In (kA) |
|---|---|---|---|---|---|---|---|
| `TransmissionLine` | 120 | 0,127 | 0,4794 | 3,4788 | 0,3125 | 1,6621 | 0,361 |
| `CollectorGrid` | 66 | 0,1265 | 0,1444 | 2638,9 | 0,1265 | 0,1444 | 0,656 |

### Transformadores

| Transformador | AT | BT | Sn (MVA) | Tensiones (kV) | uk (%) | Pcu (kW) | Grupo |
|---|---|---|---|---|---|---|---|
| `WPTx` | POI | CollectorGrid | 75 | 120/66 | 12,0 | 225 | YNd1 |
| `WTTx` | MV | LV | 75 | 66/0,575 | 5,0 | 150 | Dyn11 |
| `LoadTx1` | BUS4 | BUS7 | 50 | 120/25 | 15,78 | 187,5 | Dyn1 |
| `2-Winding Transformer` | BUS3 | BUS5 | 50 | 120/25 | 15,78 | 187,5 | Dyn1 |

Ningún transformador tiene pérdidas en el hierro ni corriente de magnetización.

### Reactancias serie (ElmSind, 0,575 kV, 75 MVA)

| Elemento | Desde | Hasta | R (Ω) | X (Ω) |
|---|---|---|---|---|
| `Series Reactor` | LV | SeriesReactor | 1e-9 | 1e-9 |
| `choke` | SeriesReactor | DFIG_GSC_Bus | 5,95e-6 | 5,95e-4 |
| `stator` | SeriesReactor | DFIG_Stator__Bus | 4,56e-5 | 6,58e-4 |

`Series Reactor` tiene impedancia casi nula. Sirve como punto común de medida entre la rama del convertidor y la del estátor.

### Interruptor

`Breaker/Switch` (ElmCoup, interruptor) une BUS1 con POI y está cerrado.

## Inyecciones y compensación

| Elemento | Clase | Barra | Datos | P (MW) | Q (Mvar) |
|---|---|---|---|---|---|
| `AC Voltage Source` | ElmVac | BUS2 | 120 kV, 1,0 pu ∠0°, Z1 = 1 + j9 Ω, Z0 = 3 + j30 Ω | 31,25 | 9,04 |
| `Stator` | ElmGenstat | DFIG_Stator__Bus | Sn 167 MVA, cosφ 0,9, PQ, Q = 0 | 20,0 | 0,0 |
| `GSC` | ElmGenstat | DFIG_GSC_Bus | Sn 167 MVA, cosφ 0,9, PQ, Q = 0 | 10,0 | 0,0 |
| `Load1` | ElmLod | BUS7 | 30 MW + 15 Mvar | -30,0 | -15,0 |
| `General Load` | ElmLod | BUS5 | 30 MW + 15 Mvar | -30,0 | -15,0 |
| `Filter1` | ElmShnt | LV | Filtro (`shtype` 3), 3,375 Mvar, fres 2497 Hz | 0,0 | 3,73 |
| `Filter2` | ElmShnt | LV | Filtro (`shtype` 3), 3,375 Mvar, fres 5028 Hz | 0,0 | 3,73 |

En las fuentes y las fuentes estáticas, el signo positivo indica generación. En las cargas, el signo negativo indica consumo. Los filtros aportan potencia reactiva.

El tipo `Load` de ambas cargas tiene `kpu` = `kqu` = 2. Esa dependencia de la tensión solo se aplica en la simulación dinámica, porque `aP` = `bP` = 0.

El DFIG se representa con dos fuentes estáticas, ambas con `iSimModel` = 2. `Stator` aporta 20 MW, que equivalen a 2/3 de la potencia de la planta. `GSC` aporta los 10 MW restantes, 1/3 del total, a través del convertidor de lado de red.

## Modelo compuesto `RMS` (ElmComp, red DFIG)

El marco `RMS` tiene 22 slots. Los ocupan 4 medidas, 16 modelos DSL y las 2 fuentes estáticas.

| Grupo | Elementos |
|---|---|
| Medidas de tensión (StaVmea) | `V_Grid` en SeriesReactor y `V_stator` en DFIG_Stator__Bus |
| Medidas de corriente (StaImea) | `I_GSC` e `I_Stator`, en los cubículos de SeriesReactor |
| Transformadas αβ→dq | `ab->dq_Vs`, `ab->dq_Vgsc`, `ab->dq_Istator`, `ab->dq_Igsc` (modelo `alphabeta2dqpn`) |
| Sincronización | `PLL_Uq` |
| Control del rotor | `P->Ird_ref`, `Rotor current limiter`, `Rotor current limiter pos`, `Rotor state and internal voltage` |
| Control del convertidor de red (GSC) | `Vdc calc`, `Vdc controller`, `GSC inner-loop and internal voltage` |
| Regulación de tensión en LV | `LV voltage regulator`, `LV voltage regulator secondary` |
| Transformadas dq→αβ | `dq->ab_PLL_stator`, `dq->ab_PLL_GSC` (modelo `dq->ab_PLL`) |
| Fuentes controladas | `Stator`, `GSC` (ElmGenstat) |

El marco define estas señales: `FRT`, `FRT1`, `Igcd_pos_ref`, `Igcq_pos_ref`, `Il_dg;Il_qg`, `Il_ref_ds;Il_ref_qs`, `Ir_ref_ds;Ir_ref_qs`, `Ird_pos_ref`, `Irq_pos_ref`, `Is_dg;Is_qg`, `Pl`, `Pr`, `Vd_ref;Vq_ref`, `Vd_ref;Vq_ref1`, `Vdc` y `Vs_dg;Vs_qg`, entre otras. La extracción no obtuvo qué slots conecta cada señal. Esas conexiones no figuran aquí.

## Simulación RMS del `Study Case`

- `ComInc`: simulación RMS, red `rst`, inicio en -1 s y paso de 1 ms.
- `ComSim`: fin en 10 s.
- El caso ejecuta el flujo de cargas en modo desequilibrado (`iopt_net` = 1). En ese modo, `m:P:bus1` devuelve la potencia por fase. Para los totales hay que usar `m:Psum:bus1`.

| Evento | Clase | Tiempo (s) |
|---|---|---|
| `Short-Circuit Event` | EvtShc | 2,0 |
| `Short-Circuit Event(1)` | EvtShc | 3,0 |
| `LV voltage regulator` | EvtParam | 2,000833 |
| `LV voltage regulator secondary` | EvtParam | 2,000833 |
