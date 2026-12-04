# Inconsistencias entre el modelo estático y el dinámico del T4 RMS CSC Simple

Este análisis compara el flujo de carga de PowerFactory con la inicialización y la simulación RMS del composite activo `GSC_CSC_New`. Usa estas fuentes:

- Flujo de carga equilibrado del trabajo `803cec4cfd8646ecbd1ba0b77b65656f`, descrito en `ESQUEMA_RED.md`.
- Estado tras `ComInc`, en t = −1 s: `04_post_cominc.json`.
- Trayectoria RMS: `05_rms_native.csv.gz`.
- Mensajes de PowerFactory: `07_powerfactory.log`.

## Resumen

El equilibrio al que converge el modelo dinámico coincide con el flujo de carga. Desde t ≈ 1 s, la simulación reproduce los valores del flujo: 67,5 MW en el convertidor, Q ≈ 0 en POI, 1,0119 pu en LV, 1,0018 pu en POI y Vdc = 1,0 pu.

El problema está en la inicialización. Los DSL no arrancan desde el estado del flujo de carga, así que la simulación empieza lejos del equilibrio. Además, el WPC no actúa hasta t = 0. Eso provoca dos transitorios artificiales antes de la falta:

- Uno desde −1 s hasta −0,8 s.
- Otro desde 0 s hasta ≈ 1 s.

| Magnitud | Flujo de carga | Tras `ComInc` (t = −1 s) | t = −0,5 s | t = 1 s |
|---|---|---|---|---|
| P del convertidor (`Series Reactor`, lado SeriesReactor) | 67,50 MW | 26,57 MW | 67,50 MW | 67,50 MW |
| P exportada en POI (`WPTx` AT) | 66,93 MW | 26,45 MW | 66,85 MW | 66,93 MW |
| Q exportada en POI | 0,00 Mvar | 24,87 Mvar | −12,65 Mvar | 0,04 Mvar |
| U LV | 1,0119 pu | 1,0906 pu | 0,9554 pu | 1,0121 pu |
| U POI | 1,0018 pu | 1,0402 pu | 0,9730 pu | 1,0019 pu |
| Ángulo LV | 13,18° | 1,35° | — | — |
| Vdc (DC+) | 1,000 pu | 1,009 pu | 1,000 pu | 1,000 pu |
| Frecuencia medida por el PLL de `Meas` | 1,0 pu | 0,975 pu | 1,000 pu | 1,000 pu |

## 1. Los DSL no se inicializan desde el flujo de carga

PowerFactory avisa al inicializar de que varias salidas y derivadas no están bien inicializadas (`07_powerfactory.log`):

| DSL | Mensaje |
|---|---|
| `Meas` | Derivadas de x5, x6 y x7 a 0 en la inicialización, pero de 253, −694 y −5546 en la primera evaluación. `Id_out`, `Vd_out` y `Vlv_out` valen 1,0 al inicializar y 0 en la primera evaluación. `cos_out` y `sin_out` también cambian. |
| `Normalize` | `Pmr` vale 1,0 al inicializar y 0,333 en la primera evaluación |
| `WPC` | `dUref` vale 0 al inicializar y −0,17 en la primera evaluación |
| `Innter_control_loop` | Derivada de x2 de −6,28. `ui` vale 0 → 0,228 y `ur` 0,5 → 0,974 |
| `Outer_control_loop` | Derivadas de x de −200 y de x1 de 1,0. `Iq_ref_out` vale 0 → 1,0 |

Además, tras inicializar quedan derivadas no nulas en `Innter_control_loop` (x2: 646, x3: −422) y en `Meas` (x3: −380, x5: 237, x6: 206, x7: −460).

Los valores tras `ComInc` lo confirman:

