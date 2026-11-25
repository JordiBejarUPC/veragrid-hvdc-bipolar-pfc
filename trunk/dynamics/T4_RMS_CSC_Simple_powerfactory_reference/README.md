# Referencia de inicialización de PowerFactory para T4 RMS CSC Simple

Extracción de una copia privada de `T4_RMS_CSC_Simple_mdlWIP.pfd` en VM100. El flujo de potencia y la inicialización RMS devolvieron código 0. La extracción terminó después de `ComInc`, antes de `ComSim`.

| Archivo | Contenido |
|---|---|
| `00_manifest.json` | Caso de estudio, opciones, eventos, mensajes de PowerFactory y códigos de retorno |
| `01_model.json` | 824 definiciones DSL, 1195 referencias a macros y parámetros de 37 instancias DSL |
| `02_power_flow.json` | Tensiones y potencias del flujo de potencia. Los modos de `ComLdf.iopt_net` guardados son 0, 1 |
| `03_rms_initial.json` | 847 lecturas disponibles de 1980 solicitadas, incluidas 502 lecturas DSL, inmediatamente después de `ComInc` |
| `T4_RMS_CSC_Simple_mdlWIP.pfd` y `T4_RMS_CSC_Simple_mdlWIP_complete.dgs` | PFD original y DGS completo para consultar el modelo y la topología |
| `SHA256SUMS` | Huellas SHA-256 de los archivos de datos y del modelo |

Los valores nulos identifican variables solicitadas sin lectura directa en PowerFactory. La sección `dsl` del archivo de inicialización reúne las lecturas disponibles por instancia. Se conserva el tiempo inicial configurado de -1 s.

Trabajo VM100 `567e718cdbf04b4d993eeb8ccf59c90f`.
