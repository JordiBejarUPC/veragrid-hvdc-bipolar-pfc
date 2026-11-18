# Arquitectura y reparto de responsabilidades del importador DGS

## Alcance y conclusión

Actualización: **18 de noviembre de 2026**, sobre el código local de la revisión Git `8af4fcf58b`.

El [mapa exhaustivo de ejecución](dgs_parser_execution_flow.md) complementa esta auditoría con diagramas por fase, pasos enlazados a sus funciones y líneas, ampliación de llamadas e inventario de definiciones. Esta auditoría explica el reparto de responsabilidades y las fronteras; el mapa permite seguir el recorrido concreto.

Esta auditoría describe la implementación de `src/VeraGridEngine/IO/dgs`, incluidos sus submódulos `dynamic_models`, y las fronteras con `FileOpen`, `Block`, `VarFactory`, las plantillas y los dispositivos. El inventario actual contiene **37 archivos Python y 53.346 líneas**, contando inicializadores y esquemas de registros. Las cifras y responsabilidades corresponden a esta revisión, no a un contrato permanente del módulo.

El conjunto implementa bastante más que un parser: lee tablas, interpreta un lenguaje de ecuaciones, reconstruye conexiones, convierte equipos eléctricos, construye modelos dinámicos, instala plantillas y enlaza eventos. Evaluar su estructura exige distinguir esas responsabilidades.

**Existe una arquitectura por capas reconocible, pero sus fronteras se cumplen de forma desigual.** La representación de registros, la inspección de conexiones y la construcción de ecuaciones físicas tienen separaciones útiles. Los problemas principales aparecen en la coordinación de fases, la existencia de implementaciones paralelas y la propiedad de las variables durante la construcción, conexión e instanciación de modelos.

**La construcción duplicada de mediciones ya no es uno de los problemas actuales.** Los medidores nativos RMS se construyen durante el ensamblaje de las plantillas con un materializador común para raíces de un equipo y raíces particionadas. Las fases posteriores completan conexiones entre variables existentes. La antigua función `bind_dgs_rms_measurements()` y sus auxiliares exclusivos se han eliminado.

Esta actualización modifica únicamente el documento. Las conclusiones proceden de inspección del código, del orden de llamadas, de las referencias y de los tests existentes. No se ha ejecutado una nueva batería de simulaciones para actualizar la auditoría. Los resultados de pruebas de cambios anteriores no se presentan como una validación nueva de esta revisión.

## 1. Vocabulario y representaciones

| Representación | Qué representa | Dónde se define |
|---|---|---|
| Registros `Elm*`, `Typ*`, `Blk*`, `Sta*`, `Int*` | Filas y campos del archivo PowerFactory. | `dgs_objects.py` |
| `DgsCircuit` | Conjunto de tablas DGS leídas, eventos y relaciones de origen. No es el circuito eléctrico de VeraGrid. | `dgs_circuit.py` |
| `ParsedDgsBlockDefinition` | Definición DSL interpretada: símbolos, ecuaciones, estados, inicialización y declaraciones asociadas. Todavía no es una instancia física instalada. | `dgs_to_blocks.py` |
| `DgsDynamicConnectionMap` | Declaraciones y grupos de identidad de señales por ocurrencia, relaciones, productores y diagnósticos. | `dgs_dynamic_connections.py` |
| `DgsVariableBindings` | Correspondencia entre las declaraciones anteriores y objetos `Var` de bloques concretos. | `dgs_variable_bindings.py` |
| `Block` | Variables, ecuaciones, inicialización, parámetros, lógica procedural, hijos y diagrama de un modelo simbólico. | Fuera de DGS: `Utils/Symbolic/block.py` |
| Plantilla RMS o EMT | Declaración reutilizable de un modelo. No debe confundirse con cada instancia del modelo de un dispositivo. | Fuera de DGS: `Devices/Dynamic` |
| `MultiCircuit` | Circuito de destino: equipos, buses, plantillas, instancias y eventos de VeraGrid. | Fuera de DGS: `Devices/multi_circuit.py` |
| `DgsDynamicTemplateConversionResult` | Índices transitorios que relacionan raíces y slots DGS con plantillas, bloques, instancias y particiones. | `dynamic_models/dynamic_model_import.py` |
| `_DgsRmsMeasurementSpec` | Especificación transitoria de un medidor nativo: FID, tipo, fuente, consumidores exactos, referencias locales y rutas de instancia. No es el bloque ejecutable. | `dynamic_models/dynamic_model_import.py` |
| `_DgsMeasurementSource` | Equipo físico, magnitud y variable intermedia que permiten construir una medición antes de instalar el modelo RMS de su fuente. | `dynamic_models/dynamic_model_import.py` |
| `DgsSharedInstance` | Clasificación de una instancia DSL citada por varias raíces: propietario, lectores y posibles conflictos de cableado. | `dgs_shared_instance_binding.py` |

Hay cuatro identidades que no deben intercambiarse:

1. El FID identifica un objeto del archivo fuente.
2. La ruta de instancia distingue dos expansiones de una misma definición o macro.
3. El UID efectivo de `Var` identifica una señal simbólica después de aplicar conexiones.
4. El `non_mutable_uid` conserva la identidad estable del objeto y se utiliza en operaciones de fábrica y duplicación.

El nombre visible de una variable no sustituye a ninguna de estas identidades. Dos señales pueden compartir nombre y ser distintas; dos objetos pueden compartir UID efectivo por una conexión y seguir teniendo identidades estables distintas.

## 2. Recorrido real al abrir un archivo

La entrada usada por `FileOpen` es [`dgs_to_veragrid.dgs_to_circuit`](../../src/VeraGridEngine/IO/dgs/dgs_to_veragrid.py). El paquete también la exporta desde `dgs/__init__.py`. La función homónima de `dgs_parser.py` pertenece a otra implementación antigua y no es esta ruta.

```mermaid
flowchart TD
    A[FileOpen o llamada directa] --> B[dgs_to_veragrid.dgs_to_circuit]
    B --> C[DgsCircuit.parse_dgs]
    C --> D[Registros DGS tipados]
    D --> E[Conversión de red estática]
    E --> F[MultiCircuit con dispositivos]
    F --> G{Información dinámica solicitada}
    G -->|No| R[Devolver circuito]
    G -->|Sí| H[DynDgsParser y DynamicModelImport]
    H --> I[Definiciones DSL y mapa de conexiones]
    I --> J[Bloques de control]
    J --> P[Medidores RMS si procede y ensamblaje físico]
    P --> K[Registro y asignación de plantillas]
    K --> L[Preparación RMS y finalización de particiones]
    L --> M[Conexión de fuentes existentes e instancias compartidas]
    M --> N[Referencias de frecuencia, actuadores, eventos y diagnósticos]
    N --> R
```

El orden concreto de la ruta dinámica es importante:

