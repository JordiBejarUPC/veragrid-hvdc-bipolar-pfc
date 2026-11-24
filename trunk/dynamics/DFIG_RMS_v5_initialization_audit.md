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

## Fuentes y alcance

- Se revisaron las declaraciones `inc(...)` que corresponden a instancias del compuesto RMS exportado, incluidas las macros anidadas. Las variables sin declaración explícita y los modelos de otras plantillas del PFD quedan fuera de la tabla.
- Revisión de VeraGrid `4dc413b2858b56d21f566aeab4730dfec90efb09`.
- Extracción PowerFactory en VM100 con trabajo `0f70a59a34fe431ea36f89af4744b138`.
- Importación PFD mediante `CompfdImport`. [Referencia de DIgSILENT](https://www.digsilent.de/en/faq-reader-powerfactory/how-to-import-export-pfd-files-by-using-script.html)
- `DFIG_RMS_v5_Export.pfd` · SHA-256 `37b81894251b41d5b562cf61c6dbe49a53627a99b4db936c306fcb11f7fc9254`.
- `DFIG_RMS_v5_Export_complete.dgs` · SHA-256 `e7c0dd0f8ca990dc6e2086eabc847621eee22791b214e077b80b99d43415276e`.
