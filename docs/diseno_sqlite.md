# Diseño de la persistencia con SQLite

## Objetivo
Reemplazar el archivo JSON por una base de datos SQLite como forma de guardar
las muestras. Con JSON, cada guardado reescribía el archivo completo, un corte
a mitad del guardado podía dejarlo dañado o vacío, y varias personas no podían
trabajar al mismo tiempo sin pisarse. SQLite guarda los cambios dentro de
transacciones (se guardan completos o no se guardan), permite consultar los
datos con SQL y prepara el proyecto para una futura interfaz web.

SQLite viene incluido con Python (`sqlite3`) y toda la base vive en un solo
archivo, `muestras.db`, por lo que no requiere instalar ni administrar un servidor.

Lo que cambia es solo dónde y cómo se guardan los datos (`storage.py`). Las
reglas del laboratorio siguen en las clases `Muestra` y `Analisis`.

## Tablas

**muestras**

| Columna | Tipo | Reglas |
|---|---|---|
| id_muestra | TEXT | PRIMARY KEY |
| descripcion | TEXT | NOT NULL |
| cliente | TEXT | NOT NULL |
| estado | TEXT | NOT NULL |
| fecha_ingreso | TEXT | NOT NULL, formato ISO (AAAA-MM-DD) |

**analisis**

| Columna | Tipo | Reglas |
|---|---|---|
| id_muestra | TEXT | NOT NULL, FOREIGN KEY a muestras |
| codigo | TEXT | NOT NULL |
| nombre | TEXT | NOT NULL |
| norma | TEXT | NOT NULL |
| unidad | TEXT | NOT NULL |
| limite | INTEGER | NOT NULL, CHECK (limite >= 0) |
| resultado | INTEGER | CHECK (resultado >= 0); NULL mientras no se registra |

La clave primaria de `analisis` es compuesta, `(id_muestra, codigo)`: una
muestra no puede tener el mismo análisis repetido.

Los nombres de las columnas son los mismos que las claves de `a_diccionario()`,
para pasar de una fila a un diccionario sin traducir nombres.

`fuera_especificacion` no se guarda: se calcula a partir del resultado y el
límite. Guardarlo podría dejarlo desactualizado al corregir un resultado.

`cliente` es texto y no número, para conservar los ceros a la izquierda
(`"0044"`). La fecha usa formato ISO porque, ordenada como texto, coincide con
el orden cronológico.

La revisión de las relaciones (`PRAGMA foreign_keys = ON`) está desactivada por
defecto en SQLite, por lo que se activa en cada conexión.

## Qué revisa la base y qué no
La base rechaza por sí misma los ids repetidos, los datos obligatorios vacíos,
los límites y resultados negativos, y los análisis de muestras que no existen.

No revisa:
- que el id tenga el formato `M-0000`,
- que el estado sea uno de los estados válidos,
- que el cliente exista en el catálogo,
- los tipos con rigor: SQLite es flexible y puede guardar un texto en una
  columna INTEGER.

Además, la base puede modificarse desde fuera del programa, con otras herramientas.

Las reglas de estados y del formato del id no se agregan a la base con `CHECK`
para no duplicar en SQL listas que ya viven en `constants.py`. El cliente no se
valida al cargar porque es una regla de negocio que puede cambiar en el tiempo
(un cliente que deja el catálogo no vuelve inválidas sus muestras antiguas).

## Cuarentena
Por lo anterior, se mantiene la cuarentena. Al cargar, cada muestra pasa por
`Muestra.desde_diccionario`, igual que con JSON; las que no pasan la validación
quedan en cuarentena, sin modificar, y se muestra la alerta en el menú.

Los análisis cuyo `id_muestra` no corresponde a ninguna muestra (huérfanos)
también van a cuarentena. Su id queda reservado como el de cualquier registro en
cuarentena, porque probablemente esa muestra existió y reutilizar el id podría
mezclar datos de dos muestras distintas.

Un registro en cuarentena se corrige fuera del programa, directamente en la base
(por ejemplo, con DB Browser for SQLite). En la siguiente carga, si ya es válido,
se carga como una muestra normal.

## Cargar
Se hacen dos consultas separadas, en lugar de un `LEFT JOIN`:

1. Todas las muestras: por cada fila se arma un diccionario con
   `"analisis": []`, guardado por `id_muestra`.
2. Todos los análisis: cada uno se agrega a la lista de su muestra.
3. Cada diccionario, ya completo, se convierte con `desde_diccionario`.

Los diccionarios se arman completos antes de crear los objetos porque
`desde_diccionario` necesita la lista de análisis para validarla, y porque una
muestra confirmada o liberada ya no acepta `agregar_analisis`.

Así, todo lo que viene después del paso 3 (validación y cuarentena) es el mismo
código que con JSON. Las filas se leen por nombre de columna usando
`conexion.row_factory = sqlite3.Row`.

