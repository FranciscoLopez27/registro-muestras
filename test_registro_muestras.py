import pytest
import json
import os
from datetime import date
from registro_muestras import RegistroMuestras
from storage import guardar_muestras
from sample_data import muestras_de_ejemplo, crear_muestra_ejemplo
from exceptions import ErrorIntegridad


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "prueba_registro_muestras.json"

RUTA_PRUEBA = "prueba_registro.json"

DATOS_VALIDOS = {
    "cliente": "0042",
    "descripcion": "Leche entera lote 123",
    "analisis": [
        {"codigo": "A012", "nombre": "Conteo Enterobacterias", "norma": "ISO 21528-2",
        "unidad": "UFC/g", "limite": 100},
    ],
}

def escribir_archivo(contenido, ruta):
    """Escribe una lista de registros directamente en el archivo de la ruta indicada."""
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(contenido, archivo, indent=4, ensure_ascii=False)

def registro_desde(registros, ruta):
    """Escribe los registros en el archivo de la ruta indicada y devuelve el registro cargado."""
    escribir_archivo(registros, ruta)
    return RegistroMuestras.desde_archivo(ruta)

def muestra_con(id_muestra, estado, analisis):
    """Diccionario de una muestra de prueba, llevada por el flujo real hasta el estado indicado."""
    return crear_muestra_ejemplo(id_muestra, "0042", "Prueba", "2026-11-05", analisis, estado).a_diccionario()

def lanza(tipo_error, funcion, *argumentos):
    """Devuelve True si llamar a funcion(*argumentos) lanza un error del tipo indicado."""
    try:
        funcion(*argumentos)
    except tipo_error:
        return True
    return False

@pytest.fixture
def registro_ejemplos(ruta):
    """Crea un registro cargado con las cuatro muestras de ejemplo (M-0001 a M-0004)."""
    guardar_muestras(muestras_de_ejemplo(), ruta)
    return RegistroMuestras.desde_archivo(ruta)

def ids(muestras):
    return [muestra.id_muestra for muestra in muestras]

def test_registro_nuevo_correcto(ruta):
    r = RegistroMuestras(ruta)
    assert r.muestras == ()
    assert r.cuarentena == ()
    assert r.ruta == ruta
    assert isinstance(r.muestras, tuple)
    with pytest.raises(AttributeError):
        r.ruta = "otro.json"

def test_registro_archivo_inexistente(ruta):
    r = RegistroMuestras.desde_archivo(ruta)
    assert r.muestras == ()
    assert r.cuarentena == ()

def test_registro_archivo_danado(ruta):
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write('[{"id_muestra"}: ')
    with pytest.raises(ErrorIntegridad):
        RegistroMuestras.desde_archivo(ruta)

def test_registro_archivo_vacio(ruta):
    open(ruta, "w", encoding="utf-8").close()
    with pytest.raises(ErrorIntegridad):
        RegistroMuestras.desde_archivo(ruta)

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

#------ fuera_norma ------
assert ids(r.fuera_norma()) == ["M-0002"]
assert RegistroMuestras(RUTA_PRUEBA).fuera_norma() == []
print("RegistroMuestras (fuera_norma): pruebas pasaron")

# ---------- buscar: casos adicionales ----------
r = registro_con_ejemplos()
assert r.buscar("") is None                                      # texto vacío
assert RegistroMuestras(RUTA_PRUEBA).buscar("M-0001") is None    # registro vacío
print("RegistroMuestras (buscar, casos adicionales): pruebas pasaron")

# ---------- fuera_norma: casos adicionales ----------
r = registro_desde([
    muestra_con("M-0101", "liberada", [("A012", "UFC/g", 100, 500)]),
    muestra_con("M-0103", "confirmada", [("A012", "UFC/g", 100, 50)]),
    muestra_con("M-0102", "cancelada", [("A012", "UFC/g", 100, 500)]),
])
assert ids(r.fuera_norma()) == ["M-0101", "M-0102"]              # sin importar el estado

r = registro_desde([muestra_con("M-0104", "confirmada",
                                [("A012", "UFC/g", 100, 500), ("A019", "UFC/g", 1000, 1500)])])
assert ids(r.fuera_norma()) == ["M-0104"]                        # dos análisis fuera: aparece una vez

r = registro_desde([muestra_con("M-0105", "confirmada", [("A012", "UFC/g", 100, None)])])
assert r.fuera_norma() == []                                     # sin resultado no cuenta
print("RegistroMuestras (fuera_norma, casos adicionales): pruebas pasaron")

# ---------- siguiente_numero_de_id: casos adicionales ----------
ejemplos = [m.a_diccionario() for m in muestras_de_ejemplo()]

solo_cuarentena = muestras_de_ejemplo()[0].a_diccionario()
solo_cuarentena["id_muestra"] = "M-0003"
solo_cuarentena["estado"] = "perdida"
r = registro_desde([solo_cuarentena])
assert r.muestras == () and len(r.cuarentena) == 1
assert r.siguiente_numero_de_id() == 4                           # solo la cuarentena reserva

cuarentena_rara = [{"estado": "perdida"}, {"id_muestra": "X-12"}, "texto suelto"]
r = registro_desde(ejemplos + cuarentena_rara)
assert len(r.cuarentena) == 3
assert r.siguiente_numero_de_id() == 5                           # sin id válido, no reservan nada
print("RegistroMuestras (siguiente_numero_de_id, casos adicionales): pruebas pasaron")

# ---------- agregar_muestra: casos adicionales ----------
os.remove(RUTA_PRUEBA)
r = RegistroMuestras.desde_archivo(RUTA_PRUEBA)                  # registro vacío
id_nuevo, errores = r.agregar_muestra(DATOS_VALIDOS)
assert id_nuevo == "M-0001" and errores == []
primera = r.buscar("M-0001")
assert primera.cliente == DATOS_VALIDOS["cliente"]
assert primera.fecha_ingreso == date.today().isoformat()

id_nuevo, errores = r.agregar_muestra(dict(DATOS_VALIDOS, cliente="99"))
assert id_nuevo is None and len(errores) == 1                    # cliente inválido
assert len(r.muestras) == 1

id_nuevo, _ = r.agregar_muestra(DATOS_VALIDOS)                   # mismo diccionario otra vez
assert id_nuevo == "M-0002"
assert r.buscar("M-0001") is not r.buscar("M-0002")              # son muestras distintas
assert "id_muestra" not in DATOS_VALIDOS                         # los datos originales no cambiaron

datos_otro = {
    "cliente": "0044",
    "descripcion": "Queso fresco",
    "analisis": [{"codigo": "A013", "nombre": "Conteo Coliformes", "norma": "ISO 4832",
                "unidad": "UFC/ml", "limite": 100}],
}
id_otro, _ = r.agregar_muestra(datos_otro)
datos_otro["analisis"].append({"codigo": "A012", "nombre": "Conteo Enterobacterias",
                            "norma": "ISO 21528-2", "unidad": "UFC/g", "limite": 100})
assert len(r.buscar(id_otro).analisis) == 1                      # la muestra no depende de los datos
print("RegistroMuestras (agregar_muestra, casos adicionales): pruebas pasaron")

if os.path.exists(RUTA_PRUEBA):
    os.remove(RUTA_PRUEBA)