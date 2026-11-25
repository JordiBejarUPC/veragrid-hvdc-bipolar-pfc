# Referencia offline de PowerFactory para el DFIG RMS v5

Datos del caso `Study Case` del PFD, ejecutado en una copia privada de VM100. Se conservaron los ajustes y los eventos del caso. El flujo de potencia, la inicialización y la simulación devolvieron código 0.

| Archivo | Contenido |
|---|---|
| `00_manifest.json` | Configuración del caso, eventos, códigos de retorno, cobertura y cabeceras nativas del CSV |
| `01_model.json` | 567 definiciones DSL, 888 referencias de macros y parámetros de las 16 instancias DSL |
| `02_power_flow.json` | Flujo de potencia nativo y equilibrado, con medidas de buses, ramas e inyecciones |
| `03_rms_initial.json` | 795 lecturas disponibles de 811 solicitadas tras `ComInc` y antes de `ComSim`, incluidas 476 lecturas DSL |
| `04_rms_steps.csv` | 5005 muestras, desde 0 hasta 4.9992 s, con 323 canales, incluidos 17 canales DSL |
| `04_rms_channels.json` | Catálogo de columnas con objeto, variable y unidad, y 488 canales solicitados ausentes de la serie |
| `DFIG_RMS_v5_Export.pfd` y `DFIG_RMS_v5_Export_complete.dgs` | Archivos originales del modelo |
| `SHA256SUMS` | Huellas SHA-256 de los datos y archivos del modelo |

PowerFactory ejecutó el caso de -1 a 10 s con un paso nominal de 1 ms. El CSV conserva solo la ventana exportada de 0 a 5 s. La lectura inicial corresponde al final de `ComInc`, que precede al comienzo de la simulación en −1 s. Por tanto, la primera fila del CSV, en 0 s, corresponde a un instante posterior a la inicialización. Los símbolos DSL con lectura inicial y sin columna temporal se pueden consultar en el JSON de inicialización. Los pasos internos que PowerFactory no guardó quedan fuera del CSV.

Trabajo VM100 `910c8118a4d44bccbc88d8848455da07`.
