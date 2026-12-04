# Esquema de red del T4 RMS CSC Simple

Este esquema describe el modelo `T4_RMS_CSC_Simple_mdlWIP.pfd`. Los datos se extrajeron con PowerFactory 2024 en VM100, en el trabajo `803cec4cfd8646ecbd1ba0b77b65656f`. La copia temporal del proyecto se borró al terminar.

Las potencias son totales trifásicos de un flujo de carga equilibrado (`iopt_net` = 0). El `Study Case` guarda el modo desequilibrado (`iopt_net` = 1). En ese modo, `m:P` devuelve la potencia por fase y `m:Psum` el total.

El proyecto tiene una red, `Grid`, a 60 Hz. La planta está en la carpeta `FSC_CSC_RMS` de esa red. PowerFactory divide la red en tres zonas aisladas:

- La red AC, con la `AC Voltage Source` como referencia.
- El bus de continua, con el `PWM Converter` como referencia de 0 Hz.
- Los nudos aislados del chopper.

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
        │      ═══════════ BUS3 (120 kV) ════════════    │
        │                 │          │          │        │
        │                 │    Line(5) 0 km  Line(3)     │
        │                 │          │        50 km      │
        │                 │    ═══ Fault ═══    │        │
        │                 │    (120 kV)         │        │
        │                 │                ═══════════ BUS1 (120 kV) ═══
        │                 │                                 │
     LoadTx1        2-Winding Transformer           Breaker/Switch (cerrado)
     50 MVA         50 MVA                                  │
     120/25 Dyn1    120/25 Dyn1                   ═══ POI (120 kV) ═══          ┐
        │                 │                                 │                   │
  ═══ BUS7 (25 kV)  ═══ BUS5 (25 kV)                  WPTx 75 MVA               │
        │                 │                           120/66 kV YNd1            │
      Load1         General Load                            │                   │
  30 MW + 15 Mvar   30 MW + 15 Mvar             ═══ CollectorGrid (66 kV) ═══   │
                                                            │                   │
                                                   Line(6) 1 km (cable)         │
                                                            │                   │
                                                   ═══ MV (66 kV) ═══           │
                                                            │                   │
                                                     WTTx 75 MVA                │ carpeta
                                                     66/0,575 kV Dyn11          │ FSC_CSC_RMS
                                                            │                   │
                                  ═══════════════ LV (0,575 kV) ═══════════     │
                                     │            │              │              │
                                  Filter1      Filter2     Series Reactor       │
                                                           (choke 0,0025 +      │
                                                            j0,15 pu)           │
                                                                 │              │
                                                 ═══ SeriesReactor (0,575 kV) ═══
                                                                 │  AC          │
                                                        PWM Converter (ElmVsc)  │
                                                        75 MVA, 0,575 kV AC     │
                                                        1,15 kV DC              ┘
```

Lado de continua del `PWM Converter`:

```
                   PWM Converter (ElmVsc), lado DC
                       │ polo +               │ polo −
           ════════ DC+ ════════        ════════ DC- ════════
             │      │       │             │      │       │
             │      │       └──── Cdc ────┘      │       │
             │      └──── DC Current Source ─────┘       │
             │            (58,7 kA de DC- a DC+)         │
         DCp Valve                                   DCn Valve
        (bloqueada)                                 (bloqueada)
             │                                           │
      ChopperTerminal ─ Chopper_pos ─ Chopper_Bus ─ Chopper_neg ─ ChopperTerminal(1)