- **Filtros de medida de `Meas`:** x4 a x7 (T_dq_V = 4 ms, T_dq_I = 0,16 ms) no arrancan en su entrada. `Vd_out` sale 0,119 pu cuando la tensión real en LV es ≈ 1,07 pu en d. El controlador interno ve una tensión 10 veces menor que la real.
- **Referencias de corriente:** `Outer_control_loop` arranca con `Id_ref_out` = 0, `Iq_ref` = 1,0 e `Iq_ref_out` = 0,458, que está saturado. En régimen, las corrientes que reproducen el flujo de carga son `Id` ≈ −0,887 pu (eje activo) e `Iq` ≈ −0,111 pu. La referencia activa empieza en cero en vez de en 0,89 pu.
- **PLL:** arranca con `fmeas` = 0,975 pu y un ángulo de 0,225 rad. En la red, el ángulo de LV tras `ComInc` es 1,35°. En el flujo de carga es 13,18°.

Por eso el estado de red que da `ComInc` ya no es el del flujo. El ElmVsc obtiene `Pmr` y `Pmi` de `Normalize`, que depende de esas referencias. Como resultado, el convertidor arranca dando 26,6 MW en lugar de 67,5 MW.

## 2. El limitador de corriente satura en la inicialización

El límite de la corriente en el eje q se calcula como √(I_max² − Id_lim²) = √(1,1² − 1,0²) = 0,458 pu. Usa el límite `Id_lim` = 1,0 y no la corriente `Id_ref` real, que vale 0 al inicializar. Con eso, `Iq_ref` = 1,0 queda recortado a 0,458. PowerFactory registra en t = −1 s la transición `lim(yi11, y_min1, y_max1)` de `LIN` a `MAX` en `Outer_control_loop`.

`Innter_control_loop` también satura en ese instante (`lim_const(yo1, -2., 2.)`: de `LIN` a `MAX` y de vuelta a `LIN`).

Un limitador saturado en la inicialización indica que el punto inicial no es un equilibrio del modelo.

## 3. El WPC arranca con medidas nulas y no actúa hasta t = 0

- `WPC` tiene `Avg_Init` = 0. Desde −1 s hasta 0 s, su medida de tensión en POI vale 5e-5 pu, y P y Q medidas valen 0. La consigna `dUref` queda fija en −0,17 pu.
- Con esa consigna, de −0,8 s a 0 s la planta se asienta en un equilibrio distinto del flujo de carga: Q en POI de −12,6 Mvar y U LV de 0,956 pu.
- En t = 0, `dUref` salta a 0. Entre 0,017 y 0,02 s, que coincide con `Tlength` = 0,01667 s, el WPC empieza a medir: U POI = 1,011 pu. Hay un segundo transitorio, con P exportada en POI de hasta 75,2 MW y Q exportada de hasta 15,1 Mvar. El sistema vuelve al punto del flujo de carga en ≈ 1 s, con `dUref` ≈ −0,044.
- El reloj interno del WPC empieza en t = 0, no en `tstart` = −1 s.

La consigna de régimen (`dUref` ≈ −0,044) tampoco coincide con la inicial (−0,17) ni con la que da la primera evaluación.

## 4. Consignas que el modelo dinámico toma de parámetros y no del flujo de carga

| Magnitud | Estático | Dinámico | Estado |
|---|---|---|---|
| Potencia DC | `ElmDcibi.isetp` = 1,0 sobre `Inom` = 58,7 kA ⇒ 67,5 MW | `Idc_Ctrl.Power` = 1,0 ⇒ Idc = 1/Vdc | Coinciden, pero el DSL no lee el flujo. Si cambia el despacho del estático, el DSL no lo sigue. |
| Vdc | `usetpdc` = 1,0 pu (1,15 kV) | `Vdc_ref` = 1,0 | Coinciden |
| Q en POI | 0 Mvar (resultado del flujo) | `Qpoi_pu` = 0 | Coinciden |
| Impedancia de choke | `Series Reactor`: uk 15 %, Pcu 187 kW ⇒ 0,0025 + j0,15 pu | `Rchoke_pu` = 0,0025, `Lchoke_pu` = 0,15 | Coinciden |
| Pérdidas del convertidor | `Pnold`, `resLossFactor`, `swtLossFactor`, `Pcu` y `uk` a 0 | El DSL no modela pérdidas | Coinciden y no se cuentan dos veces |