## Guardar
`guardar_muestras` hace un *upsert* (insertar o actualizar) de cada muestra y de
cada uno de sus análisis, y nunca borra filas:

    INSERT INTO ... VALUES (...)
    ON CONFLICT (...) DO UPDATE SET ...

Se eligió esta forma porque:
- `guardar` no necesita saber qué cambió, así que `main`, los controladores y
  `RegistroMuestras` siguen igual;
- las reglas del laboratorio nunca borran datos (una muestra se cancela, no se
  elimina, y los análisis solo se agregan), así que insertar o actualizar cubre
  todos los casos;
- las filas en cuarentena no se tocan, porque no están entre las muestras del
  registro.

Todo el guardado ocurre en una sola transacción, con un único `commit()` al
final. Si el programa se corta a mitad del guardado, la base queda como estaba.

Por lo mismo, `guardar_muestras` ya no recibe la cuarentena: con JSON había que
volver a escribirla porque el archivo se reescribía completo; con SQLite, esas
filas permanecen en la base sin que nadie las toque.

## Archivo de datos
`RUTA_DATOS` pasa a ser `muestras.db`. La primera vez, el archivo y las tablas
se crean (`CREATE TABLE IF NOT EXISTS`). Si el archivo existe pero no es una
base SQLite válida o el archivo esta vacio, se lanza `ErrorIntegridad` y el 
programa se detiene, igual que con un JSON dañado.

`muestras.db` se agrega al `.gitignore`: contiene datos del laboratorio, que no
deben quedar en el repositorio. Los respaldos se hacen copiando el archivo con
el programa cerrado.

## Migración desde JSON
Los datos existentes de `muestras.json` se migran con un script manual,
`migrar_json_a_sqlite.py`, que se ejecuta una sola vez. Antes de escribir nada
en la base, revisa que:

- el archivo JSON exista y se pueda leer;
- la base no tenga muestras (`contar_muestras`). Si ya tiene, se niega a migrar:
  el guardado hace un *upsert*, así que una segunda migración reemplazaría en
  silencio, con los datos antiguos del JSON, el trabajo hecho después de la
  primera;
- todos los registros del JSON pasen la validación de integridad
  (`Muestra.desde_diccionario`).

Si algún registro no es válido, el script muestra cuáles son y se detiene sin
escribir en la base: deben corregirse en el JSON y volver a ejecutar el script.
Así la migración es completa o no ocurre. Se descartó migrar solo los registros
válidos porque los ids de los no migrados quedarían libres en la base nueva:
`siguiente_numero_de_id` podría asignarlos a muestras nuevas, y al corregir y
migrar después esos registros habría dos muestras distintas con el mismo id.

Si todo es válido, las muestras se guardan en una sola transacción
(`guardar_muestras`) y el script muestra cuántas se migraron.

El script nunca modifica `muestras.json`, que queda como respaldo. Antes de
migrar datos reales, conviene además guardar una copia del JSON fuera del
proyecto.

Se prefirió un script manual a una migración automática al iniciar el programa:
es algo que se hace una vez, se ve el resultado en el momento, y el resto del
programa no necesita seguir sabiendo leer el formato JSON.

## Datos de ejemplo
Con JSON, `crear_datos_ejemplo.py` reemplazaba el archivo completo, previa
confirmación. Con SQLite, el guardado nunca borra filas, así que las muestras
de ejemplo se mezclarían con los datos existentes y podrían repetir sus ids.

Por eso, el script ahora solo carga los ejemplos en una base sin muestras
(`contar_muestras`). Si la base ya tiene muestras, se niega e indica que, para
cargar los ejemplos, primero hay que renombrar o mover `muestras.db`. Borrar
datos queda como una decisión explícita de una persona, nunca de un script.

## Pruebas
Las pruebas de `storage` simulan datos dañados insertando filas directamente
con SQL, sin pasar por `guardar_muestras`, igual que antes se escribía el JSON a
mano. Para la cuarentena se usan los casos que la base no revisa (estado
inválido, id con formato incorrecto, resultado guardado como texto, análisis
huérfano). Los casos que la base sí rechaza (límite negativo, análisis de una
muestra inexistente) se prueban comprobando que la base los rechaza.

## Mejoras futuras
- Guardar cada cambio en el momento, en vez de un `guardar()` al final de cada
  opción. Es la forma habitual en aplicaciones web y se considerará al agregar
  la interfaz con Flask.
- Usar tablas `STRICT` de SQLite, que sí revisan los tipos de cada columna.
- Una opción en el programa para revisar y reparar los registros en cuarentena.
- Respaldos automáticos de la base.
- Permitir un límite sin definir por el cliente (`None` en Python, `NULL` en la
  base). Hoy un límite 0 significa tolerancia cero: cualquier resultado mayor
  queda fuera de especificación. Si alguien ingresa 0 pensando en "sin límite",
  el dato queda guardado con otro significado. Como paso intermedio, el programa
  podría pedir confirmación al ingresar un límite 0.
- Una prueba para `contar_muestras`.