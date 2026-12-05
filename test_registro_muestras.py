import json
import os
from registro_muestras import RegistroMuestras
from storage import guardar_muestras
from sample_data import muestras_de_ejemplo
from exceptions import ErrorIntegridad

RUTA_PRUEBA = "prueba_registro.json"

DATOS_VALIDOS = {
    "cliente": "0042",
    "descripcion": "Leche entera lote 123",
    "analisis": [
        {"codigo": "A012", "nombre": "Conteo Enterobacterias", "norma": "ISO 21528-2",
        "unidad": "UFC/g", "limite": 100},
    ],
}

def lanza(tipo_error, funcion, *argumentos):
    """Devuelve True si llamar a funcion(*argumentos) lanza un error del tipo indicado."""
    try:
        funcion(*argumentos)
    except tipo_error:
        return True
    return False


def escribir_archivo(contenido):
    """Escribe una lista de registros directamente en el archivo de prueba."""
    with open(RUTA_PRUEBA, "w", encoding="utf-8") as archivo:
        json.dump(contenido, archivo, indent=4, ensure_ascii=False)


def registro_con_ejemplos():
    """Crea un registro cargado con las cuatro muestras de ejemplo (M-0001 a M-0004)."""
    guardar_muestras(muestras_de_ejemplo(), RUTA_PRUEBA)
    return RegistroMuestras.desde_archivo(RUTA_PRUEBA)

def ids(muestras):
    return [muestra.id_muestra for muestra in muestras]

#----- Registro nuevo -----
r = RegistroMuestras(RUTA_PRUEBA)
assert r.muestras == ()
assert r.cuarentena == ()
assert r.ruta == RUTA_PRUEBA
assert isinstance(r.muestras, tuple)
assert lanza(AttributeError, setattr, r, "ruta", "otro.json")
print("RegistroMuestras (registro nuevo): pruebas pasaron")

#----- desde_archivo -----
if os.path.exists(RUTA_PRUEBA):
    os.remove(RUTA_PRUEBA)
r = RegistroMuestras.desde_archivo(RUTA_PRUEBA)
assert r.muestras == ()
assert r.cuarentena == ()
with open(RUTA_PRUEBA, "w", encoding="utf-8") as archivo:
    archivo.write('[{"id_muestra"}: ')
assert lanza(ErrorIntegridad, RegistroMuestras.desde_archivo, RUTA_PRUEBA)
open(RUTA_PRUEBA, "w", encoding="utf-8").close()
assert lanza(ErrorIntegridad, RegistroMuestras.desde_archivo, RUTA_PRUEBA)
print("RegistroMuestras (desde_archivo): pruebas pasaron")

#----- siguiente_numero_de_id -----
os.remove(RUTA_PRUEBA)
assert RegistroMuestras.desde_archivo(RUTA_PRUEBA).siguiente_numero_de_id() == 1
assert registro_con_ejemplos().siguiente_numero_de_id() == 5

muestra_rota = muestras_de_ejemplo()[0].a_diccionario()
muestra_rota["id_muestra"] = "M-0010"
muestra_rota["estado"] = "perdida"
escribir_archivo([m.a_diccionario() for m in muestras_de_ejemplo()] + [muestra_rota])
r = RegistroMuestras.desde_archivo(RUTA_PRUEBA)
assert len(r.cuarentena) == 1
assert r.siguiente_numero_de_id() == 11
print("RegistroMuestras (siguiente_numero_de_id): pruebas pasaron")

#----- agregar_muestras -----
id_nuevo, errores = r.agregar_muestra(DATOS_VALIDOS)
assert errores == []
assert id_nuevo == "M-0011"
assert len(r.muestras) == 5
assert r.buscar(id_nuevo).estado == "enviada"
datos_invalidos = dict(DATOS_VALIDOS, descripcion="")
id_nuevo, errores = r.agregar_muestra(datos_invalidos)
assert id_nuevo is None
assert len(errores) >= 1
assert len(r.muestras) == 5
print("RegistroMuestras (agregar_muestra): pruebas pasaron")

#----- Ida y vuelta -----
r.guardar()
r2= RegistroMuestras.desde_archivo(RUTA_PRUEBA)
assert [m.a_diccionario() for m in r2.muestras] == [m.a_diccionario() for m in r.muestras]
assert r2.cuarentena == r.cuarentena
print("RegistroMuestras (ida y vuelta): pruebas pasaron")

#------ buscar -----
r = registro_con_ejemplos()
assert r.buscar("M-0002").id_muestra == "M-0002"
assert r.buscar("m-0002").id_muestra == "M-0002"
assert r.buscar(" M - 00 02").id_muestra == "M-0002"
assert r.buscar("M-0009") is None
print("RegistroMuestras (buscar): pruebas pasaron")

def ids(muestras):
    return [muestra.id_muestra for muestra in muestras]

#------ fuera_norma ------
assert ids(r.fuera_norma()) == ["M-0002"]
assert RegistroMuestras(RUTA_PRUEBA).fuera_norma() == []
print("RegistroMuestras (fuera_norma): pruebas pasaron")

os.remove(RUTA_PRUEBA)