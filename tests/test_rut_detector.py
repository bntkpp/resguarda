"""Prueba el detector de RUT con textos normales y con errores reales del OCR."""
import pytest

from resguarda.detectors import RutDetector
from resguarda.entities import EntityType

VALIDOS = [
    "RUT 12.345.678-5",
    "12345678-5",
    "RUT: 123456785",
    "12.345.678 - 5",
    "12. 345.678-5",
    "1.000.005-K",
    "1.000.005-k",
    "RUT 12.345.67B-5",
    "RUT I2.345.678-5",
    "RUT12.345.678-5",
    "RUT 7.425:389-K",
    "RUT.16.548.746-K",
    "RUT:-7.126.375-4",
    "RUT: .23.406.691-9",
    "12.345.678\u20135",
    "12.345.678\u20145",
    "R.U.T. N° 12.345.678-5",
    "RUT Nº12.345.678-5",
]

# Leídos así por Tesseract en el benchmark, con ruido fuerte.
FALLOS_REALES = [
    "RUT: 15.154,693-5",
    "RUT: 14.363:809-K",
    "Mi nombre es Tomás Rojas Silva, RUT 24:647.530-K, y escribo para",
    "RUT: 24:149.770-4",
    "Mi nombre es Valentina Díaz González, RUT 9:061.189-5, y escribo pára",
    "RUT: 22,543.773-4",
    "RUT: 13.505.853:K :",  # el guion leído como ":" o "."
    "Mi nombre es Tomás Silva Contreras, RUT 21.770.307.7. y escribo para",
    "_17.638.117-5 E +",  # una mancha leída como "_", sin "RUT" antes
    "17.638.117-5_",
]

NO_SON_RUT = [
    "folio 12345678",
    "total $12.345.678",
    "+56 9 1451 4170",
    "+56914514170",
    "+56 914514170",
    "fecha 2026-11-30",
    "OC 20261130-1",
    "tel 22345678-9",
    "RUT 999.999-3",  # menor a 1.000.000
    "+56 914514177",  # el dígito calza, pero es un teléfono
    "tel 1234 5674",  # el dígito calza, pero está agrupado como teléfono
    "SOBBOSB-0",  # letras que parecen dígitos
]


def detectar(texto):
    entidades = RutDetector().detect(texto)
    for e in entidades:
        assert e.type is EntityType.RUT
        assert e.source == "rut"
        assert texto[e.start : e.end] == e.text
    return entidades


@pytest.mark.parametrize("texto", VALIDOS + FALLOS_REALES)
def test_rut_valido(texto):
    assert [e.score for e in detectar(texto)] == [1.0]


@pytest.mark.parametrize(
    "texto, encontrado, score",
    [
        ("RUT 12.345.679-5", "12.345.679-5", 0.6),  # dígito inválido, con "RUT" antes
        ("RUT 123456795", "123456795", 0.6),
        ("RUT:\n12345679-5", "12345679-5", 0.6),
        ("123456785", "123456785", 0.7),  # sin "RUT" ni guion, dígito válido
        ("12.345.678 5", "12.345.678 5", 0.7),
        ("12.345.679-5", "12.345.679-5", 0.4),  # sin "RUT", dígito inválido, puntos y guion
    ],
)
def test_rut_con_menos_certeza(texto, encontrado, score):
    assert [(e.text, e.score) for e in detectar(texto)] == [(encontrado, score)]


@pytest.mark.parametrize("texto", NO_SON_RUT)
def test_no_es_rut(texto):
    assert detectar(texto) == []


def test_conserva_el_texto_original():
    assert [e.text for e in detectar("RUT I2.345.67B-5, Santiago")] == ["I2.345.67B-5"]


def test_dos_rut_en_un_texto():
    encontrados = detectar("RUT 12.345.678-5 y su cónyuge, 7.126.375-4.")
    assert [e.text for e in encontrados] == ["12.345.678-5", "7.126.375-4"]