1. `DgsCircuit.parse_dgs` lee el archivo una vez para la ruta principal.
2. `dgs_to_circuit` convierte la red estática: bases, buses, catálogos, líneas, transformadores, cargas, máquinas, convertidores y asociaciones físicas.
3. Se crea `DynDgsParser`, que conserva ese mismo origen y circuito de destino y crea un `DynamicModelImport`.
4. `classify_static_dev_and_build_missing_models` clasifica FID por familias. Su nombre promete más de lo que hace su cuerpo actual: principalmente prepara conjuntos de identificación.
5. `prepare_dgs_logical_actuator_topology` resuelve topología de actuadores antes de construir sus modelos definitivos.
6. `DynamicModelImport.convert_and_add_templates` construye y registra modelos por raíz DGS; contempla raíces con un equipo y raíces repartidas entre varios equipos. En RMS identifica y materializa los medidores nativos dentro de esta construcción, antes de instalar las plantillas. El ensamblaje de los equipos nativos incorpora esos controles y medidores.
7. `apply_templates_to_devices` instala las plantillas en sus hosts físicos exactos, construye las máquinas nativas sin controlador cuando corresponde y llama a `connect_measurement_sources()` para conectar los extremos físicos ya disponibles.
8. `DynDgsParser.prepare_dgs_circuit_for_rms` completa los modelos RMS que faltan y prepara buses y capacitancias. Esta llamada aparece en la ruta dinámica; la construcción nativa y la instalación de eventos sí contienen decisiones explícitas de dominio RMS/EMT.
9. `finalize_partitioned_roots` conecta las particiones ya instanciadas y las fuentes de sus mediciones, reconstruye diccionarios afectados por propagación de UID y actualiza diagramas y plantillas. No vuelve a identificar ni a construir los medidores. Si no se consigue completar una raíz particionada, la entrada principal vuelve a ejecutar la preparación RMS para cubrir los modelos que hayan quedado vacíos.
10. Se instalan los controladores integrados de shunts cuando el destino es RMS. Si se solicitaron modelos completos de inyección, se envuelven las plantillas correspondientes y se actualizan los índices de conversión.
11. `complete_model_references` llama, en este orden, a `connect_measurement_sources()`, `bind_dgs_shared_instances()` y `_bind_dgs_elmsym_reference_frequencies()`. Conecta variables ya existentes sobre las instancias definitivas; no construye otra capa de mediciones.
12. Se enlazan los actuadores lógicos y los eventos de interruptores; los eventos RMS se construyen después sobre las variables finales.
13. `report_inputs_without_source` emite los diagnósticos finales de entradas sin fuente y entradas de interfaz también producidas dentro del modelo.
14. Hay una comprobación final específica de asignación de máquinas asíncronas soportadas antes de devolver el circuito.

La construcción de medidores nativos y la conexión de sus fuentes son operaciones distintas. La primera ocurre durante la construcción de las plantillas; la segunda puede repetirse cuando aparecen o cambian instancias físicas. También siguen existiendo conexiones antes y después de duplicar y una segunda preparación RMS condicionada al resultado de la finalización de particiones.

## 3. Mapa completo de archivos y responsabilidades

Todas las rutas de esta tabla son relativas a `src/VeraGridEngine/IO/dgs`.

### 3.1 Lectura, datos y entradas públicas

| Archivo | Responsabilidad actual | Observación |
|---|---|---|
| `__init__.py` | Exporta la entrada de importación y operaciones de extracción de bloques. | Importa de forma inmediata conversores de nivel alto; importar el paquete no equivale a cargar solo sus registros. |
| `dgs_objects.py` | Esquemas de campos, clases de registros, conversión de valores, lectura de vectores y matrices y serialización de filas. | Su tamaño responde en parte al número de clases del formato. No debe juzgarse igual que un orquestador de tamaño equivalente. |
| `dgs_circuit.py` | Lee cabeceras y filas, agrupa registros por clase, conserva eventos, escribe DGS y proporciona índices y acceso al mapa de conexiones. | Mezcla contenedor de origen y lectura/escritura, pero mantiene fuera la construcción de equipos VeraGrid. |
| `dgs_parser.py` | Parser antiguo basado en tablas y conversión a circuito. | No es la entrada de `FileOpen`; no se encontraron importadores de esta implementación en el código revisado. |
| `veragrid_to_dgs.py` | Convierte dispositivos VeraGrid en registros DGS y coordina la exportación. | Es el camino inverso; no debe confundirse con una fase de importación. |

### 3.2 Lenguaje, gráficos y conexiones simbólicas

| Archivo | Responsabilidad actual | Observación |
|---|---|---|
| `dgs_graphical_interfaces.py` | Interpreta clases de conectores, ordinales de puertos y contratos de operadores gráficos. | Traduce convenciones del formato sin construir el circuito eléctrico. |
| `dgs_graphical_routing.py` | Resuelve pertenencia a ámbitos, nodos seleccionados y rutas mediante `BlkFrom`/`BlkGoto` y referencias gráficas. | Se ocupa del alcance de una conexión, no del valor físico de una señal. |
| `dgs_dynamic_connections.py` | Construye el mapa de declaraciones, conexiones, grupos de identidad, productores, alias y diagnósticos por ocurrencia. | Es la separación más clara entre inspección del origen y ejecución simbólica: no construye los `Block` finales. |
| `dgs_variable_bindings.py` | Registra qué `Var` implementa cada declaración; aplica conexiones mediante `VarFactory`, sustituye referencias y reconstruye diccionarios cuyas claves han cambiado de UID. | Hace más que almacenar correspondencias: también participa en decisiones sobre entradas conectadas y retenidas. |
| `dgs_to_blocks.py` | Interpreta DSL, crea expresiones simbólicas, materializa macros y operadores, organiza condiciones iniciales, construye bloques, subgrafos, catálogos y diagramas de bloques. | Acumula varias fases que podrían tener fronteras internas más explícitas. |
| `dgs_cartesian_rotation.py` | Simplifica transformaciones privadas entre coordenadas cartesianas y polares dentro de un modelo construido. | Es una transformación del modelo simbólico, no lectura de texto. |
| `dgs_lookup_arrays.py` | Construye expresiones de interpolación para tablas de consulta. | Responsabilidad pequeña y delimitada. |

### 3.3 Conversión y coordinación

| Archivo | Responsabilidad actual | Observación |
|---|---|---|
| `dgs_to_veragrid.py` | Convierte la red estática, equipos y catálogos y coordina toda la importación dinámica. | Combina traducción eléctrica por familias y coordinación global; ronda las 9.700 líneas. |
| `dyn_dgs_parser.py` | Mantiene el contexto de importación dinámica y ejecuta preparación RMS, topología, enlaces de actuadores, interruptores, mediciones y eventos. | Además contiene una segunda implementación de `DgsCircuit` y funciones de lectura/escritura que no deberían pertenecer al coordinador dinámico. |
| `dynamic_models/dynamic_model_import.py` | Construye raíces, selecciona hosts, crea y registra plantillas, las instala, administra particiones y mediciones y expone operaciones de catálogo y selección. | Es otro coordinador amplio, de unas 5.100 líneas, que comparte responsabilidades con `DynDgsParser`. |
| `dynamic_models/__init__.py` | Inicializador del subpaquete. | Sin responsabilidad operativa relevante en su cuerpo actual. |
| `dgs_import_metadata.py` | Conserva evidencia temporal de importación por UID de bloque y proporciona asignación de plantillas con limpieza ante rechazo. | Separa metadatos de las ecuaciones, aunque combina ese almacenamiento con un servicio de asignación de modelos. |
| `dynamic_models/dgs_dynamic_association.py` | Representa procedencia y asociaciones DGS mediante dispositivos no físicos y sus propiedades persistentes. | También conserva `DgsDynamicAssociationRecord`, sin consumidores detectados en la revisión. |

### 3.4 Equipos y leyes físicas

