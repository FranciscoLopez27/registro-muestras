from models import (Analisis, Muestra)
from datetime import date
from exceptions import (ErrorEstado,ErrorNoEncontrado,ErrorValor,ErrorDuplicado)
import pytest


def test_analisis_sin_resultado():
    a = Analisis("A012","Conteo Enterobacterias", "ISO 21528-2", "UFC/g", 100)
    assert a.resultado is None
    assert a.fuera_especificacion is None

def test_analisis_sobre_limite():
    a = Analisis("A012","Conteo Enterobacterias", "ISO 21528-2", "UFC/g", 100)
    a._registrar_resultado(200)
    assert a.resultado == 200
    assert a.fuera_especificacion is True

def test_analisis_justo_limite():
    a = Analisis("A012","Conteo Enterobacterias", "ISO 21528-2", "UFC/g", 100)
    a._registrar_resultado(100)
    assert a.resultado == 100
    assert a.fuera_especificacion is False

def test_analisis_cero():
    a = Analisis("A012","Conteo Enterobacterias", "ISO 21528-2", "UFC/g", 100)
    a._registrar_resultado(0)
    assert a.resultado == 0
    assert a.fuera_especificacion is False

def test_analisis_valor_negativo():
    a = Analisis("A012","Conteo Enterobacterias", "ISO 21528-2", "UFC/g", 100)
    a._registrar_resultado(0)
    with pytest.raises(ErrorValor):
        a._registrar_resultado(-1)
    assert a.resultado == 0
    assert a.fuera_especificacion is False
    a._registrar_resultado(200)
    assert a.resultado == 200
    assert a.fuera_especificacion is True
    a._registrar_resultado(10)
    assert a.resultado == 10
    assert a.fuera_especificacion is False

def test_analisis_limite_cero():
    a = Analisis("A012","Conteo Enterobacterias", "ISO 21528-2", "UFC/g", 0)
    a._registrar_resultado(1)
    assert a.resultado == 1
    assert a.fuera_especificacion is True

# ---------- Funciones auxiliares ----------
def nuevo_analisis(codigo="A012", limite=100):
    return Analisis(codigo, "Conteo de prueba", "ISO 0000", "UFC/g", limite)

def muestra_con_analisis(*codigos):
    m = Muestra("M-0001", "0042", "Leche entera lote 123")
    for codigo in codigos:
        m.agregar_analisis(nuevo_analisis(codigo))
    return m

# ---------- Creación ----------
def test_muestra_creacion():
    m = Muestra("M-0001", "0042", "Leche entera lote 123")
    assert m.estado == "enviada"
    assert m.analisis == ()
    assert m.fecha_ingreso == date.today().isoformat()

def test_muestra_creacion_fecha_antigua():
    m = Muestra("M-0002", "0044", "Queso fresco", "2026-11-01")
    assert m.fecha_ingreso == "2026-11-01"


# ---------- Análisis ----------
def test_muestra_agregar_analisis():
    m = Muestra("M-0001", "0042", "Leche entera lote 123")
    m.agregar_analisis(nuevo_analisis("A012"))
    assert len(m.analisis) == 1

def test_muestra_agregar_analisis_repetido():
    m = Muestra("M-0001", "0042", "Leche entera lote 123")
    m.agregar_analisis(nuevo_analisis("A012"))
    with pytest.raises(ErrorDuplicado):
        m.agregar_analisis(nuevo_analisis("A012"))
    assert len(m.analisis) == 1                                    # no se agregó

def test_muestra_agregar_nuevo_analisis():
    m = Muestra("M-0001", "0042", "Leche entera lote 123")
    m.agregar_analisis(nuevo_analisis("A012"))
    m.agregar_analisis(nuevo_analisis("A013"))
    assert len(m.analisis) == 2
    assert isinstance(m.analisis, tuple)

# ---------- Avanzar estado ----------
def test_avanzar_estado():
    m = muestra_con_analisis("A012", "A013")
    m.avanzar_estado()
    assert m.estado == "confirmada"

def test_avanzar_estado_sin_analisis():
    sin_analisis = Muestra("M-0003", "0047", "Lechuga escarola")
    with pytest.raises(ErrorEstado):
        sin_analisis.avanzar_estado()
    assert sin_analisis.estado == "enviada"

def test_avanzar_estado_resultado_pendiente():
    m = muestra_con_analisis("A012", "A013")
    m.avanzar_estado()
    m.registrar_resultado("A012",50)                    # un resultado pendiente
    assert m.tiene_resultados_pendientes() is True
    with pytest.raises(ErrorEstado):
        m.avanzar_estado()
    assert m.estado == "confirmada"

def test_avanzar_estado_sin_resultado_pendiente():
    m = muestra_con_analisis("A012", "A013")
    m.avanzar_estado()
    m.registrar_resultado("A012",50)
    m.registrar_resultado("A013",30)                    # todos con resultado
    assert m.tiene_resultados_pendientes() is False
    m.avanzar_estado()
    assert m.estado == "liberada"

