import os
import json
from storage import conectar, guardar_muestras
from models import Muestra
from exceptions import ErrorIntegridad

def migrar(ruta_json, ruta_db):
    """Migra las muestras de un archivo JSON a una base de datos SQLite.

    Se ejecuta una sola vez, para pasar los datos del formato anterior (JSON)
    a la base de datos. El archivo JSON solo se lee: nunca se modifica, para
    que quede como respaldo.

    Antes de escribir nada, revisa que:
    - el archivo JSON exista y se pueda leer;
    - la base no tenga muestras, para no reemplazar con datos antiguos el
    trabajo hecho después de una migración anterior;
    - todos los registros del JSON pasen la validación de integridad
    (Muestra.desde_diccionario).

    Si algún registro no es válido, muestra cuáles son y se detiene sin
    escribir en la base: deben corregirse en el JSON y volver a ejecutar el
    script. Así no se migra a medias y los ids de esos registros no quedan
    libres para reutilizarse en la base nueva.

    Si todo es válido, guarda las muestras en una sola transacción
    (guardar_muestras) y muestra cuántas se migraron.
    """
    if not os.path.exists(ruta_json):
        print("El archivo JSON indicado no existe, por lo que no puede realizarse el proceso de migración")
        return
    try:
        with open(ruta_json, "r", encoding="utf-8") as archivo:
            registros = json.load(archivo)
    except json.JSONDecodeError as error:
        print(f"Error al momento de leer la ruta con el archivo JSON: {error}")
        return
    conexion = conectar(ruta_db)
    cursor = conexion.cursor()
    cursor.execute("""SELECT COUNT(*) FROM muestras""")
    fila = cursor.fetchone()
    cantidad = fila[0]
    conexion.close()
    if cantidad > 0:
        print("La base no puede migrarse ya que tiene muestras registradas")
        return
    validas, no_migrados = [], []
    for registro in registros:
        try:
            muestra_valida = Muestra.desde_diccionario(registro)
            validas.append(muestra_valida)
        except (KeyError, TypeError, ErrorIntegridad):
            no_migrados.append(registro)
    if no_migrados:
        print(f"Se tiene un total de {len(no_migrados)} registros que no pueden ser migrados")
        print("Se deben corregir en el archivo JSON original para completar el proceso")
        print("Los registros son los siguientes:")
        for registro_no_valido in no_migrados:
            if isinstance(registro_no_valido, dict):
                print(f"- {registro_no_valido.get('id_muestra', 'Sin ID')}")
            else:
                print("- Registro sin formato válido")
        return
    guardar_muestras(validas, ruta_db)
    print(f"Se migraron con éxito un total de {len(validas)} muestras")

if __name__ == "__main__":
    migrar("muestras.json", "muestras.db")