import json
import pytest
from storage import guardar_muestras, cargar_muestras
from sample_data import muestras_de_ejemplo
from exceptions import ErrorIntegridad

@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "prueba_storage.json"

def escribir_archivo(contenido, ruta):
    """Escribe una lista de registros directamente en el archivo de la ruta indicada,
    simulando un archivo editado a mano."""
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(contenido, archivo, indent=4, ensure_ascii=False)

def test_ida_y_vuelta_correcto(ruta):
    originales = muestras_de_ejemplo()
    guardar_muestras(originales, ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cargadas) == len(originales)
    assert cuarentena == []
    for original, cargada in zip(originales, cargadas):
        assert cargada.a_diccionario() == original.a_diccionario()

def test_archivo_inexistente(ruta):
    assert cargar_muestras(ruta) == ([],[])

def test_archivo_un_registro_danado(ruta):
    valida = muestras_de_ejemplo()[0].a_diccionario()
    danada = muestras_de_ejemplo()[1].a_diccionario()
    danada["estado"] = "perdida"
    escribir_archivo([valida, danada], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cargadas) == 1
    assert cargadas[0].id_muestra == valida["id_muestra"]
    assert cuarentena == [danada]

def test_cuarentena_sobrevive_guardado(ruta):
    valida = muestras_de_ejemplo()[0].a_diccionario()
    danada = muestras_de_ejemplo()[1].a_diccionario()
    danada["estado"] = "perdida"
    escribir_archivo([valida, danada], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    guardar_muestras(cargadas, ruta, cuarentena)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cargadas) == 1
    assert cuarentena == [danada]

def test_archivo_id_invalido_cuarentena(ruta):
    valida = muestras_de_ejemplo()[0].a_diccionario()
    id_malo = muestras_de_ejemplo()[1].a_diccionario()
    id_malo["id_muestra"] = "X-12"
    escribir_archivo([valida, id_malo], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cargadas) == 1
    assert cuarentena == [id_malo]

def test_archivo_danado(ruta):
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write('[{"id_muestra": "M-0001", ')      # JSON cortado a la mitad
    with pytest.raises(ErrorIntegridad):
        cargar_muestras(ruta)

def test_archivo_vacio(ruta):
    open(ruta, "w", encoding="utf-8").close()
    with pytest.raises(ErrorIntegridad):
        cargar_muestras(ruta)