| Archivo | Responsabilidad actual | Observación |
|---|---|---|
| `dynamic_models/dgs_native_model_workflow.py` | Detecta equipos nativos, elige constructores y ensambla equipo y control; verifica comandos y reconcilia almacenamiento de señales. | Es un ensamblador con conocimiento del origen y de la estructura ejecutable. |
| `dynamic_models/dgs_adapter_block_from_native_dgs.py` | Construye modelos nativos de máquinas y convertidores y adapta sus parámetros y convenciones a ecuaciones VeraGrid. | Agrupa varias familias físicas y cálculos de parámetros; no es solo un adaptador de nombres. |
| `dynamic_models/dgs_native_machine_parameters.py` | Extrae y adapta datos de máquina DGS al contrato usado por el constructor de máquina. | Frontera útil entre datos de PowerFactory y ecuaciones. |
| `dynamic_models/dgs_vsc_interfaces.py` | Define adaptaciones de interfaz de convertidores: señales dq, polares, modulación y potencias de polos DC. | Evita repetir convenciones de VSC en los ensambladores. |
| `dynamic_models/dgs_load.py` | Construye la ley RMS de carga a partir de las opciones y parámetros nativos. | Valida el contrato de carga antes de construir sus expresiones. |
| `dynamic_models/dgs_genstat_protection.py` | Añade la protección de tensión del generador estático. | Comportamiento físico específico y acotado. |
| `dgs_asm.py` | Construye el modelo RMS de máquina asíncrona soportado y valida sus opciones y bases. | Hace un trabajo semejante al de constructores situados en `dynamic_models`, pero vive fuera de esa carpeta. |
| `dgs_shunt_admittance.py` | Reduce los circuitos R/L/C de shunt a admitancia y convierte sus unidades. | Se reutiliza desde conversión estática y construcción dinámica, una separación conveniente. |
| `dgs_shunt_controller.py` | Construye e instala el control integrado de pasos de shunt, incluyendo medición y lógica temporal. | Añade modelos y conexiones después de preparar el resto de la red RMS. |
| `dgs_complete_injection.py` | Compone una plantilla de inyección importada con su representación interna DC. | Es composición de modelos, no parsing. |

### 3.5 Preparación, mediciones, particiones y eventos

| Archivo | Responsabilidad actual | Observación |
|---|---|---|
| `dgs_rms_preparation.py` | Selecciona modelos RMS por defecto, prepara buses y energía DC, referencias de frecuencia y conducción de interruptores. | Hay funciones de preparación y enlace con implementaciones paralelas en `DynDgsParser`. |
| `dgs_rms_measurement_binding.py` | Proporciona resolución de buses, cubículos y terminales; expresiones y bases de tensión/corriente/potencia; alias nativos; retirada de propiedad provisional y traducción de bloques canónicos a instancias. | Es un módulo de helpers compartidos, de unas 1.500 líneas. Ya no coordina una fase tardía ni construye PLL. El materializador de `DynamicModelImport` construye los bloques y utiliza el constructor genérico de PLL. |
| `dgs_shared_instance_binding.py` | Identifica el propietario de una instancia DSL compartida y enlaza los consumidores de otras raíces con sus salidas finales. | Evita crear una copia ejecutable por cada raíz lectora. La resolución utiliza FID y propiedad por `fold_id`; el enlace final necesita las instancias instaladas. |
| `dgs_logical_actuator_binding.py` | Infiere topología de actuadores lógicos y prepara planes físicos de ramas y semillas. | El enlace final lo ejecuta el método de `DynDgsParser`, que importa helpers privados de este módulo. |
| `dynamic_models/dgs_model_partition.py` | Reparte slots entre hosts físicos, relaciona variables de plantillas e instancias y crea interconexiones y diagramas entre particiones. | Mezcla análisis de propiedad, conexión simbólica y presentación del diagrama. |
| `dgs_events.py` | Define declaraciones de eventos, categorías, adaptadores, campos y normalización de su configuración. | Es la representación de origen compartida; no ejecuta el solver RMS. |
| `dgs_discrete_event.py` | Valida y selecciona los comandos de apertura/cierre soportados a partir de la declaración común. | No crea una segunda representación completa de eventos. |
| `dgs_event_import.py` | Resuelve el ámbito y destino de eventos sobre las instancias finales y construye eventos VeraGrid y lógica asociada. | Puede interpretar declaraciones para llamadores que entren antes de compilar las definiciones. |
| `dgs_schematic_import.py` | Implementa reconstrucción de esquemas eléctricos, geometría, rutas y subestaciones. | No se encontró una conexión desde la ruta principal ni importadores del módulo; no debe describirse como una fase activa de `FileOpen`. |

## 4. Cómo se interpreta el lenguaje DSL

En `dgs_to_blocks.py` hay varias operaciones distintas:

1. Normalización de comentarios, continuaciones y separación de sentencias.
2. Clasificación de asignaciones, estados, inicialización, metadatos y operaciones procedurales.
3. Interpretación de expresiones mediante `DgsExpressionParser`, que hereda de `ast.NodeVisitor`.
4. Construcción de `ParsedDgsBlockDefinition`, con símbolos y expresiones de una definición.
5. Aplicación de parámetros de `ElmDsl`, referencias de macros y tablas de consulta.
6. Expansión de ocurrencias de `BlkRef` y construcción de instancias con símbolos propios.
7. Materialización de bloques y conexión con operadores gráficos.

Los métodos `visit_*` del parser son puntos de entrada de despacho de `ast.NodeVisitor`. Que no aparezca una llamada explícita a `visit_Name` no significa que ese método no se ejecute.

Las definiciones pueden compartirse entre instancias; las variables ejecutables de dos ocurrencias no deben compartirse accidentalmente. Esta diferencia explica la necesidad de tablas de sustitución, rutas de instancia y fábricas de variables.

El archivo también contiene informes de soporte, selección de subgrafos, generación de catálogos y políticas de inicialización. Por ejemplo, `_initialize_circular_state_at_equilibrium` puede reemplazar una inicialización circular por el equilibrio afín de un estado. Esa operación es una decisión semántica sobre el modelo, distinta de reconocer sintaxis DSL.

**Frontera que convendría explicitar:** interpretar qué significa una declaración de PowerFactory y decidir cómo resolver una condición inicial circular son responsabilidades relacionadas, pero diferentes. Hoy se encuentran dentro del mismo módulo de materialización.

## 5. Quién decide y quién aplica las conexiones

### 5.1 Conexiones declaradas en el origen

`DgsDynamicConnectionMap` se construye a partir de los registros, sin depender de los `Block` ejecutables. Conserva relaciones de cables, rutas, alias y slots, categorías de variables y evidencia de productores.

Esta capa debe responder preguntas como: «¿qué declaraciones representan una misma señal en esta ocurrencia?» o «¿hay un productor declarado?». No debería depender de que se haya creado primero la plantilla del dispositivo destino.

### 5.2 Correspondencia con variables ejecutables

`DgsVariableBindings` registra las variables que van apareciendo al construir los bloques. `apply_connections` usa `VarFactory` y operaciones sobre los bloques para propagar identidades y actualizar correspondencias.

La aplicación no es una operación puramente consultiva. Puede sustituir variables, retirar almacenamiento provisional de un consumidor y reconstruir diccionarios cuyas claves dependen del UID.

### 5.3 Conexiones que requieren modelos instalados

No todas las conexiones pueden terminar durante la expansión DSL:

- Una medida puede necesitar el bus físico, su modelo RMS o la potencia de una rama ya convertida.
- Una partición necesita relacionar variables de una plantilla con las variables nuevas de su instancia.
- Un evento necesita apuntar a la instancia que realmente se va a simular.
- Un control remoto necesita el objeto de red definitivo.

Por tanto, **la arquitectura actual permite y utiliza conexiones después de construir bloques**. También las aplica después de instanciar plantillas. Exigir que no se cree ningún `Block` antes de conectar todo no describe el funcionamiento real y no resolvería las dependencias de equipos todavía no instanciados.

La condición necesaria es otra: cada fase debe conservar la identidad y propiedad de las señales y actualizar todas las expresiones y diccionarios afectados antes de publicar el modelo como terminado.

