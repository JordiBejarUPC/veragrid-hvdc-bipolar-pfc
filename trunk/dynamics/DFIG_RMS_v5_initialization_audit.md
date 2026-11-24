# Auditoría de las condiciones iniciales declaradas del DFIG RMS v5

Comparación de las declaraciones DSL del PFD, las del DGS entregado y las expresiones almacenadas en el bloque simbólico que devuelve el parser de VeraGrid. Se hizo antes del flujo de carga y de la inicialización RMS.

## Resultado

- PFD y DGS coinciden en 111 de las 111 declaraciones DGS instanciadas revisadas. Se compararon en ambas direcciones las listas de inicializadores de los 16 bloques ElmDsl, siguiendo su referencia real al tipo en el PFD.
- VeraGrid conserva una expresión equivalente en `init_eqs` para 95 declaraciones y en `event_dict` para 16. La declaración `inc(w_pu)=1` de `PLL_Uq` corresponde a la variable auxiliar `PLL_Uq__w_pu` en la misma instancia.
- En 7 filas equivalentes en `init_eqs`, la misma variable simbólica tiene otra ecuación candidata con un RHS distinto en otro bloque. Se muestran ambas para que conste el caso de alias compartido.

## Cómo leer la tabla

- **Instancia.** Ruta de FID del DGS. Los identificadores distinguen variables y macros que repiten nombre.
- **PowerFactory.** Texto de `BlkDef.sAddEquat` leído de una importación privada del PFD en VM100. Para las macros se usó la definición privada del bloque contenedor cuando se pudo identificar. Si había varias definiciones homónimas, se exigió que todas respaldaran la declaración.
- **VeraGrid.** Resultado de la construcción directa del bloque compuesto RMS 947, antes de ensamblar o ejecutar el modelo eléctrico. El cruce usa la ruta de instancia y el nombre declarado en `DgsVariableBindings`. Se compararon literales y expresiones constantes, o bien la forma simbólica con los mismos identificadores de variables tras sustituir sus alias.
- **Variable auxiliar.** Para `w_pu`, que aparece en una declaración `inc` pero falta en la interfaz exportada del bloque, se verificó su variable auxiliar registrada por el parser y su entrada en `init_eqs` dentro de PLL_Uq.

### GSC inner-loop and internal voltage

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| GSC inner-loop and internal voltage (`947/949`) | `x` | `inc(x) = 0` | `inc(x) = 0` | `Kp+Ki/s__x` | `init_eqs` · GSC Inner-loop and Internal Voltage · `0.0` | Coincide en init_eqs |
| GSC inner-loop and internal voltage (`947/949`) | `x1` | `inc(x1) = 0` | `inc(x1) = 0` | `Kp+Ki/s__x` | `init_eqs` · GSC Inner-loop and Internal Voltage · `0.0` | Coincide en init_eqs |
| GSC inner-loop and internal voltage (`947/949`) | `x2` | `inc(x2) = 0` | `inc(x2) = 0` | `1/(1+sT)__x` | `init_eqs` · GSC Inner-loop and Internal Voltage · `0.0` | Coincide en init_eqs |
| GSC inner-loop and internal voltage (`947/949`) | `x3` | `inc(x3) = 0` | `inc(x3) = 0` | `1/(1+sT)__x` | `init_eqs` · GSC Inner-loop and Internal Voltage · `0.0` | Coincide en init_eqs |
| GSC inner-loop and internal voltage (`947/949`) | `El_dg0` | `inc(El_dg0) = 1` | `inc(El_dg0) = 1` | `El_dg0` | `init_eqs` · GSC Inner-loop and Internal Voltage · `1.0`<br>`init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs |
| GSC inner-loop and internal voltage (`947/949`) | `El_qg0` | `inc(El_qg0) = 0` | `inc(El_qg0) = 0` | `El_qg0` | `init_eqs` · GSC Inner-loop and Internal Voltage · `0.0`<br>`init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs · comparte variable con otro RHS |

### LV voltage regulator secondary

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| LV voltage regulator secondary / FRT (`947/950/373`) | `FRT` | `inc(FRT) = 0` | `inc(FRT) = 0` | `FRT` | `init_eqs` · Current limiter pos · `0.0`<br>`init_eqs` · FRT · `0.0` | Coincide en init_eqs |
| LV voltage regulator secondary / FRT (`947/950/373`) | `x` | `inc(x) = 0` | `inc(x) = 0` | `FRT__x` | `init_eqs` · FRT · `0.0` | Coincide en init_eqs |

### LV voltage regulator

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| LV voltage regulator / FRT (`947/951/381`) | `FRT` | `inc(FRT) = 0` | `inc(FRT) = 0` | `FRT` | `init_eqs` · FRT · `0.0`<br>`init_eqs` · Rotor current limiter · `0.0` | Coincide en init_eqs |
| LV voltage regulator / FRT (`947/951/381`) | `x` | `inc(x) = 0` | `inc(x) = 0` | `FRT__x` | `init_eqs` · FRT · `0.0` | Coincide en init_eqs |

### P->Ird_ref

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| P->Ird_ref (`947/952`) | `Vs_dg` | `inc(Vs_dg) = 1` | `inc(Vs_dg) = 1` | `dpos` | `init_eqs` · alphabeta2dqpn · `1.0`<br>`init_eqs` · P to Ird_ref · `1.0` | Coincide en init_eqs |
| P->Ird_ref (`947/952`) | `Vs_qg` | `inc(Vs_qg) = 0` | `inc(Vs_qg) = 0` | `qpos` | `init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · P to Ird_ref · `0.0` | Coincide en init_eqs |
| P->Ird_ref (`947/952`) | `o2` | `inc(o2) = 1` | `inc(o2) = 1` | `mag` | `init_eqs` · P to Ird_ref · `1.0` | Coincide en init_eqs |

### PLL_Uq

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| PLL_Uq (`947/953`) | `yi1` | `inc(yi1) = 0` | `inc(yi1) = 0` | `yo` | `init_eqs` · PLL_Uq · `0.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `x` | `inc(x) = 0` | `inc(x) = 0` | `Kp+Ki/s__x` | `init_eqs` · PLL_Uq · `0.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `x1` | `inc(x1) = atan(beta/alpha)` | `inc(x1) = atan(beta/alpha)` | `1/s__x` | `init_eqs` · PLL_Uq · `atan((beta) / ((((heaviside(alpha)) + (heaviside(-(alpha)))) * (alpha)) + (((1.0) - ((heaviside(alpha)) + (heaviside(-(alpha))))) * (1e-06))))` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `x2` | `inc(x2) = 0` | `inc(x2) = 0` | `1/(1+sT)__x` | `init_eqs` · PLL_Uq · `0.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `Fmeas` | `inc(Fmeas) = Freq` | `inc(Fmeas) = Freq` | `Fmeas` | `init_eqs` · PLL_Uq · `PLL_Uq__Freq` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `fmeas` | `inc(fmeas) = 1` | `inc(fmeas) = 1` | `fmeas` | `init_eqs` · PLL_Uq · `1.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `w_pu` | `inc(w_pu) = 1` | `inc(w_pu) = 1` | `PLL_Uq__w_pu` | `init_eqs` · PLL_Uq · `1.0` | Coincide en init_eqs · variable auxiliar |
| PLL_Uq (`947/953`) | `wt` | `inc(wt) = x1` | `inc(wt) = x1` | `yo` | `init_eqs` · PLL_Uq · `1/s__x` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `Uq` | `inc(Uq) = 0` | `inc(Uq) = 0` | `Uq` | `init_eqs` · PLL_Uq · `0.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `deta_Cita` | `inc(deta_Cita) = 0` | `inc(deta_Cita) = 0` | `deta_Cita` | `init_eqs` · PLL_Uq · `0.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `sinwt` | `inc(sinwt) = 0` | `inc(sinwt) = 0` | `sinwt` | `init_eqs` · PLL_Uq · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| PLL_Uq (`947/953`) | `coswt` | `inc(coswt) = 1` | `inc(coswt) = 1` | `coswt` | `init_eqs` · PLL_Uq · `1.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs · comparte variable con otro RHS |

### Rotor current limiter pos

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| Rotor current limiter pos (`947/954`) | `Igcd_ref_out` | `inc(Igcd_ref_out) = -0.14` | `inc(Igcd_ref_out) = -0.14` | `Igcd_ref_out` | `init_eqs` · Current limiter pos · `-(0.14)` | Coincide en init_eqs |
| Rotor current limiter pos (`947/954`) | `Igcq_ref_out` | `inc(Igcq_ref_out) = 0` | `inc(Igcq_ref_out) = 0` | `Igcq_ref_out` | `init_eqs` · Current limiter pos · `0.0` | Coincide en init_eqs |
| Rotor current limiter pos (`947/954`) | `FRT` | `inc(FRT) = 0` | `inc(FRT) = 0` | `FRT` | `init_eqs` · Current limiter pos · `0.0`<br>`init_eqs` · FRT · `0.0` | Coincide en init_eqs |
| Rotor current limiter pos (`947/954`) | `Igcq_pos_ref` | `inc(Igcq_pos_ref) = 0` | `inc(Igcq_pos_ref) = 0` | `Igcq_ref` | `init_eqs` · Current limiter pos · `0.0` | Coincide en init_eqs |

### Rotor current limiter

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| Rotor current limiter (`947/955`) | `FRT` | `inc(FRT) = 0` | `inc(FRT) = 0` | `FRT` | `init_eqs` · FRT · `0.0`<br>`init_eqs` · Rotor current limiter · `0.0` | Coincide en init_eqs |
| Rotor current limiter (`947/955`) | `Ird_ref_out` | `inc(Ird_ref_out) = 0.8` | `inc(Ird_ref_out) = 0.8` | `Ird_ref_out` | `init_eqs` · Rotor current limiter · `0.8` | Coincide en init_eqs |
| Rotor current limiter (`947/955`) | `Ird_pos_ref` | `inc(Ird_pos_ref) = 0.8` | `inc(Ird_pos_ref) = 0.8` | `Ird_ref` | `init_eqs` · Rotor current limiter · `0.8` | Coincide en init_eqs |
| Rotor current limiter (`947/955`) | `Irq_ref_out` | `inc(Irq_ref_out) = -0.35` | `inc(Irq_ref_out) = -0.35` | `Irq_ref_out` | `init_eqs` · Rotor current limiter · `-(0.35)` | Coincide en init_eqs |
| Rotor current limiter (`947/955`) | `Irq_pos_ref` | `inc(Irq_pos_ref) = -0.35` | `inc(Irq_pos_ref) = -0.35` | `Iqref` | `init_eqs` · Rotor current limiter · `-(0.35)` | Coincide en init_eqs |

