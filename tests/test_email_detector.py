"""Prueba el detector de correos con textos normales y con errores reales del OCR."""
import pytest

from resguarda.detectors import EmailDetector
from resguarda.entities import EntityType

CASOS = [
    # Con "@"
    ("camila@empresa.cl", "camila@empresa.cl", 1.0),
    ("Escribir a camila.silva@empresa.cl.", "camila.silva@empresa.cl", 1.0),
    ("c_silva+1@mail.uchile.cl, gracias", "c_silva+1@mail.uchile.cl", 1.0),
    ("camila @ empresa.cl", "camila @ empresa.cl", 1.0),
    # Otro dominio, según las pistas
    ("Correo: csilvaQempresa.cl", "csilvaQempresa.cl", 0.9),
    ("Correo: csilvaempresa.cl", "csilvaempresa.cl", 0.9),
    ("csilvaQempresa.cl", "csilvaQempresa.cl", 0.5),
    ("camila.silvaQuchile.cl", "camila.silvaQuchile.cl", 0.7),
    ("(camila.silvaQuchile.cl)", "camila.silvaQuchile.cl", 0.7),
    # Leídos así por Tesseract en documentos con otros dominios
    ("Correo electrónico: contactohotmail. com", "contactohotmail. com", 0.9),
    ("Correo electrónico: contacto acme-chile.com", "contacto acme-chile.com", 0.9),
    (": maría-jose.lagosGestudiovega cl. :", "maría-jose.lagosGestudiovega cl", 0.7),
    ("Correo electrónico: loreto_vidal(Wtransportesandes. cl", "loreto_vidal(Wtransportesandes. cl", 0.9),
    ("Correo electrónico: loreto_vidal“Yhospitalcentral.cl", "loreto_vidal“Yhospitalcentral.cl", 0.9),
    ("benjamin.rojasQgmail.com es mi correo", "benjamin.rojasQgmail.com", 0.9),
    # Leídos así por Tesseract en el benchmark: proveedor conocido
    ("benjamin.rojasGY4gmail.com.", "benjamin.rojasGY4gmail.com", 0.9),
    ("benjamin.rojasYgmail.com.", "benjamin.rojasYgmail.com", 0.9),
    ("benjamin.rojasf2gmail.com.", "benjamin.rojasf2gmail.com", 0.9),
    ("francisca.soto(AMgmail.com", "francisca.soto(AMgmail.com", 0.9),
    ("josefa.munozGMoutlook.com", "josefa.munozGMoutlook.com", 0.9),
    ("benjamin.rojasoutlook.com", "benjamin.rojasoutlook.com", 0.9),
    ("benjamin.sepulveda(Qoútlook.com", "benjamin.sepulveda(Qoútlook.com", 0.9),
    ("benjamin. gonzalezQoutiook.com", "benjamin. gonzalezQoutiook.com", 0.9),
    # Leídos así por Tesseract en el benchmark: otros dominios
    ("camila.sepulveda(Ocorreo.cl.", "camila.sepulveda(Ocorreo.cl", 0.7),
    ("Camila.sepulvedaQcorreo.cl.", "Camila.sepulvedaQcorreo.cl", 0.7),
    ("benjamin. munoz(empresa.cl.", "benjamin. munoz(empresa.cl", 0.7),
    ("diego.gonzalezQMWempresa.cl.", "diego.gonzalezQMWempresa.cl", 0.7),
    ("* diego.gonzalezQempresa:ol.", "diego.gonzalezQempresa:ol", 0.7),
    ("tomas.rojasfUcorreo.al. ]", "tomas.rojasfUcorreo.al", 0.7),
    ("Correo electrónico: diego.martinezGW.empresa.cl", "diego.martinezGW.empresa.cl", 0.9),
    ("Correo electrónico: vicente.sotoMempresa.cl-", "vicente.sotoMempresa.cl", 0.9),
]

NO_SON_CORREOS = [
    "www.empresa.cl",
    "Correo: www.empresa.cl",
    "https://MiEmpresa.cl",
    "visita empresa.cl/contacto",
    "empresa.cl",
    "gmail.com",
    "usa outlook.com o mail.yahoo.com",
    "MercadoLibre.cl",
    "www.MercadoLibre.cl",
    "contacto(empresa.cl)",
    "Correo electrónico com",
    "hola com",
    "informe.final.pdf",
    "Contrato.FinalFirmado.docx",
    "RUT 12.345.678-5",
    "+56 9 1451 4170",
    "total $12.345.678",
    "Av. Libertador B. O'Higgins 1234, Ñuñoa",
]


def detectar(texto):
    entidades = EmailDetector().detect(texto)
    for e in entidades:
        assert e.type is EntityType.EMAIL
        assert e.source == "email"
        assert texto[e.start : e.end] == e.text
    return entidades


@pytest.mark.parametrize("texto, encontrado, score", CASOS)
def test_correo(texto, encontrado, score):
    assert [(e.text, e.score) for e in detectar(texto)] == [(encontrado, score)]


@pytest.mark.parametrize("texto", NO_SON_CORREOS)
def test_no_es_correo(texto):
    assert detectar(texto) == []


def test_dos_correos_en_un_texto():
    encontrados = detectar("camila@empresa.cl o benjamin.rojasQgmail.com")
    assert [e.text for e in encontrados] == ["camila@empresa.cl", "benjamin.rojasQgmail.com"]