def test_avanzar_estado_muestra_liberada():
    m = muestra_con_analisis("A012", "A013")
    m.avanzar_estado()
    m.registrar_resultado("A012",50)
    m.registrar_resultado("A013",30)
    m.avanzar_estado()
    with pytest.raises(ErrorEstado):
        m.avanzar_estado()
    assert m.estado == "liberada"

# ---------- Cancelar ----------
def test_cancelar_muestra_enviada():
    enviada = muestra_con_analisis("A012")
    enviada.cancelar()
    assert enviada.estado == "cancelada"

def test_cancelar_muestra_confirmada():
    confirmada = muestra_con_analisis("A012")
    confirmada.avanzar_estado()
    confirmada.cancelar()
    assert confirmada.estado == "cancelada"

def test_cancelar_muestra_liberada():
    liberada = muestra_con_analisis("A012")
    liberada.avanzar_estado()
    liberada.registrar_resultado("A012",10)
    liberada.avanzar_estado()
    with pytest.raises(ErrorEstado):
        liberada.cancelar()
    assert liberada.estado == "liberada"

def test_cancelar_muestra_cancelada():
    cancelada = muestra_con_analisis("A012")
    cancelada.cancelar()
    with pytest.raises(ErrorEstado):
        cancelada.cancelar()
    with pytest.raises(ErrorEstado):
        cancelada.avanzar_estado()
    assert cancelada.estado == "cancelada"


# ---------- Registrar resultados desde Muestras ----------
def test_registrar_resultado_muestra_enviada():
    p = muestra_con_analisis("A012")
    with pytest.raises(ErrorEstado):
        p.registrar_resultado("A012", 200)
    assert p.analisis[0].resultado is None

def test_registrar_resultado_muestra_confirmada():
    p = muestra_con_analisis("A012")
    p.avanzar_estado()
    p.registrar_resultado("A012", 200)
    assert p.analisis[0].resultado == 200

def test_registrar_resultado_analisis_no_registrado():
    p = muestra_con_analisis("A012")
    p.avanzar_estado()
    with pytest.raises(ErrorNoEncontrado):
        p.registrar_resultado("A013", 100)
    
def test_registrar_resultado_negativo():
    p = muestra_con_analisis("A012")
    p.avanzar_estado()
    p.registrar_resultado("A012", 200)
    with pytest.raises(ErrorValor):
        p.registrar_resultado("A012", -10)    
    assert p.analisis[0].resultado == 200

def test_registrar_resultado_modificar():
    p = muestra_con_analisis("A012")
    p.avanzar_estado()
    p.registrar_resultado("A012", 200)
    p.registrar_resultado("A012",10)
    assert p.analisis[0].resultado == 10


# ---------- Registrar resultado: muestras liberadas y canceladas ----------
def test_registrar_resultado_muestra_liberada():
    liberada = muestra_con_analisis("A012")
    liberada.avanzar_estado()                                  # confirmada
    liberada.registrar_resultado("A012", 10)
    liberada.avanzar_estado()                                  # liberada
    assert liberada.estado == "liberada"
    with pytest.raises(ErrorEstado):
        liberada.registrar_resultado("A012", 99)
    assert liberada.analisis[0].resultado == 10                # conserva el anterior

def test_registrar_resultado_muestra_cancelada():
    cancelada = muestra_con_analisis("A012")
    cancelada.avanzar_estado()                                 # confirmada
    cancelada.registrar_resultado("A012", 20)
    cancelada.cancelar()
    assert cancelada.estado == "cancelada"
    with pytest.raises(ErrorEstado):
        cancelada.registrar_resultado("A012", 50)    
    assert cancelada.analisis[0].resultado == 20

# ---------- Registrar resultado: modificar un resultado y comprobar que cambia fuera de especificacion ----------
def test_registrar_resultado_fuera_especificacion():
    p = muestra_con_analisis("A012")
    p.avanzar_estado()
    p.registrar_resultado("A012", 200)
    assert p.analisis[0].fuera_especificacion is True
    
def test_registrar_resultado_modificar_fuera_especificacion():
    p = muestra_con_analisis("A012")
    p.avanzar_estado()
    p.registrar_resultado("A012", 200)
    p.registrar_resultado("A012", 10)
    assert p.analisis[0].fuera_especificacion is False

# ---------- Agregar análisis: solo en muestras enviadas ----------
def test_agregar_analisis_muestra_confirmada():
    confirmada = muestra_con_analisis("A012")
    confirmada.avanzar_estado()
    assert confirmada.estado == "confirmada"
    with pytest.raises(ErrorEstado):
        confirmada.agregar_analisis(nuevo_analisis("A013"))
    assert len(confirmada.analisis) == 1                       # no se agregó
    