"""Prueba de humo: Tesseract lee un documento sintético limpio casi sin errores."""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from eval_ocr import cer
from generate_documents import PLANTILLAS, dv_rut, persona, render

from resguarda.ocr import TesseractEngine


@pytest.mark.parametrize("numero, esperado", [(12345678, "5"), (11111111, "1"), (5126663, "3")])
def test_digito_verificador(numero, esperado):
    assert dv_rut(numero) == esperado


def test_tesseract_lee_documento_limpio():
    datos = persona(random.Random(0))
    lineas = [linea.format(**datos) for linea in PLANTILLAS[1]]
    resultado = TesseractEngine().read(render(lineas))
    texto_real = "\n".join(linea for linea in lineas if linea)
    assert cer(texto_real, resultado.text) < 0.05
    assert all(w.box.width > 0 for w in resultado.words)
