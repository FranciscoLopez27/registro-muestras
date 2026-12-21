from sample_data import muestras_de_ejemplo_ampliadas
from storage import guardar_muestras, contar_muestras
from constants import RUTA_DATOS


def crear_ejemplos():
    if contar_muestras(RUTA_DATOS) > 0:
        print("No se pudo crear los datos de ejemplo")
        print("debido a que la base de datos ya contiene información registrada")
        print("y no puede reescribir los datos existentes.\n")
        print("Si desea realizar la creación de ejemplos, debe renombrar el archivo")
        print(f"{RUTA_DATOS} con otro nombre antes de ejecutar este script")
        return
        
    guardar_muestras(muestras_de_ejemplo_ampliadas(), RUTA_DATOS)
    print(f"Muestras de ejemplo guardadas en {RUTA_DATOS}.")

if __name__ == "__main__":
    crear_ejemplos()