import pytest
from datetime import date
from registro_muestras import RegistroMuestras
from storage import guardar_muestras, conectar
from sample_data import muestras_de_ejemplo, crear_muestra_ejemplo
from exceptions import ErrorIntegridad


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "prueba_registro_muestras.db"

@pytest.fixture
def registro_ejemplos(ruta):
    """Crea un registro cargado con las cuatro muestras de ejemplo (M-0001 a M-0004)."""
    guardar_muestras(muestras_de_ejemplo(), ruta)
    return RegistroMuestras.desde_archivo(ruta)

@pytest.fixture
def registro_con_cuarentena(ruta):
    """Registro con las cuatro muestras de ejemplo (M-0001 a M-0004) y un
    registro en cuarentena con id M-0010 (estado inválido)."""
    muestra_rota = muestras_de_ejemplo()[0].a_diccionario()
    muestra_rota["id_muestra"] = "M-0010"
    muestra_rota["estado"] = "perdida"
    insertar_filas([m.a_diccionario() for m in muestras_de_ejemplo()] + [muestra_rota], ruta)
    return RegistroMuestras.desde_archivo(ruta)


DATOS_VALIDOS = {
    "cliente": "0042",
    "descripcion": "Leche entera lote 123",
    "analisis": [
        {"codigo": "A012", "nombre": "Conteo Enterobacterias", "norma": "ISO 21528-2",
        "unidad": "UFC/g", "limite": 100},
    ],
}

def insertar_filas(registros, ruta):
    """Inserta registros directamente en la base de la ruta indicada, sin validar.

    Simula datos editados a mano o con otra herramienta, saltándose
    guardar_muestras y las validaciones de las clases. Sirve para preparar
    casos que deberían ir a cuarentena (por ejemplo, un estado inválido o un
    id con formato incorrecto).

    registros: lista de diccionarios de muestra, con la forma de a_diccionario()
    (cada uno con su lista de análisis). Se inserta una fila en muestras por
    cada registro y una fila en analisis por cada uno de sus análisis.

    La base sí aplica sus propias reglas (NOT NULL, CHECK, PRIMARY KEY y
    FOREIGN KEY): si un dato las rompe, se lanza sqlite3.IntegrityError y no
    se guarda nada.
    """
    conexion = conectar(ruta)
    try:
        cursor = conexion.cursor()
        for datos in registros:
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

def registro_desde(registros, ruta):
    """Escribe los registros en el archivo de la ruta indicada y devuelve el registro cargado."""
    insertar_filas(registros, ruta)
    return RegistroMuestras.desde_archivo(ruta)

def muestra_con(id_muestra, estado, analisis):
    """Diccionario de una muestra de prueba, llevada por el flujo real hasta el estado indicado."""
    return crear_muestra_ejemplo(id_muestra, "0042", "Prueba", "2026-11-05", analisis, estado).a_diccionario()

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
def test_siguiente_numero_de_id_registro_vacio(ruta):
    assert RegistroMuestras.desde_archivo(ruta).siguiente_numero_de_id() == 1

def test_siguiente_numero_de_id_con_ejemplos(registro_ejemplos):
    assert registro_ejemplos.siguiente_numero_de_id() == 5

def test_siguiente_numero_de_id_muestra_rota(registro_con_cuarentena):
    r = registro_con_cuarentena
    assert len(r.cuarentena) == 1
    assert r.siguiente_numero_de_id() == 11

#----- agregar_muestras -----
def test_agregar_muestras_correcto(registro_con_cuarentena):
    r = registro_con_cuarentena
    id_nuevo, errores = r.agregar_muestra(DATOS_VALIDOS)
    assert errores == []
    assert id_nuevo == "M-0011"
    assert len(r.muestras) == 5
    assert r.buscar(id_nuevo).estado == "enviada"

def test_agregar_muestras_datos_invalidos(registro_con_cuarentena):
    r = registro_con_cuarentena
    datos_invalidos = dict(DATOS_VALIDOS, descripcion="")
    id_nuevo, errores = r.agregar_muestra(datos_invalidos)
    assert id_nuevo is None
    assert len(errores) >= 1
    assert len(r.muestras) == 4

#----- Ida y vuelta -----
def test_ida_y_vuelta_registro_muestras(registro_con_cuarentena, ruta):
    r = registro_con_cuarentena
    r.agregar_muestra(DATOS_VALIDOS)
    r.guardar()
    r2 = RegistroMuestras.desde_archivo(ruta)
    assert [m.a_diccionario() for m in r2.muestras] == [m.a_diccionario() for m in r.muestras]
    assert r2.cuarentena == r.cuarentena

#------ buscar -----
@pytest.mark.parametrize("entrada, esperado", [
    ("M-0002", "M-0002"),
    ("m-0002", "M-0002"),
    (" M - 00 02", "M-0002"),
    ("M-0009", None),
    ("", None)
])
def test_registro_buscar_muestra(entrada, esperado, registro_ejemplos):
    encontrada = registro_ejemplos.buscar(entrada)
    id_encontrado = encontrada.id_muestra if encontrada is not None else None
    assert id_encontrado == esperado

