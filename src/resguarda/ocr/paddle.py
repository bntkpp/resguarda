"""Motor de OCR basado en PaddleOCR 3.x.

En simple: PaddleOCR trabaja en dos pasos con redes neuronales.
1. Un "detector" busca en la imagen las zonas donde hay texto (renglones).
2. Un "reconocedor" lee cada renglón completo de una vez, como una
   secuencia, en vez de letra por letra.

Diferencia importante con Tesseract: PaddleOCR entrega cajas por
RENGLÓN, no por palabra. Como nosotros necesitamos cajas por palabra
(para tachar solo el RUT y no la línea entera), repartimos el ancho del
renglón entre sus palabras según cuántas letras tiene cada una. Es una
aproximación que funciona bien con letra de imprenta.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image

from .base import Box, OCRResult, Word


def split_line_into_words(text: str, x0: int, y0: int, x1: int, y1: int, score: float, line_id: int) -> list[Word]:
    """Reparte la caja de un renglón entre sus palabras, proporcional a su largo."""
    tokens = text.split()
    if not tokens:
        return []
    total_chars = len(text)
    width = max(x1 - x0, 1)
    words: list[Word] = []
    cursor = 0
    for tok in tokens:
        start = text.index(tok, cursor)
        end = start + len(tok)
        cursor = end
        left = x0 + round(width * start / total_chars)
        right = x0 + round(width * end / total_chars)
        words.append(Word(text=tok, box=Box(left, y0, max(right - left, 1), y1 - y0), confidence=score, line_id=line_id))
    return words


class PaddleEngine:
    name = "paddleocr"

    def __init__(self, device: str | None = None, lang: str | None = None) -> None:
        from paddleocr import PaddleOCR  # se importa aquí para que sea opcional

        kwargs: dict[str, Any] = {
            # Apagamos los módulos para fotos torcidas o arrugadas: nuestros
            # documentos son escaneos planos y así va más rápido.
            "use_doc_orientation_classify": False,
            "use_doc_unwarping": False,
            "use_textline_orientation": False,
        }
        if device:
            kwargs["device"] = device  # "cpu" o "gpu:0"
        if not device or device.startswith("cpu"):
            # Paddle 3.x tiene un bug con oneDNN en CPU ("ConvertPirAttribute2
            # RuntimeAttribute not support ArrayAttribute"). Lo apagamos: es un
            # poco más lento pero funciona.
            kwargs["enable_mkldnn"] = False
        if lang:
            kwargs["lang"] = lang
        self._ocr = PaddleOCR(**kwargs)

    def read(self, image: Image.Image) -> OCRResult:
        arr = np.array(image.convert("RGB"))[:, :, ::-1]  # PaddleOCR espera BGR, como OpenCV
        words: list[Word] = []
        line_id = 0
        for res in self._ocr.predict(arr):
            data = res.json
            data = data.get("res", data)
            texts = data.get("rec_texts", [])
            scores = data.get("rec_scores", [])
            boxes = data.get("rec_boxes", [])
            # Orden de lectura: de arriba hacia abajo y, dentro de un mismo
            # renglón, de izquierda a derecha. Agrupamos por el centro vertical
            # para que dos trozos del mismo renglón no se desordenen por 1 píxel.
            def renglon(box) -> int:
                return round((int(box[1]) + int(box[3])) / 2 / 20)

            lines = sorted(zip(texts, scores, boxes), key=lambda t: (renglon(t[2]), int(t[2][0])))
            ultimo = None
            for text, score, box in lines:
                if ultimo is not None and renglon(box) != ultimo:
                    line_id += 1  # trozos del mismo renglón comparten line_id
                ultimo = renglon(box)
                x0, y0, x1, y1 = (int(v) for v in box)
                words.extend(split_line_into_words(text, x0, y0, x1, y1, float(score), line_id))
            line_id += 1
        return OCRResult(words=words, engine=self.name)
