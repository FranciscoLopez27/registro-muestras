import sqlite3
import pytest
from storage import guardar_muestras, cargar_muestras, conectar
from sample_data import muestras_de_ejemplo
from exceptions import ErrorIntegridad

@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "prueba_storage.db"

def insertar_filas(registro, ruta):
    conexion = conectar(ruta)
    try:
        cursor = conexion.cursor()
        for datos in registro:
            cursor.execute("""
                INSERT INTO muestras(id_muestra, descripcion, cliente, estado, fecha_ingreso)
                VALUES (?, ?, ?, ?, ?)""", (datos["id_muestra"], datos["descripcion"], datos["cliente"], datos["estado"], datos["fecha_ingreso"]))
            for analisis in datos["analisis"]:
                cursor.execute("""
                INSERT INTO analisis(id_muestra, codigo, nombre, norma, unidad, limite, resultado)
                VALUES (?, ?, ?, ?, ?, ?, ?)""", (datos["id_muestra"], analisis["codigo"], analisis["nombre"], 
                analisis["norma"], analisis["unidad"], analisis["limite"], analisis["resultado"]))
        conexion.commit()
    finally:
        conexion.close()
        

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
    insertar_filas([valida, danada], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cargadas) == 1
    assert cargadas[0].id_muestra == valida["id_muestra"]
    assert cuarentena == [danada]

def test_guardar_no_toca_la_cuarentena(ruta):
    valida = muestras_de_ejemplo()[0].a_diccionario()
    danada = muestras_de_ejemplo()[1].a_diccionario()
    danada["estado"] = "perdida"
    insertar_filas([valida, danada], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    guardar_muestras(cargadas, ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cargadas) == 1
    assert cuarentena == [danada]

def test_archivo_id_invalido_cuarentena(ruta):
    valida = muestras_de_ejemplo()[0].a_diccionario()
    id_malo = muestras_de_ejemplo()[1].a_diccionario()
    id_malo["id_muestra"] = "X-12"
    insertar_filas([valida, id_malo], ruta)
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

def test_guardar_actualiza_sin_duplicar(ruta):
    originales = muestras_de_ejemplo()
    guardar_muestras(originales, ruta)
    originales[0].avanzar_estado()
    guardar_muestras(originales, ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cuarentena) == 0
    assert len(cargadas) == 4
    assert cargadas[0].estado == "confirmada"

def test_analisis_huerfano_va_a_cuarentena(ruta):
    conexion = conectar(ruta)
    conexion.close()
    conexion = sqlite3.connect(ruta)
    conexion.execute("""
        INSERT INTO analisis(id_muestra, codigo, nombre, norma, unidad, limite, resultado)
        VALUES (?, ?, ?, ?, ?, ?, ?)""", ("M-0999", "A012", "Conteo Enterobacterias", "ISO 21528-2",
        "UFC/g", 100, None))
    conexion.commit()
    conexion.close()
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cuarentena) == 1
    assert len(cargadas) == 0
    assert cuarentena[0]["id_muestra"] == "M-0999"

def test_resultado_guardado_como_texto(ruta):
    muestra_a_tratar = muestras_de_ejemplo()[0].a_diccionario()
    analisis_de_muestra = muestra_a_tratar["analisis"]
    analisis_de_muestra[0]["resultado"] = "diez"
    insertar_filas([muestra_a_tratar], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert len(cuarentena) == 1
    assert len(cargadas) == 0

def test_rechaza_limite_negativo(ruta):
    muestra_a_tratar = muestras_de_ejemplo()[0].a_diccionario()
    muestra_a_tratar["analisis"][0]["limite"] = -5
    with pytest.raises(sqlite3.IntegrityError):
        insertar_filas([muestra_a_tratar], ruta)
    cargadas, cuarentena = cargar_muestras(ruta)
    assert cargadas == [] and cuarentena == []