### 5.4 Construcción única de los medidores nativos RMS

La identificación y la materialización están en `DynamicModelImport`, con helpers de fuente y expresiones en `dgs_rms_measurement_binding.py`:

```text
Raíz con un equipo
    _convert_single_direct_root
        -> _collect_native_dgs_rms_measurement_specs
        -> _build_dgs_direct_runtime_template
            -> _add_required_dgs_rms_measurements
                -> _materialize_native_dgs_rms_measurements
            -> ensamblar el equipo nativo

Raíz con varios equipos
    _convert_partitioned_root
        -> asignar los slots a sus propietarios físicos
        -> _collect_native_dgs_rms_measurement_specs
        -> _materialize_native_dgs_rms_measurements
        -> colocar cada medidor en su partición propietaria
        -> ensamblar los equipos nativos
```

`_collect_native_dgs_rms_measurement_specs` recorre los slots y sus conexiones, identifica `StaVmea`, `StaImea`, `StaPqmea`, `ElmPhi` y slots de PLL, resuelve consumidores concretos y produce `_DgsRmsMeasurementSpec`. Agrupa las ocurrencias compatibles del mismo medidor y conserva las rutas donde deben registrarse sus salidas. Todavía no construye el bloque de medida.

`_materialize_native_dgs_rms_measurements` construye los bloques ejecutables. Para tensión, corriente y potencia declara salidas, ecuaciones algebraicas, `init_eqs` y `post_init_seed_eqs`. Para un `ElmPhi` dinámico utiliza `build_rms_phase_locked_loop_block`, situado fuera del módulo DGS en las plantillas RMS de medidores. Retira la propiedad provisional de los consumidores sustituidos y registra las salidas reales en `DgsVariableBindings`.

Las dos rutas comparten el materializador nativo; no son idénticas en todo su recorrido. La raíz de un equipo pasa por `_add_required_dgs_rms_measurements`, que además puede construir mediciones terminales para entradas físicas tipadas que no haya cubierto un medidor nativo. La ruta particionada distribuye los medidores nativos directamente entre sus controles. Esta diferencia debe conservarse visible al seguir unificando código.

Los bloques son definitivos en cuanto a sus ecuaciones, aunque algunas variables que leen aún necesiten conectarse a la instancia física final. Una variable de conexión pendiente no equivale a un medidor provisional con una ecuación ficticia.

Esta unificación se refiere a los medidores nativos de los `ElmComp`. Los controles integrados de shunt siguen incorporando su entrada de tensión controlada y su conexión local o remota dentro de su propia instalación; no materializan de nuevo uno de esos medidores nativos.

### 5.5 Fuentes remotas y conexión automática al bus local

La selección de una fuente nativa utiliza los FID del bus o del cubículo, su equipo y el ordinal de terminal; no se deduce únicamente del nombre `Vm` o `Va`. `_resolve_cubicle_source` rechaza ordinales incompatibles con el tipo de equipo antes de construir expresiones.

Hay dos tratamientos diferentes:

| Señal | Representación actual | Quién la conecta |
|---|---|---|
| Terminal local probado del equipo, por ejemplo `Vmt`/`Vat` de un VSC. | Entrada física con `VarPowerFlowReferenceType` y referencia local explícita en la especificación. | La asignación de plantilla y las utilidades comunes de conexión a red. |
| Señal de otro bus o equipo. | Alias sin `VarPowerFlowReferenceType`, con conexión explícita de red registrada en `VarFactory`. | La conexión con su fuente exacta y la propagación de UID. |

`_bind_native_meter_network_expression` crea esos alias remotos y registra sus enlaces con las variables de origen. `_apply_composite_child_interface_if_missing` excluye las entradas marcadas `network_conn` al sintetizar la interfaz pública de la raíz. Pueden seguir siendo entradas del medidor hijo, sin convertirse en terminales locales del equipo propietario.

**Excluir una entrada solo de `external_mapping` no basta como regla general.** Las utilidades comunes de conexión también recorren `in_vars` y sus referencias físicas. El tratamiento actual combina la ausencia de referencia local en el alias remoto, su conexión explícita y la exclusión de la interfaz sintetizada.

Al duplicar una plantilla entre fábricas, `_assign_dgs_direct_template` reproduce las conexiones de red de las entradas copiadas. Así la instancia conserva la fuente remota elegida durante la construcción, en lugar de volver a decidir qué bus debe medir.

### 5.6 Extremos físicos pendientes y vida de `_DgsMeasurementSource`

Una medición de corriente o potencia puede necesitar P/Q de un equipo cuyo modelo RMS aún no esté instalado. `_measurement_source_model(device)` expone una interfaz temporal con variables estables para esas magnitudes:

- Para VSC: `Pt` y `Qt`.
- Para otras ramas: `Pf`, `Qf`, `Pt` y `Qt`.
- Para inyecciones: `P` y `Q`.

Por cada pareja `(idtag del equipo, referencia física)` conserva un `_DgsMeasurementSource` en `DynamicModelImport._measurement_sources`. El registro contiene el equipo, la referencia y una variable intermedia de la fábrica del circuito. Las peticiones posteriores reutilizan ese extremo. El `Block` que devuelve el helper sirve como interfaz para construir expresiones; no se añade como otro equipo o medidor al árbol ejecutable.

```text
variable física definitiva del equipo fuente
    -> variable intermedia de _DgsMeasurementSource
    -> alias de entrada del medidor
    -> ecuaciones del medidor y consumidores
```

Las flechas indican propagación de identidad desde la fuente hacia los consumidores. No representan cuatro incógnitas numéricas independientes.

`connect_measurement_sources()` recorre los registros, busca cada referencia en `source.device.rms_model.external_mapping` y llama a `VarFactory.add_connection` con las dos variables existentes. **No crea variables, medidores o ecuaciones, ni vuelve a resolver la topología.** Cuando la referencia física aún no existe, no registra ese enlace en esa llamada. Tampoco emite por sí mismo un diagnóstico ni elimina el registro pendiente.

El diccionario no se vacía al terminar una conexión. Vive mientras viva el importador, que pertenece al parser dinámico. En la apertura normal el resultado devuelto es `MultiCircuit`, no el parser: los registros quedan liberables al desaparecer ese contexto. Si un llamador conserva el parser, conserva también esos registros. No forman parte del circuito o de las plantillas y no se serializan; las variables y sus identidades conectadas sí pertenecen al modelo y a la fábrica.

### 5.7 Conexiones finales e instancias DSL compartidas

`connect_measurement_sources()` tiene tres puntos de llamada en el recorrido actual:

1. Al terminar la asignación de plantillas y las máquinas nativas sin controlador.
2. Dentro de la finalización de cada raíz particionada, antes de copiar el modelo terminado hacia su plantilla.
3. En `complete_model_references`, después de preparar los modelos RMS restantes y de las envolturas opcionales de inyección completa.

Esto repite recorridos por todos los extremos registrados, incluso los ya conectados. `VarFactory.add_connection` evita añadir de nuevo el mismo registro de conexión, pero reproduce la identidad efectiva de la fuente. No debe confundirse esa repetición con una segunda construcción de medidores. Tampoco se pueden retirar todas las llamadas como si fueran equivalentes: entre ellas aparecen modelos físicos o cambian las instancias, y las particiones guardan una copia de su grafo.

`bind_dgs_shared_instances` resuelve otra responsabilidad. Una instancia `ElmDsl` puede aparecer en slots de varios `ElmComp`: su propietario construye el bloque y las otras raíces leen sus salidas. El módulo `dgs_shared_instance_binding.py` clasifica la propiedad con `fold_id` y el cableado de entrada; después traduce los bloques a sus instancias definitivas y conecta a los lectores. Es un enlace entre instancias compartidas, no una reconstrucción de mediciones.

