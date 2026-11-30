# Referencia de PowerFactory para T4 RMS CSC Simple

Capturas de una copia privada de `T4_RMS_CSC_Simple_mdlWIP.pfd` en VM100. Los archivos 00–03 corresponden a la extracción original, que terminó después de `ComInc`. Los archivos 04–08 documentan una nueva corrida completa de PowerFactory 2024.

| Archivo | Contenido |
|---|---|
| `00_manifest.json` | Caso de estudio, opciones, eventos, mensajes de PowerFactory y códigos de retorno |
| `01_model.json` | 824 definiciones DSL, 1195 referencias a macros y parámetros de 37 instancias DSL |
| `02_power_flow.json` | Tensiones y potencias del flujo de potencia. Los modos de `ComLdf.iopt_net` guardados son 0, 1 |
| `03_rms_initial.json` | 847 lecturas disponibles de 1980 solicitadas, incluidas 502 lecturas DSL, inmediatamente después de `ComInc` |
| `04_07_rms_run.json` | Configuración RMS, eventos, códigos de retorno y mensajes de la corrida completa |
| `04_post_cominc.json` | Valores leídos en el modelo inmediatamente después de `ComInc`, antes de ejecutar `ComSim` |
| `05_rms_native.csv.gz` | Trayectoria nativa completa de −1 s a 5 s, con las dos filas de cabecera de PowerFactory |
| `05_rms_channels.json` | Correspondencia de cada columna de señal con su ruta, variable y unidad. El índice 0 corresponde a la primera columna después del tiempo |
| `06_post_comsim.json` | Valores leídos en el modelo al terminar `ComSim` |
| `07_powerfactory.log` y `08_capture_progress.log` | Mensajes de PowerFactory y etapas de la captura |
| `T4_RMS_CSC_Simple_mdlWIP.pfd` y `T4_RMS_CSC_Simple_mdlWIP_complete.dgs` | PFD original y DGS completo para consultar el modelo y la topología |
| `SHA256SUMS` | Huellas SHA-256 de los archivos de datos y del modelo |

Los valores nulos identifican variables solicitadas sin lectura directa en PowerFactory. La sección `dsl` del archivo de inicialización reúne las lecturas disponibles por instancia. Se conserva el tiempo inicial configurado de -1 s.

La trayectoria guarda 6.004 muestras y 1.851 canales. Las primeras 1.001 muestras cubren de −1 s a 0 s inclusive. La instantánea de `ComInc` y la primera fila de la trayectoria son observaciones distintas. El caso conserva el paso nominal de 1 ms, el cortocircuito monofásico a tierra en `Fault` a 2 s y el despeje a 3 s. PowerFactory registró advertencias de compatibilidad de bibliotecas y derivadas de estado distintas de cero después de inicializar.

Trabajo VM100 de la extracción original: `567e718cdbf04b4d993eeb8ccf59c90f`.

Trabajo VM100 de la corrida completa: `78ea81a5060c476f8bd87a264a491525`. El CSV usa el formato de cuatro decimales de la exportación nativa. Las instantáneas JSON conservan la precisión devuelta por la API. En cada instantánea hay 1.851 valores disponibles de los 3.080 solicitados.