La potencia de 67,5 MW es 1,0 pu en la base DC (58,7 kA × 1,15 kV) y 0,9 pu en la base AC de 75 MVA. Conviene tenerlo en cuenta al comparar señales en pu.

## 5. Frecuencias nominales mezcladas

| Elemento | Frecuencia |
|---|---|
| Red `Grid` (`frnom`) y RMS (`m:fehz`) | 60 Hz |
| Tipos `TransmissionLine`, `LoadTx` | 60 Hz |
| Tipos `WPTx`, `WTTx`, `CollectorGrid` | 50 Hz |
| `AC Voltage Source` (`freq`) | 50 Hz |
| `Meas` (`Freq`) y PLL (ω = 376,99 rad/s) | 60 Hz |

La planta tiene sus tipos definidos a 50 Hz dentro de una red de 60 Hz. No he comprobado cómo convierte PowerFactory la susceptancia del cable colector (B = 2638,9 µS/km) y las reactancias en ese caso. En el flujo de carga, `Line(6)` genera ≈ 11,6 Mvar, que coincide con B·U² sin corregir la frecuencia. Si ambos modelos usan el mismo valor, no hay incoherencia entre estático y dinámico. Sí es un dato a revisar.

## 6. Otros puntos

- **Composites duplicados.** `GSC_CSC_New` y `GSC_CSC_New_EMT` (fuera de servicio) usan el mismo frame y apuntan a los mismos elementos de red (`PWM Converter`, `DC Current Source`, válvulas y medidas). En la versión EMT, `Innter_control_loop` tiene Kp = 1 y Ki = 0. Si se pone en servicio la versión equivocada, el comportamiento cambia sin que cambie la red.
- **Valores de Vdc tras `ComInc`.** Vdc vale 1,009 pu, en lugar del 1,0 pu del flujo. Es coherente con el desequilibrio inicial de potencia entre DC (67,5 MW) y AC (26,6 MW).
- **Chopper.** En el flujo de carga, las válvulas están bloqueadas y sin corriente. En la inicialización, `Chopper_Ctrl` tiene las puertas a −0,5, también bloqueadas. Es coherente. Durante la falta, Vdc llega a ≈ 1,10 pu, justo en el umbral de activación.
- **Modo del flujo de carga.** El `Study Case` usa el flujo desequilibrado (`iopt_net` = 1) y el RMS trifásico (`rst`). Es coherente, pero hay que tener en cuenta que `m:P` es por fase y `m:Psum` es el total.

## Correcciones propuestas

1. Inicializar las referencias de `Outer_control_loop` y los estados de `Innter_control_loop` desde las corrientes del flujo de carga: `Id` ≈ −0,887 pu e `Iq` ≈ −0,111 pu en la convención del modelo.
2. Inicializar los filtros de `Meas` (x4–x7) y el PLL con la tensión y la corriente medidas: `inc(x) = entrada`.
3. Calcular el límite de q con la corriente d de referencia, no con `Id_lim`. Si no, comprobar que el limitador no esté saturado al inicializar.
4. En el WPC, inicializar las medias móviles con la U, P y Q de POI del flujo de carga (`Avg_Init`), y `dUref` con su valor de equilibrio. Hacer que su reloj empiece en `tstart`.
5. Derivar `Idc_Ctrl.Power` de la consigna del estático (`ElmDcibi.isetp`) para que ambos sigan el mismo despacho.
6. Unificar las frecuencias nominales de los tipos de la planta y de la `AC Voltage Source` con la de la red, que es de 60 Hz.