## 6. Ciclo de vida de inicialización y parámetros retenidos

[`DgsGraphicalInitialization`](../../src/VeraGridEngine/IO/dgs/dgs_to_blocks.py) conserva condiciones pendientes como secuencias de pares, en lugar de introducirlas todas inmediatamente en diccionarios con claves `Var` cuyo UID todavía puede cambiar.

En el ensamblaje directo de una raíz se observa este orden:

```text
Construir símbolos y bloques de cada ocurrencia
    -> registrar variables y condiciones pendientes
    -> identificar entradas que conservan su valor inicial
    -> aplicar conexiones del mapa
    -> adjuntar los hijos a la raíz
    -> materializar event_dict e init_eqs con variables canónicas
    -> validar bindings y retirar declaraciones estructurales innecesarias
```

Esto materializa la inicialización después de aplicar las conexiones conocidas de la expansión DSL. El ensamblaje nativo de la plantilla todavía puede añadir equipos, medidores y sustituciones; posteriormente la instanciación y los enlaces físicos pueden propagar otros UID. No es una congelación definitiva de toda la importación.

La decisión de almacenamiento se reparte actualmente entre varios sitios:

| Decisión o transformación | Implementación |
|---|---|
| Determinar si una entrada tiene una fuente conectada. | `DgsVariableBindings.connected_input_names`. |
| Convertir una entrada inicializada sin fuente pública en valor retenido. | `_internalize_initialized_dgs_slot_inputs`, en `dgs_to_blocks.py`. |
| Elegir objetos canónicos para claves y operandos. | `DgsGraphicalInitialization.materialize`. |
| Sustituir valores provisionales por mediciones reales. | `_materialize_native_dgs_rms_measurements`, usando `_remove_meter_target_fallback_ownership`. Ocurre durante la construcción de la plantilla. |
| Decidir comandos retenidos de equipos sin ciertos controladores. | `assemble_native_dgs_model`. |
| Eliminar conflictos entre parámetros retenidos y variables producidas. | `_reconcile_native_signal_storage`. |
| Relacionar identidades entre plantillas e instancias. | Duplicadores simbólicos y `dgs_model_partition.py`. |
| Conectar los extremos físicos de medidores ya construidos. | `connect_measurement_sources` y `VarFactory`, sin reclasificar parámetros ni añadir ecuaciones. |
| Evaluar numéricamente las condiciones iniciales. | Fuera de DGS: `Utils/Symbolic/explicit_initialization_symbolic.py` y preparación RMS. |

El fallo investigado de `voel` y `vuel` ilustra esta frontera. Los slots OEL/UEL existían en el esquema, pero no tenían equipo instanciado. Las señales debían conservar sus valores declarados. Además, las referencias dentro de `init_eqs` debían apuntar a las mismas identidades retenidas que `event_dict`.

Una coincidencia de UID efectivo durante el ensamblaje no bastaba si quedaban objetos con identidades estables diferentes que después se duplicaban por separado. La corrección de canonicalización evita esa separación, pero el caso demuestra por qué la coherencia de identidad debe ser un contrato de fase y no una suposición implícita.

La antigua promoción tardía `_promote_meter_dependent_startup_inputs` ya no existe. Las entradas retenidas se clasifican mediante el mapa, `_internalize_initialized_dgs_slot_inputs` y la reconciliación del ensamblaje nativo. Los tests de GenStat ejercitan ese recorrido y distinguen una referencia retenida derivada de una medición de los comandos que siguen teniendo productor y deben permanecer activos.

## 7. Plantillas, instancias y propiedad de los modelos

`DynamicModelImport` conserva fábricas de plantillas y un resultado de conversión compartido con `DynDgsParser`. Eso evita que el coordinador dinámico mantenga una segunda copia independiente de todos los índices.

La asignación directa de una plantilla no se limita a guardar un puntero. `_assign_dgs_direct_template` puede:

1. Duplicar el bloque desde la fábrica de origen a la del circuito.
2. Reproducir conexiones remotas de las entradas copiadas.
3. Publicar la plantilla mediante el setter del dispositivo, desactivando temporalmente la copia ordinaria para no duplicar dos veces.
4. Conectar el modelo copiado con las variables del bus.
5. Instalar el modelo RMS o EMT resultante y retirar una asignación rechazada.

Estas operaciones son necesarias en la implementación actual, pero revelan una frontera de instanciación poco explícita: parte del protocolo vive en el importador, otra en setters de dispositivos y otra en las utilidades de duplicación y conexión.

En las raíces particionadas hay un paso adicional. `_finalize_partitioned_root` copia los diagramas existentes, conecta las instancias mediante `connect_dgs_partitions`, conecta las fuentes físicas ya disponibles, reconstruye diccionarios afectados por UID y conexiones del diagrama y finalmente copia el modelo terminado hacia `part.template.block`. Conserva los bloques de medición instalados; no vuelve a recolectar especificaciones ni sustituye sus ecuaciones.

**Consecuencia:** la plantilla no es siempre una entrada inmutable de la que solo salen instancias. En esta ruta también recibe información del modelo instalado. Esto debe documentarse y probarse porque afecta a reutilización, persistencia y futuras reinstanciaciones.

## 8. Importación automática y catálogo de modelos

En `dynamic_model_import.py` conviven dos recorridos con objetivos diferentes:

| Recorrido | Entrada principal | Resultado esperado |
|---|---|---|
| Abrir un circuito DGS con dinámica. | `DynamicModelImport.convert_and_add_templates` y `apply_templates_to_devices`. | Modelos vinculados a los equipos del circuito. |
| Inspeccionar y seleccionar modelos para importar. | `build_dgs_dynamic_model_import_bundle` y `add_dynamic_import_selection_requests_to_circuit`. | Candidatos, selección por dominio, resolución de nombres/equivalencias y registro de plantillas. |

Compartir la interpretación de definiciones y la construcción de bloques es adecuado. Compartir un archivo de más de 5.000 líneas para descubrimiento, selección, adaptación física, enlace de mediciones, registro y activación dificulta saber qué operaciones son consultivas y cuáles modifican el circuito.

La mejora no sería crear otro parser para la GUI, sino mantener constructores comunes con servicios de coordinación distintos para catálogo y apertura completa de circuitos.

## 9. Problemas de estructura demostrables

### 9.1 Implementaciones paralelas de preparación y enlace

Existen simultáneamente estas operaciones:

| Operación | Ruta de la entrada principal | Otra implementación presente |
|---|---|---|
| Preparación general RMS. | `DynDgsParser.prepare_dgs_circuit_for_rms`. | `dgs_rms_preparation.prepare_dgs_circuit_for_rms`. |
| Preparación de un equipo RMS. | `DynDgsParser._prepare_dgs_rms_device`. | `_prepare_dgs_rms_device` en `dgs_rms_preparation.py`. |
| Eventos de interruptores. | `DynDgsParser.bind_dgs_switch_event_runtime`. | `bind_dgs_switch_event_runtime` en `dgs_rms_preparation.py`. |
| Topología de actuadores lógicos. | `DynDgsParser.prepare_dgs_logical_actuator_topology`. | Función homónima en `dgs_logical_actuator_binding.py`. |

No son meros wrappers que deleguen en una implementación común. Tienen cuerpos propios. Algunos tests llaman a las funciones libres, mientras la apertura de archivos utiliza los métodos.