#------ fuera_norma ------
def test_registro_fuera_norma(registro_ejemplos, ruta):
    assert ids(registro_ejemplos.fuera_norma()) == ["M-0002"]
    assert RegistroMuestras(ruta).fuera_norma() == []

# ---------- buscar: casos adicionales ----------
def test_registro_buscar_registro_vacio(ruta):
    assert RegistroMuestras(ruta).buscar("M-0001") is None    # registro vacío

# ---------- fuera_norma: casos adicionales ----------
def test_fuera_norma_sin_importar_estado(ruta):
    r = registro_desde([
        muestra_con("M-0101", "liberada", [("A012", "UFC/g", 100, 500)]),
        muestra_con("M-0103", "confirmada", [("A012", "UFC/g", 100, 50)]),
        muestra_con("M-0102", "cancelada", [("A012", "UFC/g", 100, 500)]),
    ], ruta)
    assert ids(r.fuera_norma()) == ["M-0101", "M-0102"]              # sin importar el estado

def test_fuera_norma_muestra_con_multiples_analisis_fuera(ruta):
    r = registro_desde([muestra_con("M-0104", "confirmada",
                                    [("A012", "UFC/g", 100, 500), ("A019", "UFC/g", 1000, 1500)])], ruta)
    assert ids(r.fuera_norma()) == ["M-0104"]                        # dos análisis fuera: aparece una vez

def test_fuera_norma_muestras_sin_resultado(ruta):
    r = registro_desde([muestra_con("M-0105", "confirmada", [("A012", "UFC/g", 100, None)])], ruta)
    assert r.fuera_norma() == []                                     # sin resultado no cuenta

# ---------- siguiente_numero_de_id: casos adicionales ----------
def test_siguiente_numero_de_id_cuarentena_reserva_el_numero(ruta):
    solo_cuarentena = muestras_de_ejemplo()[0].a_diccionario()
    solo_cuarentena["id_muestra"] = "M-0003"
    solo_cuarentena["estado"] = "perdida"
    r = registro_desde([solo_cuarentena], ruta)
    assert r.muestras == () and len(r.cuarentena) == 1
    assert r.siguiente_numero_de_id() == 4                           # solo la cuarentena reserva

def test_siguiente_numero_de_id_cuarentena_rara(ruta):
    ejemplos = [m.a_diccionario() for m in muestras_de_ejemplo()]
    rara1 = muestras_de_ejemplo()[0].a_diccionario()
    rara1["id_muestra"] = "X-12"
    rara2 = muestras_de_ejemplo()[1].a_diccionario()
    rara2["id_muestra"] = "M-12"
    rara3 = muestras_de_ejemplo()[2].a_diccionario()
    rara3["id_muestra"] = "M-00a8"
    cuarentena_rara = [rara1, rara2, rara3]
    r = registro_desde(ejemplos + cuarentena_rara, ruta)
    assert len(r.cuarentena) == 3
    assert r.siguiente_numero_de_id() == 5                           # sin id válido, no reservan nada

# ---------- agregar_muestra: casos adicionales ----------
def test_agregar_muestra_desde_registro_vacio(ruta):
    r = RegistroMuestras.desde_archivo(ruta)                  # registro vacío
    id_nuevo, errores = r.agregar_muestra(DATOS_VALIDOS)
    assert id_nuevo == "M-0001" and errores == []
    primera = r.buscar("M-0001")
    assert primera.cliente == DATOS_VALIDOS["cliente"]
    assert primera.fecha_ingreso == date.today().isoformat()

def test_agregar_muestra_cliente_invalido(ruta):
    r = RegistroMuestras.desde_archivo(ruta)                  
    r.agregar_muestra(DATOS_VALIDOS)
    id_nuevo, errores = r.agregar_muestra(dict(DATOS_VALIDOS, cliente="99"))
    assert id_nuevo is None and len(errores) == 1                    # cliente inválido
    assert len(r.muestras) == 1

def test_agregar_muestra_mismo_diccionario(ruta):
    r = RegistroMuestras.desde_archivo(ruta)                  
    r.agregar_muestra(DATOS_VALIDOS)
    id_nuevo, _ = r.agregar_muestra(DATOS_VALIDOS)                   # mismo diccionario otra vez
    assert id_nuevo == "M-0002"
    assert r.buscar("M-0001") is not r.buscar("M-0002")              # son muestras distintas
    assert "id_muestra" not in DATOS_VALIDOS                         # los datos originales no cambiaron

def test_agregar_muestra_no_depende_de_los_datos(ruta):
    datos_otro = {
        "cliente": "0044",
        "descripcion": "Queso fresco",
        "analisis": [{"codigo": "A013", "nombre": "Conteo Coliformes", "norma": "ISO 4832",
                    "unidad": "UFC/ml", "limite": 100}],
    }
    r = RegistroMuestras.desde_archivo(ruta)
    id_otro, _ = r.agregar_muestra(datos_otro)
    datos_otro["analisis"].append({"codigo": "A012", "nombre": "Conteo Enterobacterias",
                                "norma": "ISO 21528-2", "unidad": "UFC/g", "limite": 100})
    assert len(r.buscar(id_otro).analisis) == 1                      # la muestra no depende de los datos