### Rotor state and internal voltage

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| Rotor state and internal voltage (`947/956`) | `x1` | `inc(x1) = 0` | `inc(x1) = 0` | `Kp+Ki/s__x` | `init_eqs` · Rotor State and Internal Voltage · `0.0` | Coincide en init_eqs |
| Rotor state and internal voltage (`947/956`) | `x2` | `inc(x2) = 0` | `inc(x2) = 0` | `Kp+Ki/s__x` | `init_eqs` · Rotor State and Internal Voltage · `0.0` | Coincide en init_eqs |
| Rotor state and internal voltage (`947/956`) | `x3` | `inc(x3) = 0` | `inc(x3) = 0` | `1/s__x` | `init_eqs` · Rotor State and Internal Voltage · `0.0` | Coincide en init_eqs |
| Rotor state and internal voltage (`947/956`) | `x4` | `inc(x4) = 0` | `inc(x4) = 0` | `1/s__x` | `init_eqs` · Rotor State and Internal Voltage · `0.0` | Coincide en init_eqs |
| Rotor state and internal voltage (`947/956`) | `Ir_dg0` | `inc(Ir_dg0) = 0.8` | `inc(Ir_dg0) = 0.8` | `Ir_dg0` | `init_eqs` · Rotor State and Internal Voltage · `0.8` | Coincide en init_eqs |
| Rotor state and internal voltage (`947/956`) | `Ir_qg0` | `inc(Ir_qg0) = -0.35` | `inc(Ir_qg0) = -0.35` | `Ir_qg0` | `init_eqs` · Rotor State and Internal Voltage · `-(0.35)` | Coincide en init_eqs |

### Vdc calc

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| Vdc calc (`947/957`) | `x` | `inc(x) = 1150` | `inc(x) = 1150` | `1/s__x` | `init_eqs` · Vdc_Calc · `1150.0` | Coincide en init_eqs |
| Vdc calc (`947/957`) | `Vdc0` | `inc(Vdc0) = 1150` | `inc(Vdc0) = 1150` | `Vdc0` | `init_eqs` · Vdc_Calc · `1150.0`<br>`init_eqs` · Vdc Controller · `1150.0` | Coincide en init_eqs |
| Vdc calc (`947/957`) | `Pr` | `inc(Pr) = -2.342e7` | `inc(Pr) = -2.342e7` | `Pr0` | `init_eqs` · Vdc_Calc · `-(23420000.0)` | Coincide en init_eqs |
| Vdc calc (`947/957`) | `Pl` | `inc(Pl) = -2.342e7` | `inc(Pl) = -2.342e7` | `Pl0` | `init_eqs` · Vdc_Calc · `-(23420000.0)` | Coincide en init_eqs |

### Vdc controller

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| Vdc controller (`947/958`) | `x` | `inc(x) = 0` | `inc(x) = 0` | `Kp+Ki/s__x` | `init_eqs` · Vdc Controller · `0.0` | Coincide en init_eqs |
| Vdc controller (`947/958`) | `Vdc` | `inc(Vdc) = 1150` | `inc(Vdc) = 1150` | `Vdc0` | `init_eqs` · Vdc_Calc · `1150.0`<br>`init_eqs` · Vdc Controller · `1150.0` | Coincide en init_eqs |
| Vdc controller (`947/958`) | `Igcd_ref` | `inc(Igcd_ref) = 0.9` | `inc(Igcd_ref) = 0.9` | `Igcd_ref` | `init_eqs` · Vdc Controller · `0.9` | Coincide en init_eqs |

### ab->dq_Igsc

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| ab->dq_Igsc (`947/959`) | `x6` | `inc(x6) = dpos` | `inc(x6) = dpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dpos` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `x7` | `inc(x7) = qpos` | `inc(x7) = qpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qpos` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `x8` | `inc(x8) = dneg` | `inc(x8) = dneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dneg` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `x9` | `inc(x9) = qneg` | `inc(x9) = qneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qneg` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `dpos` | `inc(dpos) = 1` | `inc(dpos) = 1` | `dpos` | `init_eqs` · alphabeta2dqpn · `1.0` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `qpos` | `inc(qpos) = 0` | `inc(qpos) = 0` | `qpos` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `dneg` | `inc(dneg) = 0` | `inc(dneg) = 0` | `dneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `qneg` | `inc(qneg) = 0` | `inc(qneg) = 0` | `qneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `sinphi` | `inc(sinphi) = 0` | `inc(sinphi) = 0` | `sinwt` | `init_eqs` · PLL_Uq · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Igsc (`947/959`) | `cosphi` | `inc(cosphi) = 0` | `inc(cosphi) = 0` | `coswt` | `init_eqs` · PLL_Uq · `1.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs · comparte variable con otro RHS |
| ab->dq_Igsc (`947/959`) | `sinphi2` | `inc(sinphi2) = 0` | `inc(sinphi2) = 0` | `sinphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Igsc (`947/959`) | `cosphi2` | `inc(cosphi2) = 0` | `inc(cosphi2) = 0` | `cosphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Igsc (`947/959`) | `xr_neg` | `inc(xr_neg) = 0` | `inc(xr_neg) = 0` | `xr_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Igsc (`947/959`) | `xi_neg` | `inc(xi_neg) = 0` | `inc(xi_neg) = 0` | `xi_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |

### ab->dq_Istator

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| ab->dq_Istator (`947/960`) | `x6` | `inc(x6) = dpos` | `inc(x6) = dpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dpos` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `x7` | `inc(x7) = qpos` | `inc(x7) = qpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qpos` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `x8` | `inc(x8) = dneg` | `inc(x8) = dneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dneg` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `x9` | `inc(x9) = qneg` | `inc(x9) = qneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qneg` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `dpos` | `inc(dpos) = 1` | `inc(dpos) = 1` | `dpos` | `init_eqs` · alphabeta2dqpn · `1.0` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `qpos` | `inc(qpos) = 0` | `inc(qpos) = 0` | `qpos` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `dneg` | `inc(dneg) = 0` | `inc(dneg) = 0` | `dneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `qneg` | `inc(qneg) = 0` | `inc(qneg) = 0` | `qneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `sinphi` | `inc(sinphi) = 0` | `inc(sinphi) = 0` | `sinwt` | `init_eqs` · PLL_Uq · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Istator (`947/960`) | `cosphi` | `inc(cosphi) = 0` | `inc(cosphi) = 0` | `coswt` | `init_eqs` · PLL_Uq · `1.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs · comparte variable con otro RHS |
| ab->dq_Istator (`947/960`) | `sinphi2` | `inc(sinphi2) = 0` | `inc(sinphi2) = 0` | `sinphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Istator (`947/960`) | `cosphi2` | `inc(cosphi2) = 0` | `inc(cosphi2) = 0` | `cosphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Istator (`947/960`) | `xr_neg` | `inc(xr_neg) = 0` | `inc(xr_neg) = 0` | `xr_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Istator (`947/960`) | `xi_neg` | `inc(xi_neg) = 0` | `inc(xi_neg) = 0` | `xi_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |

### ab->dq_Vgsc

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| ab->dq_Vgsc (`947/961`) | `x6` | `inc(x6) = dpos` | `inc(x6) = dpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dpos` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `x7` | `inc(x7) = qpos` | `inc(x7) = qpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qpos` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `x8` | `inc(x8) = dneg` | `inc(x8) = dneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dneg` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `x9` | `inc(x9) = qneg` | `inc(x9) = qneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qneg` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `dpos` | `inc(dpos) = 1` | `inc(dpos) = 1` | `dpos` | `init_eqs` · alphabeta2dqpn · `1.0` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `qpos` | `inc(qpos) = 0` | `inc(qpos) = 0` | `qpos` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `dneg` | `inc(dneg) = 0` | `inc(dneg) = 0` | `dneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `qneg` | `inc(qneg) = 0` | `inc(qneg) = 0` | `qneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `sinphi` | `inc(sinphi) = 0` | `inc(sinphi) = 0` | `sinwt` | `init_eqs` · PLL_Uq · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vgsc (`947/961`) | `cosphi` | `inc(cosphi) = 0` | `inc(cosphi) = 0` | `coswt` | `init_eqs` · PLL_Uq · `1.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs · comparte variable con otro RHS |
| ab->dq_Vgsc (`947/961`) | `sinphi2` | `inc(sinphi2) = 0` | `inc(sinphi2) = 0` | `sinphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Vgsc (`947/961`) | `cosphi2` | `inc(cosphi2) = 0` | `inc(cosphi2) = 0` | `cosphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Vgsc (`947/961`) | `xr_neg` | `inc(xr_neg) = 0` | `inc(xr_neg) = 0` | `xr_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Vgsc (`947/961`) | `xi_neg` | `inc(xi_neg) = 0` | `inc(xi_neg) = 0` | `xi_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |

### ab->dq_Vs

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| ab->dq_Vs (`947/962`) | `x6` | `inc(x6) = dpos` | `inc(x6) = dpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dpos` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `x7` | `inc(x7) = qpos` | `inc(x7) = qpos` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qpos` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `x8` | `inc(x8) = dneg` | `inc(x8) = dneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `dneg` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `x9` | `inc(x9) = qneg` | `inc(x9) = qneg` | `LPF__x` | `init_eqs` · alphabeta2dqpn · `qneg` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `dpos` | `inc(dpos) = 1` | `inc(dpos) = 1` | `dpos` | `init_eqs` · alphabeta2dqpn · `1.0`<br>`init_eqs` · P to Ird_ref · `1.0` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `qpos` | `inc(qpos) = 0` | `inc(qpos) = 0` | `qpos` | `init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · P to Ird_ref · `0.0` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `dneg` | `inc(dneg) = 0` | `inc(dneg) = 0` | `dneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `qneg` | `inc(qneg) = 0` | `inc(qneg) = 0` | `qneg` | `init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `sinphi` | `inc(sinphi) = 0` | `inc(sinphi) = 0` | `sinwt` | `init_eqs` · PLL_Uq · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs |
| ab->dq_Vs (`947/962`) | `cosphi` | `inc(cosphi) = 0` | `inc(cosphi) = 0` | `coswt` | `init_eqs` · PLL_Uq · `1.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0`<br>`init_eqs` · alphabeta2dqpn · `0.0` | Coincide en init_eqs · comparte variable con otro RHS |
| ab->dq_Vs (`947/962`) | `sinphi2` | `inc(sinphi2) = 0` | `inc(sinphi2) = 0` | `sinphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Vs (`947/962`) | `cosphi2` | `inc(cosphi2) = 0` | `inc(cosphi2) = 0` | `cosphi2` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Vs (`947/962`) | `xr_neg` | `inc(xr_neg) = 0` | `inc(xr_neg) = 0` | `xr_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |
| ab->dq_Vs (`947/962`) | `xi_neg` | `inc(xi_neg) = 0` | `inc(xi_neg) = 0` | `xi_neg` | `event_dict` · alphabeta2dqpn · `0.0` | Coincide en event_dict |