**Riesgo concreto:** que un test valide una implementación que no es la ejecutada por `FileOpen`, o que un cambio se aplique a una de las dos y no a la otra. La divergencia ya es visible en selección de modelos, contabilidad de resultados y tratamiento de fuentes nativas.

### 9.2 Dos clases llamadas `DgsCircuit`

Hay una clase en `dgs_circuit.py` y otra al final de `dyn_dgs_parser.py`, junto con duplicados de lectura y escritura.

La ruta principal importa la de `dgs_circuit.py`. La segunda no aporta una responsabilidad dinámica diferente y contiene un contrato que ha divergido. Además, la anotación diferida `DgsCircuit` dentro de `dyn_dgs_parser.py` queda asociada al nombre definido en ese módulo, no necesariamente a la clase usada por el llamador.

No se afirma aquí que esto produzca por sí solo un fallo numérico. Sí es una ambigüedad real de representación, mantenimiento y tipado.

### 9.3 Tres niveles de coordinación con lógica operativa

`dgs_to_circuit`, `DynDgsParser` y `DynamicModelImport` coordinan etapas, pero también implementan decisiones de dominio.

- La entrada general decide orden, fallbacks, reintentos y comprobaciones específicas de equipos.
- `DynDgsParser` construye o selecciona modelos, modifica topología y enlaza comportamiento.
- `DynamicModelImport` descubre equipos, crea mediciones, ensambla física, registra plantillas, instala instancias y finaliza particiones.

El problema no es que haya tres clases o funciones. Es que no existe una separación sencilla entre «planificar una fase», «construir su resultado» y «modificar el circuito».

### 9.4 Propiedad de señales distribuida

El mapa de conexiones, los bindings, la materialización, el ensamblador nativo y el enlace de mediciones participan en decidir o corregir la propiedad de una señal.

`_reconcile_native_signal_storage` limpia declaraciones algebraicas que no deben sobrevivir junto con un parámetro retenido y mueve valores provisionales cuando hay un productor real. Es una defensa útil, pero también evidencia que la clasificación no queda cerrada en la fase donde se crean las variables.

Una responsabilidad centralizada no significa que un único archivo deba conocer todos los equipos. Significa que las reglas generales —productor único, valor retenido, alias y variable no resuelta— tengan un contrato común que los constructores de equipos alimenten con evidencia explícita.

### 9.5 Construcción de medidores unificada; coordinación de enlaces todavía distribuida

El problema descrito en la versión anterior de esta auditoría está resuelto para la ruta de medidores nativos RMS: no hay un segundo constructor tardío ni medidores provisionales que la finalización de particiones sustituya por otros. Las dos clases de raíz utilizan `_materialize_native_dgs_rms_measurements`.

Quedan tres aspectos de estructura que sí son actuales:

1. La raíz de un equipo combina materialización nativa y cobertura de entradas terminales en `_add_required_dgs_rms_measurements`; la particionada llama directamente al materializador nativo. Comparten las ecuaciones de medidores nativos, no toda la coordinación.
2. `connect_measurement_sources` se llama desde tres puntos y recorre en cada ocasión todo el registro. Se puede estudiar la reducción de trabajo repetido, respetando la disponibilidad de fuentes y las copias que guardan las particiones.
3. El registro de fuentes pendientes no distingue mediante un estado explícito las ya conectadas de las todavía ausentes. Su ausencia se tolera en esa función; los diagnósticos finales tienen otro alcance y no constituyen una comprobación específica de todos esos extremos.

La siguiente simplificación debería trabajar sobre el orden y la propiedad de los enlaces existentes, conservando la construcción única. No requiere reinstaurar un constructor tardío ni añadir una fase general de validación en cada importación.

### 9.6 Construcción del lenguaje y transformación del modelo mezcladas

`dgs_to_blocks.py` reúne parsing, interpretación, materialización, inferencia de inicialización, selección de subgrafos, catálogos y presentación de bloques. Su tamaño, unas 7.900 líneas, acompaña a una mezcla real de motivos de cambio.

Por ejemplo, añadir una función DSL, cambiar cómo se resuelve una macro y modificar una política de equilibrio inicial afectan al mismo módulo aunque sean decisiones distintas.

### 9.7 Diagnósticos que no equivalen a validación de ecuaciones

`DgsDynamicConnectionMap` distingue declaraciones de productores. En cambio, `_get_dgs_produced_uids`, utilizado por el informe final, considera suministrados los UID listados en `state_vars`, `algebraic_vars`, `out_vars` y `diff_vars`.

Por tanto, el informe puede considerar una señal producida por estar declarada en una colección, sin verificar que tenga una ecuación que la determine. También acepta entradas de interfaz o marcadas como conectadas a red según su contrato.

**Implicación:** un informe final sin advertencias no demuestra que el sistema de ecuaciones esté completo, que todas las expresiones iniciales utilicen identidades registradas ni que el problema RMS vaya a inicializarse. Estas comprobaciones deben distinguirse y tener evidencia propia.

### 9.8 Física e instalación del modelo distribuidas por familias

Las ecuaciones de máquinas y convertidores viven mayoritariamente en `dynamic_models`, pero las de máquina asíncrona están en `dgs_asm.py`, las de shunt en `dgs_shunt_controller.py` y parte de la selección física se realiza desde conversión estática y preparación RMS.

La ubicación por carpeta es un problema menor. Lo relevante es que una nueva familia debe entender varios protocolos de validación, construcción, registro e instalación. Conviene compartir ese protocolo conservando constructores físicos específicos.

### 9.9 Partición y presentación gráfica comparten módulo

`dgs_model_partition.py` decide propiedad de slots, relaciona variables entre plantilla e instancia, instala interconexiones y reconstruye diagramas.

El diagrama necesita conocer el resultado de la partición, pero no debería ser necesario modificar la lógica de propiedad o conexión para cambiar su presentación. La generación de conexiones gráficas puede consumir el resultado final como una proyección separada.

### 9.10 Rutas antiguas y APIs residuales

`dgs_parser.py` mantiene un camino alternativo que ya no usa la entrada principal. `dgs_schematic_import.py` contiene un importador amplio de esquemas sin llamada desde esa entrada. En asociaciones persisten representaciones y getters sin consumidores detectados.

Esto dificulta distinguir una capacidad activa de una implementación histórica o preparada para otra ruta. La ausencia de referencias dentro del repositorio no demuestra que una API pública carezca de usuarios externos; sí exige aclarar qué está soportado.

La limpieza de mediciones sí está completada. Ya no se definen ni se utilizan en los archivos Python de `src` y `trunk` los siguientes elementos:

- `bind_dgs_rms_measurements` y `DgsRmsMeasurementBindingReport`.
- `_build_pll_alias_expressions`, `_connect_meter_aliases` y `_get_veragrid_meter_output_names`.
- `_resolve_logical_actuator_current_source` y `_resolve_virtual_pll_voltage_source`.
- `_refer_vsc_pq_controls_through_measured_transformer`.
- `_retain_disabled_meter_targets` y `_promote_meter_dependent_startup_inputs`.
- `_get_physical_meter_terminal_side`; la comprobación de ordinales está en el resolvedor común de cubículos.

No deben incluirse otra vez como servicios activos ni como candidatos pendientes de eliminación. En cambio, `_translate_slot_blocks_to_runtime`, `_find_block_child_path` y `_resolve_block_child_path` siguen siendo necesarios para eventos o instancias compartidas, aunque ya no los utilice la antigua fase de mediciones.

