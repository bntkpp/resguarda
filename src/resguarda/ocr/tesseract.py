"""Motor de OCR basado en Tesseract.

En simple: Tesseract mira la imagen, encuentra bloques de texto, los
separa en líneas y palabras, y adivina cada letra. Con `image_to_data`
nos entrega además la posición de cada palabra, que es lo que después
usaremos para tapar los datos personales en la imagen.
"""

from __future__ import annotations

import pytesseract
from PIL import Image

from .base import Box, OCRResult, Word


class TesseractEngine:
    name = "tesseract"

    def __init__(self, lang: str = "spa", psm: int = 3) -> None:
        # psm = "page segmentation mode": le dice a Tesseract qué esperar.
        # 3 = página completa con varios bloques de texto (lo más común).
        self.lang = lang
        self.config = f"--psm {psm}"

    def read(self, image: Image.Image) -> OCRResult:
        data = pytesseract.image_to_data(
            image, lang=self.lang, config=self.config, output_type=pytesseract.Output.DICT
        )
        words: list[Word] = []
        line_keys: dict[tuple[int, int, int], int] = {}
        for i, raw in enumerate(data["text"]):
            text = raw.strip()
            conf = float(data["conf"][i])
            if not text or conf < 0:  # conf -1 = bloque sin texto
                continue
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            line_id = line_keys.setdefault(key, len(line_keys))
            words.append(
                Word(
                    text=text,
                    box=Box(data["left"][i], data["top"][i], data["width"][i], data["height"][i]),
                    confidence=conf / 100,
                    line_id=line_id,
                )
            )
        return OCRResult(words=words, engine=self.name)