```

## Conexiones

| Barra | Elementos conectados |
|---|---|
| BUS2 | AC Voltage Source, Line, Line(2), Line(4) |
| BUS4 | Line, Line(1), LoadTx1 (AT) |
| BUS3 | Line(1), Line(2), Line(3), Line(5), 2-Winding Transformer (AT) |
| BUS1 | Line(3), Line(4), Breaker/Switch |
| Fault | Line(5) |
| BUS5 | 2-Winding Transformer (BT), General Load |
| BUS7 | LoadTx1 (BT), Load1 |
| POI | Breaker/Switch, WPTx (AT) |
| CollectorGrid | WPTx (BT), Line(6) |
| MV | Line(6), WTTx (AT) |
| LV | WTTx (BT), Series Reactor, Filter1, Filter2 |
| SeriesReactor | Series Reactor, PWM Converter (AC) |
| DC+ | PWM Converter (polo +), Cdc, DC Current Source (bus2), DCp Valve |
| DC- | PWM Converter (polo −), Cdc, DC Current Source (bus1), DCn Valve |
| ChopperTerminal | DCp Valve, Chopper_pos |
| ChopperTerminal(1) | DCn Valve, Chopper_neg |
| Chopper_Bus | Chopper_pos, Chopper_neg |

## Barras

Los resultados son del flujo de carga equilibrado.

| Barra | Un (kV) | U (pu) | Ángulo (°) |
|---|---|---|---|
| BUS2 | 120 | 1,0000 | 0,00 |
| BUS1 | 120 | 1,0018 | 4,47 |
| BUS3 | 120 | 0,9711 | 0,31 |
| BUS4 | 120 | 0,9638 | -1,13 |
| Fault | 120 | 0,9711 | 0,31 |
| BUS5 | 25 | 0,9113 | -35,75 |
| BUS7 | 25 | 0,9033 | -37,30 |
| POI | 120 | 1,0018 | 4,47 |
| CollectorGrid | 66 | 1,0102 | -19,45 |
| MV | 66 | 1,0121 | -19,33 |
| LV | 0,575 | 1,0119 | 13,18 |
| SeriesReactor | 0,575 | 1,0064 | 20,80 |
| DC+ / DC- | 0,575 por polo | ±1,0 | — (1,15 kV entre polos) |
| Barras del chopper | 0,575 | 0 | aisladas |

## Ramas

### Líneas

| Línea | Desde | Hasta | Longitud | Tipo | Carga (%) |
|---|---|---|---|---|---|
| `Line` | BUS2 | BUS4 | 50 km | TransmissionLine | 33,0 |
| `Line(1)` | BUS4 | BUS3 | 50 km | TransmissionLine | 19,8 |
| `Line(2)` | BUS2 | BUS3 | 75 km | TransmissionLine | 17,6 |
| `Line(3)` | BUS3 | BUS1 | 50 km | TransmissionLine | 60,5 |
| `Line(4)` | BUS2 | BUS1 | 100 km | TransmissionLine | 31,2 |
| `Line(5)` | BUS3 | Fault | 0 km | TransmissionLine | 0 |
| `Line(6)` | CollectorGrid | MV | 1 km | CollectorGrid | 89,1 |

| Tipo | Un (kV) | f (Hz) | R1 (Ω/km) | X1 (Ω/km) | B1 (µS/km) | R0 (Ω/km) | X0 (Ω/km) | In (kA) |
|---|---|---|---|---|---|---|---|---|
| `TransmissionLine` | 120 | 60 | 0,127 | 0,4794 | 3,4788 | 0,3125 | 1,6621 | 0,361 |
| `CollectorGrid` | 66 | 50 | 0,1265 | 0,1444 | 2638,9 | 0,1265 | 0,1444 | 0,656 |

### Transformadores

| Transformador | AT | BT | Sn (MVA) | Tensiones (kV) | uk (%) | Pcu (kW) | Grupo | f (Hz) | Carga (%) |
|---|---|---|---|---|---|---|---|---|---|
| `WPTx` | POI | CollectorGrid | 75 | 120/66 | 12,0 | 225 | YNd1 | 50 | 89,1 |
| `WTTx` | MV | LV | 75 | 66/0,575 | 5,0 | 150 | Dyn11 | 50 | 88,8 |
| `LoadTx1` | BUS4 | BUS7 | 50 | 120/25 | 15,78 | 187,5 | Dyn1 | 60 | 74,3 |
| `2-Winding Transformer` | BUS3 | BUS5 | 50 | 120/25 | 15,78 | 187,5 | Dyn1 | 60 | 73,6 |

Ningún transformador tiene pérdidas en el hierro ni corriente de magnetización.

### Reactancias e impedancias serie

| Elemento | Clase | Desde | Hasta | Datos |
|---|---|---|---|---|
| `Series Reactor` | ElmSind | LV | SeriesReactor | 0,575 kV, 75 MVA, uk 15 %, Pcu 187 kW ⇒ R = 0,0025 pu, X = 0,15 pu |
| `Chopper_pos` | ElmSind | ChopperTerminal | Chopper_Bus | 1,15 kV, R = 0,0088 Ω, X = 0 |
| `Chopper_neg` | ElmSind | Chopper_Bus | ChopperTerminal(1) | 1,15 kV, R = 0,0088 Ω, X = 0 |
| `DCp Valve` | ElmValve | DC+ | ChopperTerminal | Bloqueada (`iblock` = 1), Ron = 0 |
| `DCn Valve` | ElmValve | ChopperTerminal(1) | DC- | Bloqueada (`iblock` = 1), Ron = 0 |
| `Breaker/Switch` | ElmCoup | BUS1 | POI | Interruptor cerrado |

## Inyecciones y compensación

| Elemento | Clase | Conexión | Datos | P (MW) | Q (Mvar) |
|---|---|---|---|---|---|
| `AC Voltage Source` | ElmVac | BUS2 | 120 kV, 1,0 pu ∠0°, Z1 = 1 + j9 Ω, Z0 = 3 + j30 Ω, `freq` = 50 Hz | 4,93 | −29,51 |
| `PWM Converter` | ElmVsc | SeriesReactor / DC+ / DC- | 75 MVA, `i_acdc` = 3, Vdc = 1,0 pu, `qsetp` = 0, sin pérdidas | 67,50 | 0,57 |
| `DC Current Source/two terminals` | ElmDcibi | DC- → DC+ | `Inom` = 58,7 kA, `isetp` = 1,0 | 67,50 (al bus DC) | — |
| `Cdc` | ElmScap | DC+ – DC- | 1,15 kV, 75 MVA | 0 | 0 |
| `Load1` | ElmLod | BUS7 | 30 MW + 15 Mvar, `kpu` = `kqu` = 2 | −30,0 | −15,0 |
| `General Load` | ElmLod | BUS5 | 30 MW + 15 Mvar, `kpu` = `kqu` = 2 | −30,0 | −15,0 |
| `Filter1` | ElmShnt | LV | Filtro (`shtype` 3), 3,375 Mvar, fres 2497 Hz | 0 | 3,46 |
| `Filter2` | ElmShnt | LV | Filtro (`shtype` 3), 3,375 Mvar, fres 5028 Hz | 0 | 3,46 |

En las fuentes y el convertidor, el signo positivo indica generación. En las cargas, el signo negativo indica consumo.

La fuente de corriente DC entrega 67,5 MW (0,9 pu de 75 MVA) al bus de continua. El convertidor los pasa a la red AC sin pérdidas. En el POI llegan 66,93 MW con Q = 0, que coincide con `Qpoi_pu` = 0 del WPC. La `AC Voltage Source` solo aporta 4,9 MW y absorbe 29,5 Mvar.

## Modelo dinámico

Las medidas y los PLL de red pertenecen a cada composite:

| Elemento | Clase | Mide en |
|---|---|---|
| `Vdc_p`, `Vdc_n` | StaVmea | DC+ y DC- |
| `Voltage Measurement` | StaVmea | LV |
| `Current Measurement` | StaImea | Cubículo `Cub_3` de SeriesReactor |
| `WPC_Vmeas`, `WPC_Imeas` | StaVmea / StaImea | POI (`Cub_1`) |
| `WPC_PLL` | ElmPhi__pll | POI |
| `LV_PLL` | ElmPhi__pll | LV (solo en `GSC_CSC`) |

Hay cuatro composites en la carpeta `FSC_CSC_RMS`. Solo uno está en servicio:

| Composite | Frame | En servicio |
|---|---|---|
| `GSC_CSC_New` | `FSC_Coupled_Frame` | **Sí** |
| `GSC_CSC_New_EMT` | `FSC_Coupled_Frame` | No |
| `GSC_CSC` | `GSC` (versión antigua, 34 slots) | No |
| `Modelica_test` | `FSC_Coupled_Frame_mdl` | No |

Los slots de `GSC_CSC_New` son:

| Slot | Elemento | Parámetros |
|---|---|---|
| Medidas | `Vdc_p`, `Vdc_n`, `Current Measurement`, `Voltage Measurement`, `WPC_Vmeas`, `WPC_Imeas`, `WPC_PLL` | |
| `Meas` | ElmDsl `Meas` | T_dc 0,0011, T_dq_V 0,004, T_dq_I 0,00016, PLL Kp 50 / Ki 200, Freq 60 Hz |
| `WPC` | ElmDsl `WPC` | Qpoi_pu 0, Kp_Q 0,5, Ki_Q 5, Avg_Init 0, Tlength 0,01667 |
| `Outer_control_loop` | ElmDsl | Kp_Vdc 5, Ki_Vdc 200, Vdc_ref 1, I_max_FRT 1,1, Id_max_FRT 1,0, Iq_lim 1,0, FRT_On 0,125 / FRT_Off 0,075 |
| `Innter_control_loop` | ElmDsl | Kp 5, Ki 10, Rchoke 0,0025 pu, Lchoke 0,15 pu |
| `Idc_Ctrl` | ElmDsl | Power 1,0 pu ⇒ Idc = Power / Vdc |
| `Chopper_Ctrl` | ElmDsl | Activa con Vdc > 1,1 y desactiva con Vdc < 1,025 |
| `Normalize` | ElmDsl | Calcula los índices de modulación `Pmr` y `Pmi` del ElmVsc |
| Red | `PWM Converter`, `DC Current Source/two terminals`, `DCp Valve`, `DCn Valve` | |

## Simulación RMS del `Study Case`

- `ComInc`: RMS trifásico (`iopt_net` = `rst`), de −1 s a 5 s, con paso de 1 ms.
- Eventos: cortocircuito monofásico a tierra en `Fault` a 2 s y despeje a 3 s.