Las herramientas de `trunk/power_factory_validation/dgs_contract_variants` también reflejan el cambio: la auditoría de propiedad inspecciona el modelo importado por producción y ya no ofrece el promotor histórico. La comparación de trayectorias importa por `dgs_to_circuit` y no intercepta una función de mediciones. Para un fallo incorporado desde el inicio requiere un shunt definido en el origen; el modo de intervención posterior se mantiene como diagnóstico histórico explícito, no como reproducción de la topología original.

## 10. Qué partes están bien separadas

La auditoría no justifica reescribir todo el importador. Hay decisiones que conviene conservar:

- Compartir el mismo `DgsCircuit` entre importación estática y dinámica evita lecturas y normalizaciones diferentes del mismo archivo.
- El mapa de conexiones se puede inspeccionar sin construir modelos VeraGrid.
- Las rutas de instancia evitan conectar macros distintas por coincidencia de nombre.
- Los parámetros de máquina tienen un paso de adaptación separado de la construcción de ecuaciones.
- Las plantillas genéricas, `Block`, `VarFactory` y el solver permanecen fuera del formato DGS.
- Las declaraciones de eventos se separan de la instalación de eventos sobre instancias definitivas.
- Los metadatos temporales tienen un propietario de importación y no se introducen indiscriminadamente como variables o parámetros numéricos del modelo.
- Los errores de una raíz pueden diagnosticarse sin impedir necesariamente importar otras raíces independientes.
- La materialización común de medidores nativos evita mantener ecuaciones diferentes para raíces de uno y varios equipos.
- Los alias remotos sin referencia local y las conexiones de fábrica separan el equipo que posee un medidor del equipo o bus que proporciona su señal.
- El propietario de una instancia DSL compartida la construye una vez; los lectores se conectan a sus salidas finales.

Las referencias de tipado protegidas con `TYPE_CHECKING` no deben confundirse con dependencias ejecutadas al importar. Esta actualización no presenta una comprobación exhaustiva de ciclos indirectos de imports fuera del paquete. En cualquier caso, la ausencia de ciclos no eliminaría el acoplamiento por mutación compartida: el orden de ejecución sigue siendo parte importante del contrato.

## 11. Reparto de responsabilidades propuesto

La propuesta es reducir propietarios y rutas duplicadas antes de crear más abstracciones o capas.

| Responsabilidad | Propietario lógico propuesto | Qué debería recibir y devolver |
|---|---|---|
| Leer y escribir DGS. | Un único lector/escritor y una única representación `DgsCircuit`. | Texto y registros; sin instalación de modelos. |
| Interpretar DSL. | Intérprete de definiciones compartido. | Definición fuente y representación simbólica por definición; sin modificar `MultiCircuit`. |
| Resolver identidades del origen. | Mapa de conexiones actual. | Registros y rutas; grupos, productores, alias y diagnósticos. |
| Construir ocurrencias de control. | Materializador de bloques. | Definiciones y conexiones resueltas; bloques y referencias pendientes explícitas. |
| Construir física por familia. | Constructores de equipos y adaptadores de parámetros. | Parámetros físicos validados; bloques e interfaces declaradas. |
| Canonicalizar y validar propiedad. | Un protocolo común de ensamblaje. | Bloques e interfaces; identidades coherentes, productor o retención explícitos. |
| Crear una instancia de plantilla. | Servicio de instanciación compartido con dispositivos. | Plantilla y fábrica destino; modelo, correspondencia de variables y bloques. |
| Construir medidores nativos. | Materializador común actual. | Especificaciones de origen y consumidores exactos; bloques definitivos y extremos físicos pendientes. Mantener la construcción única ya implementada. |
| Conectar referencias físicas finales. | Coordinación de enlaces de instancias sobre `VarFactory`. | Instancias y extremos existentes; conexiones con red, particiones y mediciones, sin reconstruir sus ecuaciones. |
| Registrar eventos. | Importador de eventos actual. | Declaraciones normalizadas y correspondencia final; eventos del circuito. |
| Coordinar apertura completa. | Un coordinador de importación de circuito. | Opciones y origen; circuito y resultado de fases. |
| Coordinar catálogo/selección. | Servicio de catálogo que use los mismos constructores. | Candidatos y selección; plantillas registradas y reporte. |
| Crear diagramas. | Proyección gráfica del resultado. | Bloques e identidades finales; diagramas, sin decidir propiedad numérica. |

No se propone otro sistema de identidades ni una segunda representación ejecutable paralela a `Block`. Deben utilizarse las identidades y fábricas existentes con contratos más explícitos.

## 12. Contratos entre fases: garantías actuales y aspectos pendientes

Los siguientes puntos describen las condiciones que deben preservar los constructores, duplicadores y enlaces. Algunos ya tienen mecanismos concretos, como las rutas de instancia, el materializador común de medidores o la reproducción de conexiones remotas. La lista no significa que todos falten ni propone añadir una nueva fase de validación general al importador. Su cumplimiento se comprueba mediante el diseño de esas operaciones y pruebas de los recorridos afectados.

### Al terminar la lectura

- Los registros conservan evidencia de campos ausentes frente a valores explícitos cuando esa diferencia cambia su interpretación.
- Los FID y referencias ambiguos se diagnostican; no se resuelven globalmente por nombre visible.
- El origen sigue siendo consultable sin depender de modelos destino.

### Al terminar una definición DSL

- Sus símbolos pertenecen a la definición o a un ámbito externo declarado.
- Las futuras ocurrencias no comparten por accidente variables ejecutables.
- Las sentencias no soportadas conservan contexto suficiente para explicar qué raíz no puede activarse.

### Al terminar el ensamblaje simbólico

- Una entrada tiene una fuente ejecutable, un valor retenido explícito o una dependencia pendiente identificada.
- Una salida virtual de un slot vacío no equivale a un productor físico.
- Una señal no tiene dos propietarios de almacenamiento incompatibles.
- Las referencias en ecuaciones, inicialización y parámetros usan la identidad canónica correspondiente.
- Las claves de diccionarios siguen siendo válidas después de cualquier propagación de UID.
- Cada medidor nativo construido tiene un propietario de bloque y salidas canónicas; una fuente física pendiente se representa con variables conectables, no con otro medidor de reemplazo.

### Al terminar la instanciación

- Cada variable propiedad de la plantilla tiene su correspondencia en la instancia.
- Se preservan las conexiones internas y se identifican las referencias externas que todavía deben enlazarse.
- Los índices de slots, eventos y metadatos apuntan al árbol correcto: plantilla o instancia, según su contrato.
- No se reutiliza una correspondencia obtenida por orden del árbol si el árbol ya ha cambiado sin actualizarla.
- Las entradas de mediciones remotas conservan sus enlaces explícitos y no adquieren una referencia que las vincule al bus local del propietario.

### Antes de publicar el circuito dinámico como listo

- Las referencias físicas y de partición pendientes están resueltas o se ha declarado el modelo no activable.
- Las expresiones de inicialización solo leen señales registradas o valores externos explícitos.
- Se distingue entre «declarado», «conectado», «determinado por ecuaciones» e «inicializable».
- Los diagramas se construyen a partir del modelo final y no determinan si una conexión numérica existe.

Estos contratos permiten conexiones tardías legítimas. Lo que impiden es modificar identidades después de una fase sin actualizar sus consumidores.

## 13. Orden recomendado de mejora

