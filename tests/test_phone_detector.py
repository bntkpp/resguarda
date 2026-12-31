"""Prueba el detector de teléfonos con textos normales y con errores reales del OCR."""
import pytest

from resguarda.detectors import PhoneDetector, RutDetector
from resguarda.entities import EntityType

CASOS = [
    # Con "+56"
    ("+56 9 1451 4170", "+56 9 1451 4170", 1.0),
    ("+56914514170", "+56914514170", 1.0),
    ("+56 9 14514170", "+56 9 14514170", 1.0),
    ("+56 914514170", "+56 914514170", 1.0),
    ("+56-9-1451-4170", "+56-9-1451-4170", 1.0),
    ("(+56) 9 1451 4170", "(+56) 9 1451 4170", 1.0),
    ("+56 9 14 51 41 70", "+56 9 14 51 41 70", 1.0),
    ("+56 9 I451 417O", "+56 9 I451 417O", 1.0),
    ("+56 2 2345 6789", "+56 2 2345 6789", 1.0),
    ("+56 32 212 3456", "+56 32 212 3456", 1.0),
    ("+56 1451 4170", "+56 1451 4170", 0.8),  # el OCR perdió el 9
    # Con una palabra antes
    ("Tel: 914514170", "914514170", 1.0),
    ("mi celular es 9 1451 4170", "9 1451 4170", 1.0),
    ("Teléfono de contacto: 2 2345 6789", "2 2345 6789", 1.0),
    ("Fono:\n(32) 212 3456", "32) 212 3456", 1.0),
    ("fono 2234 5678", "2234 5678", 0.8),
    # Solo el número
    ("9 1451 4170", "9 1451 4170", 0.8),
    ("9 14514170", "9 14514170", 0.8),
    ("56 9 1451 4170", "56 9 1451 4170", 0.8),  # el OCR perdió el "+"
    ("914514170", "914514170", 0.6),
    ("914 514 170", "914 514 170", 0.6),
    ("_914514170_", "914514170", 0.6),
    # Leídos así por Tesseract en el benchmark, con ruido fuerte
    ("Pueden contactarme al +56 9,3652 1874 o al correo", "+56 9,3652 1874", 1.0),
    (", Pueden contaciarme al:+56 9.3173 3027 0'al correo", "+56 9.3173 3027", 1.0),
    ("Teléfono: +56 9 23144857", "+56 9 23144857", 1.0),
    ("Pueden contactarme al +56.9 5234 5643-0 al correo", "+56.9 5234 5643", 1.0),
    ("Pueden contactarme al +56 9 1320 82500 al correo", "+56 9 1320 82500", 1.0),
    ("Teléfono: +56 9 3226. 8950", "+56 9 3226. 8950", 1.0),
]

NO_SON_TELEFONOS = [
    "22345678",
    "2234 5678",
    "2 2345 6789",  # un fijo sin pistas se confunde con cualquier número
    "folio 12345678",
    "RUT 12.345.678-5",
    "12345678-5",
    "9.061.189-5",
    "91.451.417-7",
    "RUT 914514170",
    "total $914.514.170",
    "914.514.170",
    "$914514170",
    "fecha 2026-11-30",
    "OC 20261130-1",
    "tarjeta 4539 1451 4170 1234",
    "tarjeta 9123 4567 8912 3456",
    "9145141701",
]


def detectar(texto):
    entidades = PhoneDetector().detect(texto)
    for e in entidades:
        assert e.type is EntityType.PHONE
        assert e.source == "phone"
        assert texto[e.start : e.end] == e.text
    return entidades


@pytest.mark.parametrize("texto, encontrado, score", CASOS)
def test_telefono(texto, encontrado, score):
    assert [(e.text, e.score) for e in detectar(texto)] == [(encontrado, score)]


@pytest.mark.parametrize("texto", NO_SON_TELEFONOS)
def test_no_es_telefono(texto):
    assert detectar(texto) == []


def test_dos_telefonos_en_un_texto():
    encontrados = detectar("Fono 2234 5678, 9 8765 4321")
    assert [e.text for e in encontrados] == ["2234 5678", "9 8765 4321"]


def test_numero_ambiguo_queda_en_ambos_detectores():
    texto = "914514177"  # parece celular y además su último dígito calza como RUT
    assert len(detectar(texto)) == 1
    assert len(RutDetector().detect(texto)) == 1
