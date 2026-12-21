# Organización del código en módulos

## Objetivo
El archivo `registro.py` creció hasta contener funciones con responsabilidades
muy distintas: datos fijos, reglas del laboratorio, interacción con el usuario,
presentación y menú. Separarlas en módulos permite encontrar cada cosa más rápido,
modificar una parte sin afectar a las demás, y probar las reglas del laboratorio
de forma independiente.

## Criterio de separación
Cada módulo agrupa funciones con una misma responsabilidad. La pregunta principal
para decidir dónde va una función es si usa `input`, `print` o ninguno de los dos,
considerando también las funciones que llama.

## Módulos

| Archivo | Responsabilidad | Contenido |
|---|---|---|
| `constants.py` | Datos fijos del laboratorio | CATALOGO_CLIENTES, CATALOGO_ANALISIS, ESTADOS_POSIBLES, ESTADOS_CANCELABLES, ESTADOS_EN_ORDEN, RUTA_DATOS, OPCIONES_QUE_MODIFICAN |
| `exceptions.py` | Tipos de error propios del laboratorio | ErrorLaboratorio, ErrorEstado, ErrorValor, ErrorNoEncontrado, ErrorDuplicado, ErrorIntegridad |
| `models.py` | Representar los datos del laboratorio y proteger sus reglas | Clases `Analisis` (resultado protegido, propiedad `fuera_especificacion`, `a_diccionario`, `desde_diccionario`) y `Muestra` (estado y análisis protegidos; métodos `agregar_analisis`, `avanzar_estado`, `cancelar`, `registrar_resultado`, `tiene_resultados_pendientes`, `a_diccionario`, `desde_diccionario`), numero_de_id (funcion del módulo) |
| `lab_rules.py` | Reglas que trabajan con datos simples, sin estado propio | generar_id, validar_muestra, normalizar_codigo, unidad_desde_opcion, codigo_ya_agregado, agrupar_por_estado |
| `inputs.py` | Pedir datos al usuario | pedir_entero, pedir_muestra_existente, elegir_codigo, elegir_unidad, pedir_analisis_catalogo, pedir_analisis, pedir_datos_muestra |
| `formatters.py` | Mostrar información en pantalla | TEXTOS_EN_BASE_A_RESULTADOS, listar_muestras, mostrar_errores, mostrar_menu, pausar, mostrar_alerta_cuarentena |
| `controllers.py` | Coordinar cada opción del menú | opcion_agregar_muestra, opcion_listar_muestras, opcion_buscar_muestra, opcion_cambiar_estado, opcion_registrar_resultado, opcion_listar_fuera_de_norma |
| `sample_data.py` | Muestras de ejemplo para pruebas | muestras_de_ejemplo, muestras_de_ejemplo_ampliadas |
| `storage.py` | Guardar y cargar los datos en la base SQLite | conectar, guardar_muestras, cargar_muestras, contar_muestras |
| `crear_datos_ejemplo.py` | Herramienta de desarrollo: guarda las muestras de ejemplo en la base, solo si todavía no tiene muestras | (script) |
| `migrar_json_a_sqlite.py` | Herramienta de una sola vez: pasa las muestras de un archivo JSON antiguo a la base SQLite | migrar (script) |
| `registro_muestras.py` | Representar el registro completo de muestras y su archivo | Clase `RegistroMuestras` (muestras, cuarentena y ruta protegidas; `desde_archivo`, `guardar`, `agregar_muestra`, `siguiente_numero_de_id`, `buscar`, `fuera_norma`) |
| `main.py` | Punto de entrada del programa | main |

## Criterio: qué va dentro de una clase y qué queda fuera
Para decidir dónde ubicar cada función, la pregunta principal es: ¿quién debería saber hacer esto?

- **Dentro de la clase** van las operaciones que trabajan con los datos de un solo objeto: la muestra sabe en qué estado está, qué análisis tiene y si puede avanzar; el análisis sabe su resultado y si está fuera de especificación. También van dentro las reglas que nunca deben poder saltarse, como no liberar una muestra con resultados pendientes, para que vivan junto al dato que protegen.
- **Fuera de las clases**, en `lab_rules.py`, quedan las funciones que no necesitan recordar nada entre llamadas: validar datos con los catálogos, normalizar lo que escribe el usuario o agrupar cualquier lista de muestras por estado.

Las operaciones sobre la colección completa (agregar con id, buscar, listar fuera de norma, calcular el siguiente id y guardar) viven en la clase `RegistroMuestras`, que tiene una responsabilidad clara: administrar el registro de muestras y su archivo. Así se evita una única clase que concentre todo el sistema.

## Decisiones sobre casos dudosos
- `TEXTOS_EN_BASE_A_RESULTADOS` va en `formatters.py` y no en `constants.py`,
  porque define cómo se muestra la información y no una regla del laboratorio.
- `normalizar_codigo` y `unidad_desde_opcion` van en `lab_rules.py` porque no usan
  `input` y tienen pruebas automáticas, aunque su propósito es interpretar lo que
  escribe el usuario.
- `pausar` va en `formatters.py`: usa `input`, pero no pide un dato, solo detiene
  la pantalla para que el usuario lea.
- Las muestras de ejemplo van en un archivo propio porque no son parte del
  sistema real; solo se usan para probar.

## Regla de dependencias
Cada módulo solo puede importar de los módulos que están más abajo en esta lista:

1. `main` importa de `controllers`, `formatters`, `registro_muestras`, `constants` y `exceptions`.
2. `crear_datos_ejemplo` importa de `sample_data`, `storage` y `constants`.
3. `migrar_json_a_sqlite` importa de `storage`, `models` y `exceptions`.
4. `controllers` importa de `inputs`, `formatters`, `lab_rules` y `exceptions`.
5. `inputs` importa de `formatters`, `lab_rules` y `constants`.
6. `formatters` importa de `constants`.
7. `registro_muestras` importa de `storage`, `lab_rules` y `models`.
8. `sample_data` importa de `models`, `constants` y `exceptions`.
9. `storage` importa de `models` y `exceptions`.
10. `lab_rules` importa de `constants`.
11. `models` importa de `constants` y `exceptions`.
12. `constants` no importa de ningún módulo del proyecto.
13. `exceptions` no importa de ningún módulo del proyecto.


`registro_muestras` tiene su propio módulo porque usa `storage`, `lab_rules` y `models` a la vez; si viviera dentro de alguno de ellos, se formaría un ciclo de importaciones. `controllers` e `inputs` usan el registro sin importarlo: lo reciben como parámetro y solo llaman a sus métodos.

Las reglas del laboratorio nunca dependen de la interacción ni de la presentación.
Así se evitan importes circulares, y las reglas pueden reutilizarse aunque cambie
la forma de interactuar con el usuario, por ejemplo con una interfaz web.

## Idioma
Los nombres de los archivos están en inglés, siguiendo una convención común en la
industria, mientras que las funciones y variables se mantienen en español.