### dq->ab_PLL_GSC

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| dq->ab_PLL_GSC (`947/963`) | `ur_RSC` | `inc(ur_RSC) = 1` | `inc(ur_RSC) = 1` | `ur_Out` | `init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs |
| dq->ab_PLL_GSC (`947/963`) | `ui_RSC` | `inc(ui_RSC) = 0` | `inc(ui_RSC) = 0` | `ui_Out` | `init_eqs` · dq->ab_PLL · `0.0` | Coincide en init_eqs |
| dq->ab_PLL_GSC (`947/963`) | `Vd_ref` | `inc(Vd_ref) = 1` | `inc(Vd_ref) = 1` | `El_dg0` | `init_eqs` · GSC Inner-loop and Internal Voltage · `1.0`<br>`init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs |
| dq->ab_PLL_GSC (`947/963`) | `Vq_ref` | `inc(Vq_ref) = 1` | `inc(Vq_ref) = 1` | `El_qg0` | `init_eqs` · GSC Inner-loop and Internal Voltage · `0.0`<br>`init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs · comparte variable con otro RHS |

### dq->ab_PLL_stator

| Instancia | v_power_factory | Inicial DSL en PFD | Inicial exportada en DGS | v_veragrid | Inicial guardada en VeraGrid | Comprobación |
|---|---|---|---|---|---|---|
| dq->ab_PLL_stator (`947/964`) | `ur_RSC` | `inc(ur_RSC) = 1` | `inc(ur_RSC) = 1` | `ur_Out` | `init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs |
| dq->ab_PLL_stator (`947/964`) | `ui_RSC` | `inc(ui_RSC) = 0` | `inc(ui_RSC) = 0` | `ui_Out` | `init_eqs` · dq->ab_PLL · `0.0` | Coincide en init_eqs |
| dq->ab_PLL_stator (`947/964`) | `Vd_ref` | `inc(Vd_ref) = 1` | `inc(Vd_ref) = 1` | `Es_dg0` | `init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs |
| dq->ab_PLL_stator (`947/964`) | `Vq_ref` | `inc(Vq_ref) = 1` | `inc(Vq_ref) = 1` | `Es_qg0` | `init_eqs` · dq->ab_PLL · `1.0` | Coincide en init_eqs |

## Valores efectivos en PowerFactory tras ComInc

Esta comprobación complementa la tabla de declaraciones. Se ejecutó en VM100, en una copia privada del mismo PFD, con el caso `Study Case` en modo RMS. `ComLdf` y `ComInc` terminaron con código 0. Se leyeron los atributos DSL `s:` inmediatamente después de `ComInc`, sin ejecutar `ComSim`. Trabajo `1bd7f67b2b1542608062cf333e5be9b3`.

| Salida | Entrada conectada | inc de la salida | inc de la entrada | Valor efectivo en ambos extremos |
|---|---|---:|---:|---:|
| `PLL_Uq.coswt` | `cosphi` en `ab->dq_Igsc`, `ab->dq_Istator`, `ab->dq_Vgsc` y `ab->dq_Vs` | 1 | 0 | 0.9974496287066581 |
| `GSC.El_qg0` | `dq->ab_PLL_GSC.Vq_ref` | 0 | 1 | -0.06979713056627884 |

Los dos extremos de cada conexión tienen exactamente el mismo valor numérico. En ambos casos el resultado de ComInc difiere de los dos literales DSL. La observación establece el resultado para este caso de estudio. Para determinar si cada literal influye en el cálculo como estimación inicial, habría que variar los inicializadores por separado en copias del PFD. DIgSILENT describe una secuencia de inicialización que parte de las señales conocidas del flujo de carga y determina las demás a partir de ellas. [Inicialización de modelos DSL en PowerFactory](https://www.digsilent.de/en/faq-reader-powerfactory/do-you-have-some-hints-to-correctly-initialise-a-dsl-dynamic-model.html)

## Declaraciones del PFD frente al valor efectivo en PowerFactory

De las 111 declaraciones revisadas, **46 coinciden**, **61 difieren** y **4 quedan sin comparación numérica**.

Se leyeron las variables DSL tras un flujo de carga y un `ComInc` RMS exitosos en VM100, sin ejecutar `ComSim`. Para las expresiones, la tercera columna es el resultado de evaluar el lado derecho con sus dependencias observadas tras `ComInc` y, cuando corresponde, con el parámetro leído en el PFD. Esta comparación comprueba si el punto final satisface la declaración, sin reconstruir el orden en que PowerFactory aplicó las ecuaciones.

La tolerancia absoluta y relativa es `1e-8`. Las macros anidadas con símbolo local sin lectura directa se mantienen en la tabla para indicar el alcance pendiente.

| Instancia | Declaración DSL del PFD | Literal o RHS evaluado | Valor PowerFactory tras ComInc | Comparación |
|---|---|---:|---:|---|
| GSC inner-loop and internal voltage (`947/949`) | `inc(x) = 0` | `0` | `-0.000429812303534211` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `inc(x1) = 0` | `0` | `-0.0125850113410454` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `inc(x2) = 0` | `0` | `0.475756343664311` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `inc(x3) = 0` | `0` | `-0.0210131107208469` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `inc(El_dg0) = 1` | `1` | `1.87628567605009` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `inc(El_qg0) = 0` | `0` | `-0.0697971305662788` | Difiere |
| LV voltage regulator secondary / FRT (`947/950/373`) | `inc(FRT) = 0` | `0` | — | Sin lectura nativa directa |
| LV voltage regulator secondary / FRT (`947/950/373`) | `inc(x) = 0` | `0` | — | Sin lectura nativa directa |
| LV voltage regulator / FRT (`947/951/381`) | `inc(FRT) = 0` | `0` | — | Sin lectura nativa directa |
| LV voltage regulator / FRT (`947/951/381`) | `inc(x) = 0` | `0` | — | Sin lectura nativa directa |
| P->Ird_ref (`947/952`) | `inc(Vs_dg) = 1` | `1` | `1.87628567605009` | Difiere |
| P->Ird_ref (`947/952`) | `inc(Vs_qg) = 0` | `0` | `-0.0697971305662788` | Difiere |
| P->Ird_ref (`947/952`) | `inc(o2) = 1` | `1` | `1.87758344091176` | Difiere |
| PLL_Uq (`947/953`) | `inc(yi1) = 0` | `0` | `-2.81980407487766` | Difiere |
| PLL_Uq (`947/953`) | `inc(x) = 0` | `0` | `-0.0279188522265115` | Difiere |
| PLL_Uq (`947/953`) | `inc(x1) = atan(beta/alpha)` | `-0.00804863829791485` | `0.071434670809644` | Difiere |
| PLL_Uq (`947/953`) | `inc(x2) = 0` | `0` | `-0.0697971305662788` | Difiere |
| PLL_Uq (`947/953`) | `inc(Fmeas) = Freq` | `60` | `59.5512142429325` | Difiere |
| PLL_Uq (`947/953`) | `inc(fmeas) = 1` | `1` | `0.992520237382209` | Difiere |
| PLL_Uq (`947/953`) | `inc(w_pu) = 1` | `1` | `1` | Coincide |
| PLL_Uq (`947/953`) | `inc(wt) = x1` | `0.071434670809644` | `0.071434670809644` | Coincide |
| PLL_Uq (`947/953`) | `inc(Uq) = 0` | `0` | `-0.0802667001512207` | Difiere |
| PLL_Uq (`947/953`) | `inc(deta_Cita) = 0` | `0` | `0.071434670809644` | Difiere |
| PLL_Uq (`947/953`) | `inc(sinwt) = 0` | `0` | `0.0713739321667924` | Difiere |
| PLL_Uq (`947/953`) | `inc(coswt) = 1` | `1` | `0.997449628706658` | Difiere |
| Rotor current limiter pos (`947/954`) | `inc(Igcd_ref_out) = -0.14` | `-0.14` | `-0.141479068396732` | Difiere |
| Rotor current limiter pos (`947/954`) | `inc(Igcq_ref_out) = 0` | `0` | `0` | Coincide |
| Rotor current limiter pos (`947/954`) | `inc(FRT) = 0` | `0` | `0` | Coincide |
| Rotor current limiter pos (`947/954`) | `inc(Igcq_pos_ref) = 0` | `0` | `0` | Coincide |
| Rotor current limiter (`947/955`) | `inc(FRT) = 0` | `0` | `0` | Coincide |
| Rotor current limiter (`947/955`) | `inc(Ird_ref_out) = 0.8` | `0.8` | `0.424243049220292` | Difiere |
| Rotor current limiter (`947/955`) | `inc(Ird_pos_ref) = 0.8` | `0.8` | `0.424243049220292` | Difiere |
| Rotor current limiter (`947/955`) | `inc(Irq_ref_out) = -0.35` | `-0.35` | `1.12250516042835` | Difiere |
| Rotor current limiter (`947/955`) | `inc(Irq_pos_ref) = -0.35` | `-0.35` | `1.21666570865678` | Difiere |
| Rotor state and internal voltage (`947/956`) | `inc(x1) = 0` | `0` | `-0.000164379598649799` | Difiere |
| Rotor state and internal voltage (`947/956`) | `inc(x2) = 0` | `0` | `-0.000416294421096729` | Difiere |
| Rotor state and internal voltage (`947/956`) | `inc(x3) = 0` | `0` | `-3.70675948723541e-05` | Difiere |
| Rotor state and internal voltage (`947/956`) | `inc(x4) = 0` | `0` | `-9.38743802490333e-05` | Difiere |
| Rotor state and internal voltage (`947/956`) | `inc(Ir_dg0) = 0.8` | `0.8` | `-0.95361531835007` | Difiere |
| Rotor state and internal voltage (`947/956`) | `inc(Ir_qg0) = -0.35` | `-0.35` | `2.4091674908132` | Difiere |
| Vdc calc (`947/957`) | `inc(x) = 1150` | `1150` | `1229.36630666158` | Difiere |
| Vdc calc (`947/957`) | `inc(Vdc0) = 1150` | `1150` | `1229.36630666158` | Difiere |
| Vdc calc (`947/957`) | `inc(Pr) = -2.342e7` | `-23420000` | `20149731.6975604` | Difiere |
| Vdc calc (`947/957`) | `inc(Pl) = -2.342e7` | `-23420000` | `266073520.718141` | Difiere |
| Vdc controller (`947/958`) | `inc(x) = 0` | `0` | `-0.00345070898528615` | Difiere |
| Vdc controller (`947/958`) | `inc(Vdc) = 1150` | `1150` | `1229.36630666158` | Difiere |
| Vdc controller (`947/958`) | `inc(Igcd_ref) = 0.9` | `0.9` | `-0.141479068396732` | Difiere |
| ab->dq_Igsc (`947/959`) | `inc(x6) = dpos` | `0.94448339231011` | `0.94448339231011` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(x7) = qpos` | `2.51700226820908` | `2.51700226820908` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(x8) = dneg` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(x9) = qneg` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(dpos) = 1` | `1` | `0.94448339231011` | Difiere |
| ab->dq_Igsc (`947/959`) | `inc(qpos) = 0` | `0` | `2.51700226820908` | Difiere |
| ab->dq_Igsc (`947/959`) | `inc(dneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(qneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(sinphi) = 0` | `0` | `0.0713739321667924` | Difiere |
| ab->dq_Igsc (`947/959`) | `inc(cosphi) = 0` | `0` | `0.997449628706658` | Difiere |
| ab->dq_Igsc (`947/959`) | `inc(sinphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(cosphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(xr_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `inc(xi_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(x6) = dpos` | `1.00140990371929` | `1.00140990371929` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(x7) = qpos` | `-2.55429045784837` | `-2.55429045784837` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(x8) = dneg` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(x9) = qneg` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(dpos) = 1` | `1` | `1.00140990371929` | Difiere |
| ab->dq_Istator (`947/960`) | `inc(qpos) = 0` | `0` | `-2.55429045784837` | Difiere |
| ab->dq_Istator (`947/960`) | `inc(dneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(qneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(sinphi) = 0` | `0` | `0.0713739321667924` | Difiere |
| ab->dq_Istator (`947/960`) | `inc(cosphi) = 0` | `0` | `0.997449628706658` | Difiere |
| ab->dq_Istator (`947/960`) | `inc(sinphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(cosphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(xr_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `inc(xi_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(x6) = dpos` | `1.02916465957048` | `1.02916465957048` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(x7) = qpos` | `-0.011516068416971` | `-0.011516068416971` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(x8) = dneg` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(x9) = qneg` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(dpos) = 1` | `1` | `1.02916465957048` | Difiere |
| ab->dq_Vgsc (`947/961`) | `inc(qpos) = 0` | `0` | `-0.011516068416971` | Difiere |
| ab->dq_Vgsc (`947/961`) | `inc(dneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(qneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(sinphi) = 0` | `0` | `0.0713739321667924` | Difiere |
| ab->dq_Vgsc (`947/961`) | `inc(cosphi) = 0` | `0` | `0.997449628706658` | Difiere |
| ab->dq_Vgsc (`947/961`) | `inc(sinphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(cosphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(xr_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `inc(xi_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(x6) = dpos` | `1.87628567605009` | `1.87628567605009` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(x7) = qpos` | `-0.0697971305662788` | `-0.0697971305662788` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(x8) = dneg` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(x9) = qneg` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(dpos) = 1` | `1` | `1.87628567605009` | Difiere |
| ab->dq_Vs (`947/962`) | `inc(qpos) = 0` | `0` | `-0.0697971305662788` | Difiere |
| ab->dq_Vs (`947/962`) | `inc(dneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(qneg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(sinphi) = 0` | `0` | `0.0713739321667924` | Difiere |
| ab->dq_Vs (`947/962`) | `inc(cosphi) = 0` | `0` | `0.997449628706658` | Difiere |
| ab->dq_Vs (`947/962`) | `inc(sinphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(cosphi2) = 0` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(xr_neg) = 0` | `0` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `inc(xi_neg) = 0` | `0` | `0` | Coincide |
| dq->ab_PLL_GSC (`947/963`) | `inc(ur_RSC) = 1` | `1` | `1.87648214658626` | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `inc(ui_RSC) = 0` | `0` | `0.0642987645997984` | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `inc(Vd_ref) = 1` | `1` | `1.87628567605009` | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `inc(Vq_ref) = 1` | `1` | `-0.0697971305662788` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `inc(ur_RSC) = 1` | `1` | `0.0343990598378435` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `inc(ui_RSC) = 0` | `0` | `-0.0108158669927399` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `inc(Vd_ref) = 1` | `1` | `0.0335393585060503` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `inc(Vq_ref) = 1` | `1` | `-0.0132434786795167` | Difiere |

- Trabajo VM100 de lectura posterior a ComInc `802b629d196548d796db0f8d1e4008b7`.

## Ecuaciones del modelo en los 61 casos que difieren de inc

Se evaluó la ecuación algebraica o el lado derecho diferencial asociado a cada variable en el bloque simbólico reconstruido del DGS. Se usaron las lecturas de PowerFactory tras ComInc, las identidades de señal del parser y los parámetros configurados en el DGS cuando faltaba una lectura del parámetro de la macro.

**48 variables algebraicas.** 46 tienen un residuo absoluto inferior a 1e-8. Las otras dos son potencias en W, Pr y Pl, con residuos inferiores a 5e-7 W y magnitudes del orden de 1e8 W.

**13 estados diferenciales.** Sus ecuaciones dan derivadas distintas de cero con las lecturas observadas. La derivada describe la evolución del estado y no proporciona su valor inicial por sí sola. Esta comprobación no reproduce el algoritmo interno de selección de inicializadores de PowerFactory.

| Instancia | Variable | Tipo | Ecuación en VeraGrid | Residuo algebraico o derivada |
|---|---|---|---|---:|
| GSC inner-loop and internal voltage | `x` | diferencial | `(Kp+Ki/s__Ki) * (yi)` | -10.8596246071 |
| GSC inner-loop and internal voltage | `x1` | diferencial | `(Kp+Ki/s__Ki) * (yi1)` | -25.1700226821 |
| GSC inner-loop and internal voltage | `x2` | diferencial | `((re) - (1/(1+sT)__x)) / ((((heaviside(1/(1+sT)__T)) + (heaviside(-(1/(1+sT)__T)))) * (1/(1+sT)__T)) + (((1.0) - ((heaviside(1/(1+sT)__T)) + (heaviside(-(1/(1+sT)__T))))) * (1e-06)))` | 947.742776144 |
| GSC inner-loop and internal voltage | `x3` | diferencial | `((im) - (1/(1+sT)__x)) / ((((heaviside(1/(1+sT)__T)) + (heaviside(-(1/(1+sT)__T)))) * (1/(1+sT)__T)) + (((1.0) - ((heaviside(1/(1+sT)__T)) + (heaviside(-(1/(1+sT)__T))))) * (1e-06)))` | -419.017339872 |
| GSC inner-loop and internal voltage | `El_dg0` | algebraica | `(El_dg0) - (((0.0) + ((-1.0) * (yo))) + ((1.0) * (dpos)))` | 0 |
| GSC inner-loop and internal voltage | `El_qg0` | algebraica | `(El_qg0) - (((0.0) + ((-1.0) * (yo))) + ((1.0) * (qpos)))` | 0 |
| P->Ird_ref | `Vs_dg` | algebraica | `(dpos) - (LPF__x)` | 0 |
| P->Ird_ref | `Vs_qg` | algebraica | `(qpos) - (LPF__x)` | 0 |
| P->Ird_ref | `o2` | algebraica | `(mag) - (sqrt(((dpos) * (dpos)) + ((qpos) * (qpos))))` | 0 |
| PLL_Uq | `yi1` | algebraica | `(yo) - (((Kp+Ki/s__Kp) * (yo)) + (Kp+Ki/s__x))` | 0 |
| PLL_Uq | `x` | diferencial | `(Kp+Ki/s__Ki) * (yo)` | -55.837704453 |
| PLL_Uq | `x1` | diferencial | `yo` | -2.81980407488 |
| PLL_Uq | `x2` | diferencial | `((Uq) - (1/(1+sT)__x)) / ((((heaviside(1/(1+sT)__T)) + (heaviside(-(1/(1+sT)__T)))) * (1/(1+sT)__T)) + (((1.0) - ((heaviside(1/(1+sT)__T)) + (heaviside(-(1/(1+sT)__T))))) * (1e-06)))` | -139.594261133 |
| PLL_Uq | `Fmeas` | algebraica | `(Fmeas) - ((o3) / (yo))` | 0 |
| PLL_Uq | `fmeas` | algebraica | `(fmeas) - ((o3) / (o2))` | 0 |
| PLL_Uq | `Uq` | algebraica | `(Uq) - ((((-(yo)) * (alpha)) + ((yo) * (beta))) * (ab2dq1__direction))` | -1.38777878078e-17 |
| PLL_Uq | `deta_Cita` | algebraica | `(deta_Cita) - (1/s__x)` | 0 |
| PLL_Uq | `sinwt` | algebraica | `(sinwt) - (sin(yo))` | 0 |
| PLL_Uq | `coswt` | algebraica | `(coswt) - (cos(yo))` | 0 |
| Rotor current limiter pos | `Igcd_ref_out` | algebraica | `(Igcd_ref_out) - ((((1.0) - (heaviside((FRT) - (0.5)))) * (yo)) + ((heaviside((FRT) - (0.5))) * (yo)))` | 0 |
| Rotor current limiter | `Ird_ref_out` | algebraica | `(Ird_ref_out) - ((((1.0) - (heaviside((yo) - (0.5)))) * (yo)) + ((heaviside((yo) - (0.5))) * (yi8)))` | 0 |
| Rotor current limiter | `Ird_pos_ref` | algebraica | `(Ird_ref) - ((yo) / (o6))` | -5.55111512313e-17 |
| Rotor current limiter | `Irq_ref_out` | algebraica | `(Irq_ref_out) - ((((1.0) - (heaviside((FRT) - (0.5)))) * (yo)) + ((heaviside((FRT) - (0.5))) * (yo)))` | 0 |
| Rotor current limiter | `Irq_pos_ref` | algebraica | `(Iqref) - (((0.0) + ((-1.0) * (yo))) + ((-1.0) * (yo)))` | -8.881784197e-16 |
| Rotor state and internal voltage | `x1` | diferencial | `(Kp+Ki/s__Ki) * (yi2)` | 1.22476314649 |
| Rotor state and internal voltage | `x2` | diferencial | `(Kp+Ki/s__Ki) * (yi3)` | -1.14369999219 |
| Rotor state and internal voltage | `x3` | diferencial | `yo` | 0.275407293915 |
| Rotor state and internal voltage | `x4` | diferencial | `yo` | -0.257748760498 |
| Rotor state and internal voltage | `Ir_dg0` | algebraica | `(Ir_dg0) - (((Ir_ds) * (cos(yo))) - ((Ir_qs) * (sin(yo))))` | -1.11022302463e-16 |
| Rotor state and internal voltage | `Ir_qg0` | algebraica | `(Ir_qg0) - (((Ir_ds) * (sin(yo))) + ((Ir_qs) * (cos(yo))))` | 0 |
| Vdc calc | `x` | diferencial | `yo` | 158732.613323 |
| Vdc calc | `Vdc0` | algebraica | `(Vdc0) - (((yo) * (heaviside((yo) - (Limit lower [p;__y_min)))) + ((Limit lower [p;__y_min) * ((1) - (heaviside((yo) - (Limit lower [p;__y_min))))))` | 0 |
| Vdc calc | `Pr` | algebraica | `(Pr0) - ((Multiply K__K) * (re))` | 2.71946191788e-07 |
| Vdc calc | `Pl` | algebraica | `(Pl0) - ((Multiply K__K) * (re))` | -4.76837158203e-07 |
| Vdc controller | `x` | diferencial | `(Kp+Ki/s__Ki) * (yo)` | -6.90141797057 |
| Vdc controller | `Vdc` | algebraica | `(Vdc0) - (((yo) * (heaviside((yo) - (Limit lower [p;__y_min)))) + ((Limit lower [p;__y_min) * ((1) - (heaviside((yo) - (Limit lower [p;__y_min))))))` | 0 |
| Vdc controller | `Igcd_ref` | algebraica | `(Igcd_ref) - (((yo) + (((yo) - (yo)) * (heaviside((yo) - (yo))))) - (((yo) - (yo)) * (heaviside((yo) - (yo)))))` | 2.77555756156e-17 |
| ab->dq_Igsc | `dpos` | algebraica | `(dpos) - (LPF__x)` | 0 |
| ab->dq_Igsc | `qpos` | algebraica | `(qpos) - (LPF__x)` | 0 |
| ab->dq_Igsc | `sinphi` | algebraica | `(sinwt) - (sin(yo))` | 0 |
| ab->dq_Igsc | `cosphi` | algebraica | `(coswt) - (cos(yo))` | 0 |
| ab->dq_Istator | `dpos` | algebraica | `(dpos) - (LPF__x)` | 0 |
| ab->dq_Istator | `qpos` | algebraica | `(qpos) - (LPF__x)` | 0 |
| ab->dq_Istator | `sinphi` | algebraica | `(sinwt) - (sin(yo))` | 0 |
| ab->dq_Istator | `cosphi` | algebraica | `(coswt) - (cos(yo))` | 0 |
| ab->dq_Vgsc | `dpos` | algebraica | `(dpos) - (LPF__x)` | 0 |
| ab->dq_Vgsc | `qpos` | algebraica | `(qpos) - (LPF__x)` | 0 |
| ab->dq_Vgsc | `sinphi` | algebraica | `(sinwt) - (sin(yo))` | 0 |
| ab->dq_Vgsc | `cosphi` | algebraica | `(coswt) - (cos(yo))` | 0 |
| ab->dq_Vs | `dpos` | algebraica | `(dpos) - (LPF__x)` | 0 |
| ab->dq_Vs | `qpos` | algebraica | `(qpos) - (LPF__x)` | 0 |
| ab->dq_Vs | `sinphi` | algebraica | `(sinwt) - (sin(yo))` | 0 |
| ab->dq_Vs | `cosphi` | algebraica | `(coswt) - (cos(yo))` | 0 |
| dq->ab_PLL_GSC | `ur_RSC` | algebraica | `(ur_Out) - (((0.0) + ((1.0) * (o15))) + ((1.0) * (o16)))` | 0 |
| dq->ab_PLL_GSC | `ui_RSC` | algebraica | `(ui_Out) - (((0.0) + ((1.0) * (o18))) + ((1.0) * (o17)))` | 0 |
| dq->ab_PLL_GSC | `Vd_ref` | algebraica | `(El_dg0) - (((0.0) + ((-1.0) * (yo))) + ((1.0) * (dpos)))` | 0 |
| dq->ab_PLL_GSC | `Vq_ref` | algebraica | `(El_qg0) - (((0.0) + ((-1.0) * (yo))) + ((1.0) * (qpos)))` | 0 |
| dq->ab_PLL_stator | `ur_RSC` | algebraica | `(ur_Out) - (((0.0) + ((1.0) * (o15))) + ((1.0) * (o16)))` | 0 |
| dq->ab_PLL_stator | `ui_RSC` | algebraica | `(ui_Out) - (((0.0) + ((1.0) * (o18))) + ((1.0) * (o17)))` | 0 |
| dq->ab_PLL_stator | `Vd_ref` | algebraica | `(Es_dg0) - (((re) * (re4)) - ((im) * (yo)))` | -6.93889390391e-18 |
| dq->ab_PLL_stator | `Vq_ref` | algebraica | `(Es_qg0) - (((re) * (yo)) + ((re4) * (im)))` | 0 |

## Prueba RMS con inicializadores tomados de las ecuaciones algebraicas

Antes de construir el problema RMS se sustituyeron en memoria 48 entradas de `init_eqs`, correspondientes a 35 señales distintas, por el lado derecho de su ecuación algebraica. Para cada señal se sustituyeron todas las entradas que compartían su UID. Los 13 estados diferenciales conservaron su inicialización importada. No se inyectaron valores medidos desde PowerFactory.

El flujo de potencia convergió. El inicializador explícito rechazó el grafo antes de integrar. En los cuatro bloques `ab->dq`, el estado del filtro conserva una condición del tipo `inc(x) = dpos` o `inc(x) = qpos`. Al asignar también el inicializador algebraico `dpos = x` o `qpos = x`, ambas variables quedan determinadas una por la otra y el grafo explícito detecta el ciclo.

## Prueba con semillas derivadas del flujo de potencia

Se reemplazaron en memoria los inicializadores de `dpos` y `qpos` por las entradas reales `d` y `q` de cada uno de los cuatro filtros. Estas entradas se calculan con la transformación del bloque a partir de las medidas de red y del ángulo del PLL. Se conservaron `inc(x6)=dpos` e `inc(x7)=qpos`. El flujo de potencia convergió en ambas variantes.

- Con las otras sustituciones algebraicas de la prueba anterior, desapareció el error del grafo circular. El RMS inicializó y aceptó la muestra en cero, pero agotó 1000 iteraciones de Newton en el primer paso de 0,001 s, con residuo final de 25,112371878835344.
- Con solo el parche de los filtros y el resto de declaraciones originales, la simulación indicó una división por cero y marcó la inicialización como fallida.

Este experimento usa la entrada del filtro como semilla y no reproduce necesariamente las condiciones iniciales de PowerFactory.

## Comparación del punto inicial de PowerFactory y VeraGrid con el parche

PowerFactory se leyó después de ComInc. Para VeraGrid se usó la primera muestra RMS aceptada en t=0 del caso combinado, con las sustituciones algebraicas y el parche de los filtros aplicados a los bloques antes de construir el problema. El paso a 0,001 s no convergió.

**36 filas coinciden, 70 difieren y 5 quedan sin lectura emparejada**, con tolerancias absoluta y relativa de 1e-8. Las filas se cuentan por declaración DSL, incluidas las que comparten una señal. Para distinguir los cuatro bloques ab->dq se comprobó el UID de la salida del medidor que alimenta cada instancia.

De los 48 casos algebraicos cuyo resultado de PowerFactory difería del DSL, coinciden 0 entre los dos programas y difieren 48. De los 13 estados diferenciales del mismo grupo, coinciden 0 y difieren 13.

Las cuatro declaraciones de macros FRT carecen de lectura directa en PowerFactory. Para la variable auxiliar w_pu se leyó PowerFactory, pero no se encontró un valor emparejado en la muestra o los parámetros exportados por VeraGrid.

| Instancia | v_power_factory | PowerFactory tras ComInc | v_veragrid | VeraGrid en t=0 | Comparación |
|---|---|---:|---|---:|---|
| GSC inner-loop and internal voltage (`947/949`) | `x` | `-0.000429812303534211` | `Kp+Ki/s__x` | `0` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `x1` | `-0.0125850113410454` | `Kp+Ki/s__x` | `0` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `x2` | `0.475756343664311` | `1/(1+sT)__x` | `0` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `x3` | `-0.0210131107208469` | `1/(1+sT)__x` | `0` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `El_dg0` | `1.87628567605009` | `El_dg0` | `1.04151606351617` | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `El_qg0` | `-0.0697971305662788` | `El_qg0` | `0` | Difiere |
| LV voltage regulator secondary / FRT (`947/950/373`) | `FRT` | — | `FRT` | — | Sin lectura emparejada |
| LV voltage regulator secondary / FRT (`947/950/373`) | `x` | — | `FRT__x` | — | Sin lectura emparejada |
| LV voltage regulator / FRT (`947/951/381`) | `FRT` | — | `FRT` | — | Sin lectura emparejada |
| LV voltage regulator / FRT (`947/951/381`) | `x` | — | `FRT__x` | — | Sin lectura emparejada |
| P->Ird_ref (`947/952`) | `Vs_dg` | `1.87628567605009` | `dpos` | `1.04151606351617` | Difiere |
| P->Ird_ref (`947/952`) | `Vs_qg` | `-0.0697971305662788` | `qpos` | `0` | Difiere |
| P->Ird_ref (`947/952`) | `o2` | `1.87758344091176` | `mag` | `1.04151606351617` | Difiere |
| PLL_Uq (`947/953`) | `yi1` | `-2.81980407487766` | `yo` | `0` | Difiere |
| PLL_Uq (`947/953`) | `x` | `-0.0279188522265115` | `Kp+Ki/s__x` | `0` | Difiere |
| PLL_Uq (`947/953`) | `x1` | `0.071434670809644` | `1/s__x` | `0.0555137230026057` | Difiere |
| PLL_Uq (`947/953`) | `x2` | `-0.0697971305662788` | `1/(1+sT)__x` | `0` | Difiere |
| PLL_Uq (`947/953`) | `Fmeas` | `59.5512142429325` | `Fmeas` | `60` | Difiere |
| PLL_Uq (`947/953`) | `fmeas` | `0.992520237382209` | `fmeas` | `1` | Difiere |
| PLL_Uq (`947/953`) | `w_pu` | `1` | — | — | Sin lectura emparejada |
| PLL_Uq (`947/953`) | `wt` | `0.071434670809644` | `yo` | `0.0555137230026057` | Difiere |
| PLL_Uq (`947/953`) | `Uq` | `-0.0802667001512207` | `Uq` | `-0.0275391271831127` | Difiere |
| PLL_Uq (`947/953`) | `deta_Cita` | `0.071434670809644` | `deta_Cita` | `0.0555137230026057` | Difiere |
| PLL_Uq (`947/953`) | `sinwt` | `0.0713739321667924` | `sinwt` | `0.0554852139430177` | Difiere |
| PLL_Uq (`947/953`) | `coswt` | `0.997449628706658` | `coswt` | `0.998459508960527` | Difiere |
| Rotor current limiter pos (`947/954`) | `Igcd_ref_out` | `-0.141479068396732` | `Igcd_ref_out` | `1.79181823139025e-32` | Difiere |
| Rotor current limiter pos (`947/954`) | `Igcq_ref_out` | `0` | `Igcq_ref_out` | `0` | Coincide |
| Rotor current limiter pos (`947/954`) | `FRT` | `0` | `FRT` | `0` | Coincide |
| Rotor current limiter pos (`947/954`) | `Igcq_pos_ref` | `0` | `Igcq_ref` | `0` | Coincide |
| Rotor current limiter (`947/955`) | `FRT` | `0` | `FRT` | `0` | Coincide |
| Rotor current limiter (`947/955`) | `Ird_ref_out` | `0.424243049220292` | `Ird_ref_out` | `0.764800229243476` | Difiere |
| Rotor current limiter (`947/955`) | `Ird_pos_ref` | `0.424243049220292` | `Ird_ref` | `0.764800229243476` | Difiere |
| Rotor current limiter (`947/955`) | `Irq_ref_out` | `1.12250516042835` | `Irq_ref_out` | `-0.270957624916051` | Difiere |
| Rotor current limiter (`947/955`) | `Irq_pos_ref` | `1.21666570865678` | `Iqref` | `-0.270957624916051` | Difiere |
| Rotor state and internal voltage (`947/956`) | `x1` | `-0.000164379598649799` | `Kp+Ki/s__x` | `0` | Difiere |
| Rotor state and internal voltage (`947/956`) | `x2` | `-0.000416294421096729` | `Kp+Ki/s__x` | `0` | Difiere |
| Rotor state and internal voltage (`947/956`) | `x3` | `-3.70675948723541e-05` | `1/s__x` | `0` | Difiere |
| Rotor state and internal voltage (`947/956`) | `x4` | `-9.38743802490333e-05` | `1/s__x` | `0` | Difiere |
| Rotor state and internal voltage (`947/956`) | `Ir_dg0` | `-0.95361531835007` | `Ir_dg0` | `0.108913296924625` | Difiere |
| Rotor state and internal voltage (`947/956`) | `Ir_qg0` | `2.4091674908132` | `Ir_qg0` | `0.00399080487760465` | Difiere |
| Vdc calc (`947/957`) | `x` | `1229.36630666158` | `1/s__x` | `1150` | Difiere |
| Vdc calc (`947/957`) | `Vdc0` | `1229.36630666158` | `Vdc0` | `1150` | Difiere |
| Vdc calc (`947/957`) | `Pr` | `20149731.6975604` | `Pr0` | `31674.7540548339` | Difiere |
| Vdc calc (`947/957`) | `Pl` | `266073520.718141` | `Pl0` | `-9998140.79513744` | Difiere |
| Vdc controller (`947/958`) | `x` | `-0.00345070898528615` | `Kp+Ki/s__x` | `0` | Difiere |
| Vdc controller (`947/958`) | `Vdc` | `1229.36630666158` | `Vdc0` | `1150` | Difiere |
| Vdc controller (`947/958`) | `Igcd_ref` | `-0.141479068396732` | `Igcd_ref` | `4.07024359725107e-33` | Difiere |
| ab->dq_Igsc (`947/959`) | `x6` | `0.94448339231011` | `LPF__x` | `-0.05759761838747` | Difiere |
| ab->dq_Igsc (`947/959`) | `x7` | `2.51700226820908` | `LPF__x` | `-0.000955836831638893` | Difiere |
| ab->dq_Igsc (`947/959`) | `x8` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `x9` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `dpos` | `0.94448339231011` | `dpos` | `-0.05759761838747` | Difiere |
| ab->dq_Igsc (`947/959`) | `qpos` | `2.51700226820908` | `qpos` | `-0.000955836831638893` | Difiere |
| ab->dq_Igsc (`947/959`) | `dneg` | `0` | `dneg` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `qneg` | `0` | `qneg` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `sinphi` | `0.0713739321667924` | `sinwt` | `0.0554852139430177` | Difiere |
| ab->dq_Igsc (`947/959`) | `cosphi` | `0.997449628706658` | `coswt` | `0.998459508960527` | Difiere |
| ab->dq_Igsc (`947/959`) | `sinphi2` | `0` | `sinphi2` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `cosphi2` | `0` | `cosphi2` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `xr_neg` | `0` | `xr_neg` | `0` | Coincide |
| ab->dq_Igsc (`947/959`) | `xi_neg` | `0` | `xi_neg` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `x6` | `1.00140990371929` | `LPF__x` | `-0.114922306410122` | Difiere |
| ab->dq_Istator (`947/960`) | `x7` | `-2.55429045784837` | `LPF__x` | `-0.00421098721567939` | Difiere |
| ab->dq_Istator (`947/960`) | `x8` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `x9` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `dpos` | `1.00140990371929` | `dpos` | `-0.114922306410122` | Difiere |
| ab->dq_Istator (`947/960`) | `qpos` | `-2.55429045784837` | `qpos` | `-0.00421098721567939` | Difiere |
| ab->dq_Istator (`947/960`) | `dneg` | `0` | `dneg` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `qneg` | `0` | `qneg` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `sinphi` | `0.0713739321667924` | `sinwt` | `0.0554852139430177` | Difiere |
| ab->dq_Istator (`947/960`) | `cosphi` | `0.997449628706658` | `coswt` | `0.998459508960527` | Difiere |
| ab->dq_Istator (`947/960`) | `sinphi2` | `0` | `sinphi2` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `cosphi2` | `0` | `cosphi2` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `xr_neg` | `0` | `xr_neg` | `0` | Coincide |
| ab->dq_Istator (`947/960`) | `xi_neg` | `0` | `xi_neg` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `x6` | `1.02916465957048` | `LPF__x` | `1.04276276977688` | Difiere |
| ab->dq_Vgsc (`947/961`) | `x7` | `-0.011516068416971` | `LPF__x` | `0.0382089502900039` | Difiere |
| ab->dq_Vgsc (`947/961`) | `x8` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `x9` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `dpos` | `1.02916465957048` | `dpos` | `1.04276276977688` | Difiere |
| ab->dq_Vgsc (`947/961`) | `qpos` | `-0.011516068416971` | `qpos` | `0.0382089502900039` | Difiere |
| ab->dq_Vgsc (`947/961`) | `dneg` | `0` | `dneg` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `qneg` | `0` | `qneg` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `sinphi` | `0.0713739321667924` | `sinwt` | `0.0554852139430177` | Difiere |
| ab->dq_Vgsc (`947/961`) | `cosphi` | `0.997449628706658` | `coswt` | `0.998459508960527` | Difiere |
| ab->dq_Vgsc (`947/961`) | `sinphi2` | `0` | `sinphi2` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `cosphi2` | `0` | `cosphi2` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `xr_neg` | `0` | `xr_neg` | `0` | Coincide |
| ab->dq_Vgsc (`947/961`) | `xi_neg` | `0` | `xi_neg` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `x6` | `1.87628567605009` | `LPF__x` | `1.04151606351617` | Difiere |
| ab->dq_Vs (`947/962`) | `x7` | `-0.0697971305662788` | `LPF__x` | `0` | Difiere |
| ab->dq_Vs (`947/962`) | `x8` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `x9` | `0` | `LPF__x` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `dpos` | `1.87628567605009` | `dpos` | `1.04151606351617` | Difiere |
| ab->dq_Vs (`947/962`) | `qpos` | `-0.0697971305662788` | `qpos` | `0` | Difiere |
| ab->dq_Vs (`947/962`) | `dneg` | `0` | `dneg` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `qneg` | `0` | `qneg` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `sinphi` | `0.0713739321667924` | `sinwt` | `0.0554852139430177` | Difiere |
| ab->dq_Vs (`947/962`) | `cosphi` | `0.997449628706658` | `coswt` | `0.998459508960527` | Difiere |
| ab->dq_Vs (`947/962`) | `sinphi2` | `0` | `sinphi2` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `cosphi2` | `0` | `cosphi2` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `xr_neg` | `0` | `xr_neg` | `0` | Coincide |
| ab->dq_Vs (`947/962`) | `xi_neg` | `0` | `xi_neg` | `0` | Coincide |
| dq->ab_PLL_GSC (`947/963`) | `ur_RSC` | `1.87648214658626` | `ur_Out` | `1.03991161735286` | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `ui_RSC` | `0.0642987645997984` | `ui_Out` | `0.0577887416092844` | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `Vd_ref` | `1.87628567605009` | `El_dg0` | `1.04151606351617` | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `Vq_ref` | `-0.0697971305662788` | `El_qg0` | `0` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `ur_RSC` | `0.0343990598378435` | `ur_Out` | `-2.02142673646779e-20` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `ui_RSC` | `-0.0108158669927399` | `ui_Out` | `-4.53353848456238e-22` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `Vd_ref` | `0.0335393585060503` | `Es_dg0` | `-2.02092560431782e-20` | Difiere |
| dq->ab_PLL_stator (`947/964`) | `Vq_ref` | `-0.0132434786795167` | `Es_qg0` | `6.10284314687695e-22` | Difiere |

## Comparación del flujo de potencia del DFIG

PowerFactory ejecutó ComLdf sobre el PFD, sin ComInc. VeraGrid ejecutó el flujo sobre el DGS con las opciones predeterminadas. Las importaciones estática y RMS de VeraGrid devolvieron exactamente las mismas tensiones y flujos. Ambos programas convergieron.

El PFD original usa flujo trifásico desequilibrado. Se repitió en modo equilibrado para comparar con VeraGrid. La tensión de secuencia positiva cambió como máximo 1.13e-12 p.u. y el ángulo 3.46e-11°. En el modo original se comprobó que m:P:bus1 puede representar una sola fase. Se usaron m:Psum y m:Qsum para las potencias trifásicas.

### Tensiones de los 13 buses comunes

Ángulos referidos a BUS2 en ambos programas. Los deltas son VeraGrid menos PowerFactory. VeraGrid representa además un bus interno de la fuente AC, que no tiene fila equivalente en el PFD.

| Bus | PowerFactory V (p.u.) | VeraGrid V (p.u.) | ΔV (p.u.) | PowerFactory ángulo (°) | VeraGrid ángulo (°) | Δángulo (°) |
|---|---:|---:|---:|---:|---:|---:|
| BUS1 | 1.01693176 | 1.00739904 | -0.00953272 | 0.57138291 | 0.59747433 | 0.02609142 |
| BUS2 | 1.00000000 | 0.99131558 | -0.00868442 | 0.00000000 | 0.00000000 | 0.00000000 |
| BUS3 | 0.97937067 | 0.96980388 | -0.00956679 | -1.47085674 | -1.48888000 | -0.01802325 |
| BUS4 | 0.96793730 | 0.95846569 | -0.00947162 | -2.00215382 | -2.03341240 | -0.03125859 |
| BUS5 | 0.92018876 | 0.90983267 | -0.01035609 | -37.42951485 | -37.57529308 | -0.14577822 |
| BUS7 | 0.90781044 | 0.89752911 | -0.01028133 | -38.11397848 | -38.27686013 | -0.16288165 |
| CollectorGrid | 1.04549121 | 1.03558632 | -0.00990489 | -26.88985253 | -26.81445433 | 0.07539821 |
| DFIG_GSC_Bus | 1.05150909 | 1.04154549 | -0.00996359 | 5.10649601 | 5.22088253 | 0.11438652 |
| DFIG_Stator__Bus | 1.05341845 | 1.04346256 | -0.00995589 | 6.23264096 | 6.36863715 | 0.13599619 |
| LV | 1.05147715 | 1.04151598 | -0.00996117 | 4.17368175 | 4.27013708 | 0.09645533 |
| MV | 1.04671142 | 1.03680900 | -0.00990243 | -26.85662895 | -26.78015212 | 0.07647683 |
| POI | 1.01693176 | 1.00739904 | -0.00953272 | 0.57138291 | 0.59747433 | 0.02609142 |
| SeriesReactor | 1.05147724 | 1.04151606 | -0.00996117 | 4.17368658 | 4.27014201 | 0.09645542 |

### Flujos en los 28 terminales de 14 ramas comunes

La orientación sigue el terminal físico de cada rama. Para el equivalente ElmVac se compara la inyección en el terminal externo, BUS2, por separado.

| Rama | Bus terminal | PowerFactory P (MW) | VeraGrid P (MW) | ΔP (MW) | PowerFactory Q (MVAr) | VeraGrid Q (MVAr) | ΔQ (MVAr) |
|---|---|---:|---:|---:|---:|---:|---:|
| Line(6) | CollectorGrid | -29.89820342 | -29.89647768 | 0.00172574 | -18.56641492 | -18.16163941 | 0.40477551 |
| Line(6) | MV | 29.92596182 | 29.92457858 | -0.00138325 | 6.01856843 | 5.85124244 | -0.16732599 |
| Line(1) | BUS4 | -6.57772701 | -6.57240973 | 0.00531728 | -6.06066538 | -5.91854581 | 0.14211957 |
| Line(1) | BUS3 | 6.60950727 | 6.60422714 | -0.00528013 | 3.80449034 | 3.70874752 | -0.09574282 |
| Line(2) | BUS2 | 11.50126403 | 11.51063582 | 0.00937179 | 3.48183986 | 3.79160121 | 0.30976134 |
| Line(2) | BUS3 | -11.39432541 | -11.39965143 | -0.00532601 | -6.76365477 | -6.99049602 | -0.22684125 |
| Line(3) | BUS3 | -25.31480049 | -25.30650306 | 0.00829743 | -16.23371297 | -16.00735571 | 0.22635726 |
| Line(3) | BUS1 | 25.71298734 | 25.70954082 | -0.00344652 | 15.23980576 | 15.07932723 | -0.16047853 |
| Line(4) | BUS2 | -4.10916832 | -4.11214043 | -0.00297212 | -6.50646672 | -6.16365598 | 0.34281074 |
| Line(4) | BUS1 | 4.13988673 | 4.14129718 | 0.00141045 | 1.51354185 | 1.25672463 | -0.25681722 |
| Line | BUS2 | 23.85347838 | 23.87097454 | 0.01749615 | 12.06216218 | 12.38535735 | 0.32319516 |
| Line | BUS4 | -23.52462725 | -23.53233126 | -0.00770401 | -13.24729203 | -13.48895664 | -0.24166462 |
| 2-Winding Transformer | BUS3 | 30.09961923 | 30.10192734 | 0.00230812 | 19.19287702 | 19.28910422 | 0.09622720 |
| 2-Winding Transformer | BUS5 | -29.99997388 | -29.99999999 | -0.00002611 | -14.99980061 | -15.00000000 | -0.00019939 |
| WPTx | POI | -29.85287402 | -29.85083799 | 0.00203603 | -16.75334693 | -16.33605186 | 0.41729507 |
| WPTx | CollectorGrid | 29.89820085 | 29.89647768 | -0.00172317 | 18.56642010 | 18.16163941 | -0.40478069 |
| WTTx | MV | -29.92596440 | -29.92457858 | 0.00138582 | -6.01856306 | -5.85124244 | 0.16732062 |
| WTTx | LV | 29.94864378 | 29.94764192 | -0.00100186 | 6.58554750 | 6.42782589 | -0.15772161 |
| LoadTx1 | BUS4 | 30.10235459 | 30.10474099 | 0.00238639 | 19.30795704 | 19.40750245 | 0.09954541 |
| LoadTx1 | BUS7 | -29.99997344 | -29.99999999 | -0.00002655 | -14.99975789 | -15.00000000 | -0.00024210 |
| Series Reactor | LV | -29.94864958 | -29.94764192 | 0.00100766 | 0.87997516 | 0.89690891 | 0.01693375 |
| Series Reactor | SeriesReactor | 29.94865204 | 29.94764442 | -0.00100762 | -0.87997270 | -0.89690641 | -0.01693370 |
| choke | SeriesReactor | -9.99837842 | -9.99834077 | 0.00003766 | 0.16278060 | 0.16592322 | 0.00314262 |
| choke | DFIG_GSC_Bus | 10.00000636 | 10.00000000 | -0.00000636 | 0.00001334 | 0.00000000 | -0.00001334 |
| stator | SeriesReactor | -19.95027363 | -19.94930369 | 0.00096993 | 0.71719211 | 0.73098309 | 0.01379098 |
| stator | DFIG_Stator__Bus | 20.00001628 | 20.00000000 | -0.00001627 | 0.00004042 | 0.00000000 | -0.00004042 |
| Breaker/Switch | BUS1 | -29.85287401 | -29.85083799 | 0.00203601 | -16.75334693 | -16.33605186 | 0.41729507 |
| Breaker/Switch | POI | 29.85287401 | 29.85083799 | -0.00203602 | 16.75334693 | 16.33605186 | -0.41729507 |

### Inyecciones comparables

| Equipo | PowerFactory P (MW) | VeraGrid P (MW) | PowerFactory Q (MVAr) | VeraGrid Q (MVAr) |
|---|---:|---:|---:|---:|
| GSC | 10.00000000 | 10.00000000 | 0.00000000 | 0.00000000 |
| Stator | 20.00000000 | 20.00000000 | 0.00000000 | 0.00000000 |
| AC Voltage Source, terminal BUS2 | 31.24557411 | 31.26946992 | 9.03753532 | 10.01330257 |

Trabajo VM100 `6919e49b9f9f4ff6b86927767ea791a1`. [Convenciones de potencia trifásica en DIgSILENT](https://www.digsilent.de/en/faq-reader-powerfactory/how-are-the-apparent-power-parameters-calculated.html)

## Prueba RMS con la fuente compensada y los dos ajustes de inicialización

Los tres ajustes se aplicaron en memoria al DGS de referencia antes de construir el problema RMS. La fuente conserva su impedancia y usa una tensión interna de 1,007995511426962 p.u., calculada con la potencia de PowerFactory en su terminal. Se conservaron las sustituciones algebraicas y las semillas d/q de los cuatro filtros.

El flujo convergió con BUS2 en 0.999999548165 p.u. Se guardó y comparó el estado tras la proyección algebraica, con residuo 2.33868e-10, antes de llamar al integrador. La muestra inicial del integrador coincidió exactamente con ese estado.

Con las tolerancias absoluta y relativa de 1e-8, 36 declaraciones coinciden con PowerFactory, 70 difieren y 5 carecen de lectura emparejada. El caso sin eventos se intentó hasta 0,1 s con paso de 1 ms. Newton agotó las 1000 iteraciones en el primer paso, con un residuo de 25,352389803812184. La única muestra aceptada fue t=0.

| Instancia | Variable PowerFactory | PowerFactory tras ComInc | Variable VeraGrid | VeraGrid tras la proyección | Resultado |
|---|---|---:|---|---:|---|
| GSC inner-loop and internal voltage (`947/949`) | `x` | -0.000429812303534 | `Kp+Ki/s__x` | 0 | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `x1` | -0.012585011341 | `Kp+Ki/s__x` | 0 | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `x2` | 0.475756343664 | `1/(1+sT)__x` | 0 | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `x3` | -0.0210131107208 | `1/(1+sT)__x` | 0 | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `El_dg0` | 1.87628567605 | `El_dg0` | 1.05147608703 | Difiere |
| GSC inner-loop and internal voltage (`947/949`) | `El_qg0` | -0.0697971305663 | `El_qg0` | 0 | Difiere |
| LV voltage regulator secondary / FRT (`947/950/373`) | `FRT` | — | `FRT` | — | Sin lectura emparejada |
| LV voltage regulator secondary / FRT (`947/950/373`) | `x` | — | `FRT__x` | — | Sin lectura emparejada |
| LV voltage regulator / FRT (`947/951/381`) | `FRT` | — | `FRT` | — | Sin lectura emparejada |
| LV voltage regulator / FRT (`947/951/381`) | `x` | — | `FRT__x` | — | Sin lectura emparejada |
| P->Ird_ref (`947/952`) | `Vs_dg` | 1.87628567605 | `dpos` | 1.05147608703 | Difiere |
| P->Ird_ref (`947/952`) | `Vs_qg` | -0.0697971305663 | `qpos` | 0 | Difiere |
| P->Ird_ref (`947/952`) | `o2` | 1.87758344091 | `mag` | 1.05147608703 | Difiere |
| PLL_Uq (`947/953`) | `yi1` | -2.81980407488 | `yo` | 0 | Difiere |
| PLL_Uq (`947/953`) | `x` | -0.0279188522265 | `Kp+Ki/s__x` | 0 | Difiere |
| PLL_Uq (`947/953`) | `x1` | 0.0714346708096 | `1/s__x` | 0.0540927287688 | Difiere |
| PLL_Uq (`947/953`) | `x2` | -0.0697971305663 | `1/(1+sT)__x` | 0 | Difiere |
| PLL_Uq (`947/953`) | `Fmeas` | 59.5512142429 | `Fmeas` | 60 | Difiere |
| PLL_Uq (`947/953`) | `fmeas` | 0.992520237382 | `fmeas` | 1 | Difiere |
| PLL_Uq (`947/953`) | `w_pu` | 1 | — | — | Sin lectura emparejada |
| PLL_Uq (`947/953`) | `wt` | 0.0714346708096 | `yo` | 0.0540927287688 | Difiere |
| PLL_Uq (`947/953`) | `Uq` | -0.0802667001512 | `Uq` | -0.0273905513061 | Difiere |
| PLL_Uq (`947/953`) | `deta_Cita` | 0.0714346708096 | `deta_Cita` | 0.0540927287688 | Difiere |
| PLL_Uq (`947/953`) | `sinwt` | 0.0713739321668 | `sinwt` | 0.0540663531971 | Difiere |
| PLL_Uq (`947/953`) | `coswt` | 0.997449628707 | `coswt` | 0.998537345046 | Difiere |
| Rotor current limiter pos (`947/954`) | `Igcd_ref_out` | -0.141479068397 | `Igcd_ref_out` | 9.90430407922e-33 | Difiere |
| Rotor current limiter pos (`947/954`) | `Igcq_ref_out` | 0 | `Igcq_ref_out` | 0 | Coincide |
| Rotor current limiter pos (`947/954`) | `FRT` | 0 | `FRT` | 0 | Coincide |
| Rotor current limiter pos (`947/954`) | `Igcq_pos_ref` | 0 | `Igcq_ref` | 0 | Coincide |
| Rotor current limiter (`947/955`) | `FRT` | 0 | `FRT` | 0 | Coincide |
| Rotor current limiter (`947/955`) | `Ird_ref_out` | 0.42424304922 | `Ird_ref_out` | 0.757555719963 | Difiere |
| Rotor current limiter (`947/955`) | `Ird_pos_ref` | 0.42424304922 | `Ird_ref` | 0.757555719963 | Difiere |
| Rotor current limiter (`947/955`) | `Irq_ref_out` | 1.12250516043 | `Irq_ref_out` | -0.253235652035 | Difiere |
| Rotor current limiter (`947/955`) | `Irq_pos_ref` | 1.21666570866 | `Iqref` | -0.253235652035 | Difiere |
| Rotor state and internal voltage (`947/956`) | `x1` | -0.00016437959865 | `Kp+Ki/s__x` | 0 | Difiere |
| Rotor state and internal voltage (`947/956`) | `x2` | -0.000416294421097 | `Kp+Ki/s__x` | 0 | Difiere |
| Rotor state and internal voltage (`947/956`) | `x3` | -3.70675948724e-05 | `1/s__x` | 0 | Difiere |
| Rotor state and internal voltage (`947/956`) | `x4` | -9.3874380249e-05 | `1/s__x` | 0 | Difiere |
| Rotor state and internal voltage (`947/956`) | `Ir_dg0` | -0.95361531835 | `Ir_dg0` | 0.107886781375 | Difiere |
| Rotor state and internal voltage (`947/956`) | `Ir_qg0` | 2.40916749081 | `Ir_qg0` | 0.00387864449388 | Difiere |
| Vdc calc (`947/957`) | `x` | 1229.36630666 | `1/s__x` | 1150 | Difiere |
| Vdc calc (`947/957`) | `Vdc0` | 1229.36630666 | `Vdc0` | 1150 | Difiere |
| Vdc calc (`947/957`) | `Pr` | 20149731.6976 | `Pr0` | 31078.9372761 | Difiere |
| Vdc calc (`947/957`) | `Pl` | 266073520.718 | `Pl0` | -9998172.08637 | Difiere |
| Vdc controller (`947/958`) | `x` | -0.00345070898529 | `Kp+Ki/s__x` | 0 | Difiere |
| Vdc controller (`947/958`) | `Vdc` | 1229.36630666 | `Vdc0` | 1150 | Difiere |
| Vdc controller (`947/958`) | `Igcd_ref` | -0.141479068397 | `Igcd_ref` | -5.00406841203e-34 | Difiere |
| ab->dq_Igsc (`947/959`) | `x6` | 0.94448339231 | `LPF__x` | -0.0570522080891 | Difiere |
| ab->dq_Igsc (`947/959`) | `x7` | 2.51700226821 | `LPF__x` | -0.000928927304109 | Difiere |
| ab->dq_Igsc (`947/959`) | `x8` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `x9` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `dpos` | 0.94448339231 | `dpos` | -0.0570522080891 | Difiere |
| ab->dq_Igsc (`947/959`) | `qpos` | 2.51700226821 | `qpos` | -0.000928927304109 | Difiere |
| ab->dq_Igsc (`947/959`) | `dneg` | 0 | `dneg` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `qneg` | 0 | `qneg` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `sinphi` | 0.0713739321668 | `sinwt` | 0.0540663531971 | Difiere |
| ab->dq_Igsc (`947/959`) | `cosphi` | 0.997449628707 | `coswt` | 0.998537345046 | Difiere |
| ab->dq_Igsc (`947/959`) | `sinphi2` | 0 | `sinphi2` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `cosphi2` | 0 | `cosphi2` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `xr_neg` | 0 | `xr_neg` | 0 | Coincide |
| ab->dq_Igsc (`947/959`) | `xi_neg` | 0 | `xi_neg` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `x6` | 1.00140990372 | `LPF__x` | -0.11383915552 | Difiere |
| ab->dq_Istator (`947/960`) | `x7` | -2.55429045785 | `LPF__x` | -0.00409263867285 | Difiere |
| ab->dq_Istator (`947/960`) | `x8` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `x9` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `dpos` | 1.00140990372 | `dpos` | -0.11383915552 | Difiere |
| ab->dq_Istator (`947/960`) | `qpos` | -2.55429045785 | `qpos` | -0.00409263867285 | Difiere |
| ab->dq_Istator (`947/960`) | `dneg` | 0 | `dneg` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `qneg` | 0 | `qneg` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `sinphi` | 0.0713739321668 | `sinwt` | 0.0540663531971 | Difiere |
| ab->dq_Istator (`947/960`) | `cosphi` | 0.997449628707 | `coswt` | 0.998537345046 | Difiere |
| ab->dq_Istator (`947/960`) | `sinphi2` | 0 | `sinphi2` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `cosphi2` | 0 | `cosphi2` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `xr_neg` | 0 | `xr_neg` | 0 | Coincide |
| ab->dq_Istator (`947/960`) | `xi_neg` | 0 | `xi_neg` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `x6` | 1.02916465957 | `LPF__x` | 1.0527371292 | Difiere |
| ab->dq_Vgsc (`947/961`) | `x7` | -0.011516068417 | `LPF__x` | 0.0378470190508 | Difiere |
| ab->dq_Vgsc (`947/961`) | `x8` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `x9` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `dpos` | 1.02916465957 | `dpos` | 1.0527371292 | Difiere |
| ab->dq_Vgsc (`947/961`) | `qpos` | -0.011516068417 | `qpos` | 0.0378470190508 | Difiere |
| ab->dq_Vgsc (`947/961`) | `dneg` | 0 | `dneg` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `qneg` | 0 | `qneg` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `sinphi` | 0.0713739321668 | `sinwt` | 0.0540663531971 | Difiere |
| ab->dq_Vgsc (`947/961`) | `cosphi` | 0.997449628707 | `coswt` | 0.998537345046 | Difiere |
| ab->dq_Vgsc (`947/961`) | `sinphi2` | 0 | `sinphi2` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `cosphi2` | 0 | `cosphi2` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `xr_neg` | 0 | `xr_neg` | 0 | Coincide |
| ab->dq_Vgsc (`947/961`) | `xi_neg` | 0 | `xi_neg` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `x6` | 1.87628567605 | `LPF__x` | 1.05147608703 | Difiere |
| ab->dq_Vs (`947/962`) | `x7` | -0.0697971305663 | `LPF__x` | 0 | Difiere |
| ab->dq_Vs (`947/962`) | `x8` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `x9` | 0 | `LPF__x` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `dpos` | 1.87628567605 | `dpos` | 1.05147608703 | Difiere |
| ab->dq_Vs (`947/962`) | `qpos` | -0.0697971305663 | `qpos` | 0 | Difiere |
| ab->dq_Vs (`947/962`) | `dneg` | 0 | `dneg` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `qneg` | 0 | `qneg` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `sinphi` | 0.0713739321668 | `sinwt` | 0.0540663531971 | Difiere |
| ab->dq_Vs (`947/962`) | `cosphi` | 0.997449628707 | `coswt` | 0.998537345046 | Difiere |
| ab->dq_Vs (`947/962`) | `sinphi2` | 0 | `sinphi2` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `cosphi2` | 0 | `cosphi2` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `xr_neg` | 0 | `xr_neg` | 0 | Coincide |
| ab->dq_Vs (`947/962`) | `xi_neg` | 0 | `xi_neg` | 0 | Coincide |
| dq->ab_PLL_GSC (`947/963`) | `ur_RSC` | 1.87648214659 | `ur_Out` | 1.04993814033 | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `ui_RSC` | 0.0642987645998 | `ui_Out` | 0.0568494774999 | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `Vd_ref` | 1.87628567605 | `El_dg0` | 1.05147608703 | Difiere |
| dq->ab_PLL_GSC (`947/963`) | `Vq_ref` | -0.0697971305663 | `El_qg0` | 0 | Difiere |
| dq->ab_PLL_stator (`947/964`) | `ur_RSC` | 0.0343990598378 | `ur_Out` | -5.60778737559e-21 | Difiere |
| dq->ab_PLL_stator (`947/964`) | `ui_RSC` | -0.0108158669927 | `ui_Out` | 7.2542760931e-22 | Difiere |
| dq->ab_PLL_stator (`947/964`) | `Vd_ref` | 0.0335393585061 | `Es_dg0` | -5.56883384586e-21 | Difiere |
| dq->ab_PLL_stator (`947/964`) | `Vq_ref` | -0.0132434786795 | `Es_qg0` | 1.11035234029e-21 | Difiere |

## Prueba con valores de PowerFactory impuestos al vector inicial

Se importó el DGS con la fuente compensada. Después de construir el problema RMS se reemplazaron las variables emparejadas por las lecturas locales de PowerFactory tras ComInc. No se volvieron a aplicar las sustituciones algebraicas ni las semillas de los filtros. El emparejamiento usó la instancia DGS y la estructura del bloque. Se sustituyeron 31 estados diferenciales, 233 variables algebraicas y 16 parámetros de ejecución. De 476 lecturas DSL, 342 se asociaron a los 280 UID y 134 quedaron sin correspondencia. Las lecturas de red no se volcaron en el vector porque se conservaron los resultados del flujo compensado.

El máximo residuo algebraico antes de proyectar fue 2.9195852. La proyección normal de VeraGrid terminó correctamente y modificó 42 de los valores impuestos en el vector. Backward Euler aceptó la muestra inicial y agotó 1000 iteraciones a 0,001 s, con residuo de 116,08371137339054. Por tanto, el integrador todavía falló con todos los estados diferenciales inicializados desde PowerFactory. La prueba no cubre un vector completo idéntico al de PowerFactory.

## Fuentes y alcance

- Se revisaron las declaraciones `inc(...)` que corresponden a instancias del compuesto RMS exportado, incluidas las macros anidadas. Las variables sin declaración explícita y los modelos de otras plantillas del PFD quedan fuera de la tabla.
- Revisión de VeraGrid `4dc413b2858b56d21f566aeab4730dfec90efb09`.
- Extracción PowerFactory en VM100 con trabajo `0f70a59a34fe431ea36f89af4744b138`.
- Importación PFD mediante `CompfdImport`. [Referencia de DIgSILENT](https://www.digsilent.de/en/faq-reader-powerfactory/how-to-import-export-pfd-files-by-using-script.html)
- `DFIG_RMS_v5_Export.pfd` · SHA-256 `37b81894251b41d5b562cf61c6dbe49a53627a99b4db936c306fcb11f7fc9254`.
- `DFIG_RMS_v5_Export_complete.dgs` · SHA-256 `e7c0dd0f8ca990dc6e2086eabc847621eee22791b214e077b80b99d43415276e`.