| Prioridad | Cambio | Evidencia que lo justifica | Verificación necesaria |
|---|---|---|---|
| Alta | Unificar preparación RMS y enlaces duplicados. | Funciones libres y métodos con cuerpos propios y llamadores distintos. | Que la entrada de `FileOpen` y las pruebas de integración ejecuten la misma implementación. |
| Alta | Establecer un contrato de canonicalización y propiedad por señal. | Caso de parámetros retenidos y referencias de inicialización con identidades separadas; varias fases corrigen almacenamiento. | Importación, duplicación, inicialización y perturbación con las mismas identidades registradas. |
| Alta | Hacer explícita la correspondencia plantilla-instancia. | Traducciones de árboles y reproducción de conexiones distribuidas entre importador, duplicadores y particiones. | Modelos repetidos, macros anidadas, varias instancias y señales compartidas entre equipos. |
| Media | Reducir los coordinadores a orden de fases y manejo de resultados. | Lógica física y de mediciones dentro de ambos coordinadores dinámicos y la entrada general. | Mismo resultado de importación sin repetir fases ni introducir modelos por defecto adicionales. |
| Media | Simplificar la coordinación de enlaces físicos conservando la materialización única de medidores. | Tres puntos de llamada recorren las fuentes registradas; las raíces de uno y varios equipos comparten materializador, pero no toda su coordinación. | Ambos órdenes de asignación, persistencia, fuentes remotas y conservación de los mismos bloques de medición. |
| Media | Separar comprobación de declaraciones de comprobación de ecuaciones e inicialización. | El informe final trata colecciones declaradas como fuentes disponibles. | Detectar una variable declarada sin fuente y una referencia inicial con UID ajeno. |
| Media | Aislar interpretación DSL, materialización y políticas de inicialización dentro del código actual. | Varios motivos de cambio en `dgs_to_blocks.py`. | Macros, parámetros por nombre, tablas, inicialización circular y bloques procedurales. |
| Baja | Retirar o identificar claramente representaciones y rutas antiguas. | Dos `DgsCircuit`, parser antiguo y esquema no integrado. | Buscar consumidores externos y comprobar los caminos públicos soportados antes de retirar APIs. |
| Baja | Separar generación de diagramas y homogeneizar ubicación de constructores físicos. | Presentación dentro de particiones y familias físicas en ubicaciones diferentes. | Que el resultado numérico no dependa de construir el diagrama. |

No conviene empezar trasladando archivos de carpeta sin cambiar quién ejecuta cada responsabilidad. Eso alteraría nombres y rutas manteniendo los mismos problemas de coordinación.

## 14. Pruebas existentes y alcance de su evidencia

Los siguientes recorridos existentes son relevantes para validar el comportamiento, no solo la estructura del código:

- `test_dgs_elmsym_disturbances.py`: propiedad de entradas AVR y simulación con perturbaciones.
- `test_dgs_v2_runtime.py`: importación de convertidores, conexión de PLL, inicialización y primer paso RMS.
- `test_dgs_slot_interface_fallback.py`: entradas de slots, señales conectadas y valores retenidos.
- `test_dgs_dynamic_connections.py`: mapa de identidades y relaciones del origen.
- `test_dgs_nested_graphical_blocks.py`: ocurrencias de macros y coherencia de variables dentro de jerarquías.
- `test_dgs_model_partition.py`: propiedad y conexión entre equipos de una raíz compartida.
- `test_dgs_shared_instance_binding.py`: propiedad única de instancias DSL compartidas, lectores entre equipos y persistencia.
- `test_dgs_native_workflow.py`: apertura por `FileOpen` y simulación RMS de los recorridos nativos V1/V2.
- `test_dgs_import_metadata.py` y `test_dgs_inputs_without_source.py`: coordinación real y evidencia de importación.
- Tests de eventos DGS y del contrato de parser dinámico: destino de los eventos, modelos y ramas activadas.
- Tests por familia física: parámetros y ecuaciones de máquinas, cargas, convertidores y shunts.

Los tests que invocan funciones libres de preparación no sustituyen una prueba de la ruta de `FileOpen` mientras esa ruta ejecute implementaciones diferentes.

También conviene comprobar persistencia y reapertura: una importación que funciona solo mientras conserva índices temporales o una fábrica de origen no demuestra que el modelo final sea autosuficiente.

La retirada de la fase antigua de mediciones se refleja en pruebas que utilizan la ruta actual:

| Prueba | Recorrido y garantía que comprueba |
|---|---|
| `test_imported_pll_preserves_output_ownership_after_copy_and_roundtrip` | Importa la PLL V2, copia y serializa su modelo y comprueba estados, consumidores y propiedad única de sus salidas. |
| `test_import_reports_current_meter_with_invalid_terminal` | Varía los ordinales de cubículos de convertidores y ramas y recorre las fases del parser; comprueba el diagnóstico y la ausencia de un medidor conectado al terminal incorrecto. |
| `test_import_rejects_duplicate_dynamic_root` | Comprueba el rechazo real de FID duplicados por el parser, no el informe de un enlazador retirado. |
| `test_import_reports_dynamic_root_without_physical_host` | Comprueba que no se activan plantillas sin equipo físico y que hay diagnósticos. |
| `test_import_keeps_meter_derived_setpoint_held_and_connected_commands_live` | Importa las variantes GenStat y distingue la referencia retenida `PFref` de los comandos producidos `PTOT_INV`/`QTOT_INV`. |
| `test_hvdc_vsc_converter_controls_use_configuration_not_solved_outputs` | Comprueba consignas configuradas con y sin importación dinámica; construir las mediciones no recalcula esas consignas. |
| `test_partition_measurements_keep_identity_and_remote_bus_after_assignment` | Asigna las particiones en ambos órdenes y comprueba que sobreviven los mismos bloques y salidas y que la medición remota conserva el bus fuente. |

Las primeras cuatro y la prueba de consignas viven en `test_dgs_dynamic_parser_contract.py`; la de GenStat está en `test_dgs_additional_runtime.py` y la de particiones en `test_dgs_model_partition.py`, dentro de `src/tests/FileFormats/PowerFactory`.

**Límite del ejemplo DFIG:** las pruebas de partición completan una copia temporal del export con `uk=10 %` y `Pcu=0` para los reactores de sus fuentes. Verifican conexiones, identidad e inicialización estructural; no certifican una trayectoria transitoria del DFIG original ni su importación completa cuando faltan parámetros nativos. La disponibilidad de datos físicos y la arquitectura de conexiones son cuestiones distintas.

Para esta actualización se revisaron las referencias a esas pruebas y las implementaciones que ejercitan; no se han vuelto a ejecutar. El siguiente comando es una referencia de ejecución para cambios de código posteriores, no un resultado nuevo de esta auditoría:

```bash
.myvenv/bin/python -m pytest src/tests/FileFormats/PowerFactory src/tests/RMS/test_dgs_v2_runtime.py src/tests/RMS/test_dgs_native_workflow.py -q --tb=short
```

## 15. Límites de las conclusiones

La presencia de dos implementaciones y de varias fases que modifican identidades es verificable en el código. Su coste exacto en errores o rendimiento requiere pruebas adicionales; no se atribuyen aquí fallos numéricos nuevos sin reproducirlos.

La eliminación de la fase tardía y la materialización común son hechos del código actual, no propuestas pendientes. La repetición de conexiones y los extremos no disponibles tampoco demuestran por sí solos una regresión: `connect_measurement_sources` no intenta evaluar las ecuaciones ni certificar la inicialización numérica.

No se afirma que toda conexión tardía sea un error, que todos los fallbacks sean incorrectos ni que un archivo grande de esquemas de datos deba dividirse solo por longitud. Las observaciones se apoyan en responsabilidades mezcladas, duplicación de comportamiento y contratos de fase insuficientemente explícitos.

La mejora de mayor impacto sería que cada señal tenga un propietario y una correspondencia plantilla-instancia claros, y que la ruta principal y los tests utilicen los mismos servicios de preparación y enlace. Esa base permitiría simplificar los coordinadores y separar los demás motivos de cambio de forma gradual.
