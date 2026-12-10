from lab_rules import(
    generar_id, validar_muestra, normalizar_codigo, unidad_desde_opcion,
    codigo_ya_agregado, agrupar_por_estado
)
from constants import(CATALOGO_CLIENTES, CATALOGO_ANALISIS,)
from sample_data import(muestras_de_ejemplo, crear_muestra_ejemplo)
from models import numero_de_id
import pytest


analisis_ok = [
    {"codigo": "A012", "nombre": "Conteo Enterobacterias", "norma": "ISO 21528-2", "unidad": "UFC/g", "limite": 100},
    {"codigo": "A019", "nombre": "Conteo Mohos y levaduras", "norma": "ISO 21527-2", "unidad": "UFC/ml", "limite": 1000},
]
analisis_malo = [{"codigo": "A099", "nombre": "", "norma": "", "unidad": "kg", "limite": -5}]

datos_ok = {
    "cliente": "0042",
    "descripcion": "Leche entera lote 123",
    "analisis": analisis_ok,
}

unidades_ok = ["UFC/g", "UFC/ml"]
# ---------- Funciones auxiliares ----------
def muestra_con(id_muestra, estado, analisis):
    """Crea una muestra de prueba llevándola por el flujo real hasta el estado indicado.
    analisis: lista de tuplas (codigo, unidad, limite, resultado)."""
    return crear_muestra_ejemplo(id_muestra, "0042", "Prueba", "2026-11-05", analisis, estado)

def ids(muestras):
    return [muestra.id_muestra for muestra in muestras]

def test_generar_id():
    assert generar_id(1) == "M-0001"
    assert generar_id(42) == "M-0042"

def test_validar_muestra_correcto():
    assert validar_muestra(datos_ok) == []

def test_validar_muestra_cliente():
    # Cliente: un solo error por causa
    assert len(validar_muestra({**datos_ok, "cliente": "99"})) == 1      # largo incorrecto
    assert len(validar_muestra({**datos_ok, "cliente": "12a4"})) == 1    # no numérico
    assert len(validar_muestra({**datos_ok, "cliente": "9999"})) == 1    # no registrado

def test_validar_muestra_descripcion():
    # Descripción
    assert len(validar_muestra({**datos_ok, "descripcion": ""})) == 1
    assert len(validar_muestra({**datos_ok, "descripcion": "   "})) == 1  # solo espacios

def test_validar_muestra_analisis():
    # Análisis
    assert len(validar_muestra({**datos_ok, "analisis": []})) == 1        # sin análisis
    assert len(validar_muestra({**datos_ok, "analisis": analisis_malo})) == 3
    assert len(validar_muestra({**datos_ok, "cliente": "99", "analisis": analisis_malo})) == 4

def test_validar_muestra_caso_borde():
    # Casos válidos en el borde
    limite_cero = [{"codigo": "A019", "nombre": "Conteo Mohos y levaduras", "norma": "ISO 21527-2", "unidad": "UFC/g", "limite": 0}]
    assert validar_muestra({**datos_ok, "analisis": limite_cero}) == []   # 0 es válido

def test_validar_muestra_unidades():
    # Unidades según el análisis
    coliformes_ok = [{"codigo": "A013", "nombre": "Conteo Coliformes", "norma": "ISO 4832", "unidad": "UFC/ml", "limite": 100}]
    coliformes_mal = [{"codigo": "A013", "nombre": "Conteo Coliformes", "norma": "ISO 4832", "unidad": "UFC/g", "limite": 100}]
    assert validar_muestra({**datos_ok, "analisis": coliformes_ok}) == []
    assert len(validar_muestra({**datos_ok, "analisis": coliformes_mal})) == 1   # unidad no permitida para ese análisis

def test_validar_muestra_codigos_inexistentes():
    # Código de análisis inexistente
    codigo_inexistente = [{"codigo": "A099", "nombre": "Desconocido", "norma": "", "unidad": "UFC/g", "limite": 10}]
    assert len(validar_muestra({**datos_ok, "analisis": codigo_inexistente})) == 1

