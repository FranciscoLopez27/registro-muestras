import os
import sqlite3
from exceptions import ErrorIntegridad
from models import Muestra


def conectar(ruta):
    """Abre la base de datos de la ruta indicada y la deja lista para usar.

    Activa la revisión de relaciones (FOREIGN KEY), configura la lectura de
    filas por nombre de columna y crea las tablas muestras y analisis si no
    existen. Si el archivo no existe, se crea una base nueva.

    Devuelve la conexión abierta. Quien la recibe es responsable de cerrarla.

    Lanza ErrorIntegridad si el archivo existe pero está vacío (0 bytes),
    porque eso indica un problema que alguien debe revisar, o si el archivo
    no es una base de datos SQLite válida. En ese caso, la conexión se cierra
    antes de lanzar el error.
    """
    if os.path.exists(ruta) and os.path.getsize(ruta) == 0:
        raise ErrorIntegridad(f"El archivo {ruta} está vacío por lo que no se puede leer. Revíselo antes de continuar.")
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    cursor = conexion.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS muestras (
                id_muestra TEXT PRIMARY KEY,
                descripcion TEXT NOT NULL,
                cliente TEXT NOT NULL,
                estado TEXT NOT NULL,
                fecha_ingreso TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analisis (
                id_muestra TEXT NOT NULL,
                codigo TEXT NOT NULL,
                nombre TEXT NOT NULL,
                norma TEXT NOT NULL,
                unidad TEXT NOT NULL,
                limite INTEGER NOT NULL CHECK (limite >= 0),
                resultado INTEGER CHECK (resultado >= 0),
                PRIMARY KEY (id_muestra, codigo),
                FOREIGN KEY (id_muestra) REFERENCES muestras (id_muestra)
            )
        """)
        
    except sqlite3.DatabaseError:
        conexion.close()
        raise ErrorIntegridad(f"El archivo {ruta} no es válido como base de datos")
    return conexion

def guardar_muestras(lista_muestras, ruta):
    """Guarda las muestras y sus análisis en la base de datos de la ruta indicada.

    Cada muestra y cada análisis se insertan o, si ya existen (misma clave
    primaria), se actualizan. Nunca se borran filas: las reglas del laboratorio
    no eliminan muestras ni análisis, y las filas en cuarentena, que no forman
    parte de lista_muestras, quedan en la base sin modificar.

    Todo el guardado ocurre en una sola transacción: si algo falla a mitad de
    camino, no se guarda nada y la base queda como estaba. La conexión se
    cierra siempre, haya error o no.

    Lanza ErrorIntegridad si el archivo está vacío o no es una base de datos
    válida (ver conectar).
    """
    conexion = conectar(ruta)
    try:
        cursor = conexion.cursor()
        for muestra in lista_muestras:
            datos = muestra.a_diccionario()
            cursor.execute("""
                INSERT INTO muestras(id_muestra, descripcion, cliente, estado, fecha_ingreso)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (id_muestra) DO UPDATE SET
                descripcion = excluded.descripcion,
                cliente = excluded.cliente,
                estado = excluded.estado,
                fecha_ingreso = excluded.fecha_ingreso
            """, (datos["id_muestra"], datos["descripcion"], datos["cliente"], datos["estado"], datos["fecha_ingreso"]))

            for analisis in datos["analisis"]:
                cursor.execute("""
                    INSERT INTO analisis(id_muestra, codigo, nombre, norma, unidad, limite, resultado)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (id_muestra, codigo) DO UPDATE SET
                    nombre = excluded.nombre,
                    norma = excluded.norma,
                    unidad = excluded.unidad,
                    limite = excluded.limite,
                    resultado = excluded.resultado
                """, (datos["id_muestra"], analisis["codigo"], analisis["nombre"], 
                analisis["norma"], analisis["unidad"], analisis["limite"], analisis["resultado"]))
        
        conexion.commit()
    finally:
        conexion.close()

    """
    lista_diccionarios_muestras = [muestra.a_diccionario() for muestra in lista_muestras]
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(lista_diccionarios_muestras + list(lista_cuarentena), archivo, indent=4, ensure_ascii=False)"""

def cargar_muestras(ruta):
    """Carga las muestras desde la base de datos de la ruta indicada.

    Lee las muestras y sus análisis con dos consultas, arma un diccionario por
    muestra (con la misma forma que a_diccionario) y lo restaura con
    Muestra.desde_diccionario.

    Devuelve una tupla (muestras, cuarentena): las muestras restauradas y los
    registros que no pasaron la validación de integridad, sin modificar. Los
    análisis cuyo id_muestra no corresponde a ninguna muestra (huérfanos) también
    van a la cuarentena. Si la base no existe, se crea vacía y se devuelven dos
    listas vacías.

    Lanza ErrorIntegridad si el archivo está vacío o no es una base de datos
    válida (ver conectar).
    """
    conexion = conectar(ruta)
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT id_muestra, descripcion, cliente, estado, fecha_ingreso
            FROM muestras
            ORDER BY id_muestra
        """)
        por_id = {}
        for fila in cursor.fetchall():
            datos = dict(fila)
            datos["analisis"] = []
            por_id[datos["id_muestra"]] = datos

        cuarentena = []
        
        cursor.execute("""
            SELECT id_muestra, codigo, nombre, norma, unidad, limite, resultado
            FROM analisis ORDER BY rowid
        """)
        for fila in cursor.fetchall():
            datos_analisis = dict(fila)
            id_muestra = datos_analisis.pop("id_muestra")
            if id_muestra in por_id:
                por_id[id_muestra]["analisis"].append(datos_analisis)
            else:
                cuarentena.append(dict(fila))

    finally:
        conexion.close()

    muestras = []
    for registro in por_id.values():
        try:
            muestras.append(Muestra.desde_diccionario(registro))
        except (ErrorIntegridad, KeyError, TypeError):
            cuarentena.append(registro)
    return muestras, cuarentena

def contar_muestras(ruta):
    """Devuelve la cantidad de muestras guardadas en la base de la ruta indicada.

    Cuenta todas las filas de la tabla muestras, incluidas las que al cargarse
    irían a cuarentena. Si la base no existe, se crea vacía y devuelve 0.

    Sirve para que los scripts de migración y de datos de ejemplo se nieguen a
    escribir en una base que ya tiene muestras.

    Lanza ErrorIntegridad si el archivo está vacío o no es una base de datos
    válida (ver conectar).
    """
    conexion = conectar(ruta)
    try:
        cursor = conexion.cursor()
        cursor.execute("""SELECT COUNT(*) FROM muestras""")
        fila = cursor.fetchone()
        cantidad = fila[0]
        return cantidad
    finally:
        conexion.close()