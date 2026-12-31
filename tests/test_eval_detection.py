"""Prueba el conteo de la medición con ejemplos pequeños, sin correr el OCR."""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from eval_detection import Item, alinear, cargar, clasificar, marcar_estricta, marcar_resguarda, marcas_de_mas, ubicar
from generate_documents import documento_variado

ORIGINAL = "Hola\nCorreo: ana.soto@sur.cl hoy\nChao"
CORREO = Item("EMAIL", 13, 28)


def test_el_ejemplo_esta_bien_armado():
    assert ORIGINAL[CORREO.start : CORREO.end] == "ana.soto@sur.cl"


def test_alinear_ignora_lo_que_sobra():
    assert alinear("abc", "xx abc yy") == [3, 4, 5]
    assert alinear("abc", "xx ac yy") == [3, None, 4]


def test_ubicar_encuentra_el_dato_con_letras_cambiadas():
    leido = "Hola\nCorreo: ana.soto(Osur.cl hoy\nChao"
    pos = ubicar(CORREO, ORIGINAL, leido)
    assert leido[min(pos) : max(pos) + 1] == "ana.soto(Osur.cl"


@pytest.mark.parametrize(
    "marcas, estado",
    [
        ([(13, 28, 1.0)], "encontrado"),
        ([(13, 21, 1.0), (22, 28, 1.0)], "encontrado"),  # solo queda el "@" a la vista
        ([(17, 28, 1.0)], "a medias"),
        ([(0, 4, 1.0)], "escapado"),
        ([], "escapado"),
    ],
)
def test_clasificar(marcas, estado):
    assert clasificar(ubicar(CORREO, ORIGINAL, ORIGINAL), marcas) == estado


def test_dato_ilegible_cuenta_como_escapado():
    leido = "Hola\nCorreo: ~~ %% // hoy\nChao"
    pos = ubicar(CORREO, ORIGINAL, leido)
    assert pos is None
    assert clasificar(pos, [(0, len(leido), 1.0)]) == "escapado"


def test_marcas_de_mas():
    marcas = [(0, 5, 1.0), (10, 15, 0.7), (20, 25, 0.4)]
    assert marcas_de_mas(marcas, [[1, 2]], [("FOLIO", [11, 12])]) == [("FOLIO", 10, 15, 0.7), ("OTRO", 20, 25, 0.4)]


def test_cargar_documentos_originales():
    gt = {"text": "RUT 1-9 fono 22 a@b.cl", "entities": {"RUT": "1-9", "PHONE": "22", "EMAIL": "a@b.cl", "PERSON": "x"}}
    datos, trampas = cargar(gt)
    assert [(d.tipo, gt["text"][d.start : d.end]) for d in datos] == [("RUT", "1-9"), ("PHONE", "22"), ("EMAIL", "a@b.cl")]
    assert trampas == []


@pytest.mark.parametrize("semilla", range(6))
def test_documento_variado_guarda_bien_las_posiciones(semilla):
    _, gt = documento_variado(random.Random(semilla), semilla)
    assert {d["type"] for d in gt["datos"]} == {"RUT", "PHONE", "EMAIL"}
    assert gt["trampas"]
    for x in gt["datos"] + gt["trampas"]:
        assert gt["text"][x["start"] : x["end"]] == x["value"]


def test_busqueda_estricta_no_tolera_errores_y_resguarda_si():
    texto = "RUT 24:647.530-K, +56 9,3652 1874, ana.sotoQgmail.com"
    assert marcar_estricta(texto) == []
    assert len(marcar_resguarda(texto)) == 3