def test_validar_muestra_analisis_repetido():
    # Análisis repetido
    repetido = [analisis_ok[0], analisis_ok[0]]
    assert len(validar_muestra({**datos_ok, "analisis": repetido})) == 1

@pytest.mark.parametrize("entrada, catalogo, esperado", [
    ("A012", CATALOGO_ANALISIS, "A012"),
    ("a012", CATALOGO_ANALISIS, "A012"),
    ("  A012  ", CATALOGO_ANALISIS, "A012"),
    ("A099", CATALOGO_ANALISIS, None),
    ("", CATALOGO_ANALISIS, None),
    ("   ", CATALOGO_ANALISIS, None),
    ("0044", CATALOGO_CLIENTES, "0044")
])
def test_normalizar_codigo(entrada, catalogo, esperado):
    assert normalizar_codigo(entrada, catalogo) == esperado


@pytest.mark.parametrize("entrada, unidades, esperado", [
    ("1", unidades_ok, "UFC/g"),
    ("2", unidades_ok, "UFC/ml"),
    (" 2 ", unidades_ok, "UFC/ml"),
    ("3", unidades_ok, None),
    ("0", unidades_ok, None),
    ("-1", unidades_ok, None),
    ("UFC/g", unidades_ok, None),
    ("", unidades_ok, None),
    ("1", ["UFC/ml"], "UFC/ml")
])
def test_unidad_desde_opcion(entrada, unidades, esperado):
    assert unidad_desde_opcion(entrada, unidades) == esperado
    
# ---------- codigo_ya_agregado ----------
def test_codigo_ya_agregado():
    agregados = [
        {"codigo": "A012", "nombre": "Conteo Enterobacterias", "norma": "ISO 21528-2", "unidad": "UFC/g", "limite": 100},
        {"codigo": "A019", "nombre": "Conteo Mohos y levaduras", "norma": "ISO 21527-2", "unidad": "UFC/g", "limite": 500},
    ]

    assert codigo_ya_agregado([], "A012") is False          # lista vacía
    assert codigo_ya_agregado(agregados, "A012") is True    # presente
    assert codigo_ya_agregado(agregados, "A019") is True    # presente, no en la primera posición
    assert codigo_ya_agregado(agregados, "A013") is False   # ausente
    assert codigo_ya_agregado(agregados, "A01") is False    # parecido, pero no igual

# ---------- agrupar_por_estado ----------
def test_agrupar_por_estado():
    ejemplos = muestras_de_ejemplo()
    grupos = agrupar_por_estado(ejemplos)
    assert list(grupos) == ["enviada", "confirmada", "liberada", "cancelada"]
    assert ids(grupos["confirmada"]) == ["M-0002"]

def test_agrupar_por_estado_grupos_invertidos():
    # El orden de los grupos no depende del orden de la lista
    ejemplos = muestras_de_ejemplo()
    grupos_invertidos = agrupar_por_estado(list(reversed(ejemplos)))
    assert list(grupos_invertidos) == ["enviada", "confirmada", "liberada", "cancelada"]

def test_agrupar_por_estado_sin_muestras_no_aparecen():
    # Los estados sin muestras no aparecen (cada muestra necesita un análisis con resultado para liberarse)
    solo_liberadas = [muestra_con("M-0201", "liberada", [("A012", "UFC/g", 100, 10)]),
                    muestra_con("M-0202", "liberada", [("A012", "UFC/g", 100, 10)])]
    assert list(agrupar_por_estado(solo_liberadas)) == ["liberada"]
    assert ids(agrupar_por_estado(solo_liberadas)["liberada"]) == ["M-0201", "M-0202"]

def test_agrupar_por_estado_lista_vacia():
    assert agrupar_por_estado([]) == {}

@pytest.mark.parametrize("entrada, esperado", [
    ("M-0008", 8),
    ("M-0123", 123),
    ("M-8", None),
    ("X-0008", None),
    ("M-00a8", None),
    ("", None),
    (None, None),
    (8, None)
])
def test_numero_de_id(entrada, esperado):
    assert numero_de_id(entrada) == esperado
