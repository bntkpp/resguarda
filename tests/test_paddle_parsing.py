"""Prueba el motor PaddleOCR sin instalarlo, con una respuesta simulada."""
import sys
import types

import numpy as np
from PIL import Image

from resguarda.ocr.paddle import split_line_into_words


def test_split_line_into_words_reparte_el_ancho():
    words = split_line_into_words("RUT: 12.345.678-5", 100, 10, 270, 40, 0.98, line_id=0)
    assert [w.text for w in words] == ["RUT:", "12.345.678-5"]
    assert words[0].box.left == 100
    assert words[-1].box.right == 270
    assert words[0].box.right <= words[1].box.left


def test_paddle_engine_con_respuesta_simulada(monkeypatch):
    class FakeResult:
        def __init__(self):
            self.json = {"res": {
                "rec_texts": ["segundo renglón", "Primer", "renglón"],
                "rec_scores": [0.9, 0.95, 0.97],
                "rec_boxes": np.array([[50, 100, 300, 130], [50, 12, 150, 38], [170, 10, 300, 40]], dtype=np.int16),
            }}

    class FakePaddleOCR:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def predict(self, arr):
            assert arr.ndim == 3
            return [FakeResult()]

    monkeypatch.setitem(sys.modules, "paddleocr", types.SimpleNamespace(PaddleOCR=FakePaddleOCR))
    from resguarda.ocr.paddle import PaddleEngine

    result = PaddleEngine(device="cpu").read(Image.new("L", (400, 200), 255))
    assert result.text == "Primer renglón\nsegundo renglón"
