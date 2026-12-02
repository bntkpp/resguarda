"""Dibuja sobre la imagen las cajas de cada palabra que leyó el OCR.

En simple: es como pasar un destacador por cada palabra que el computador
reconoció. Verde = muy seguro, naranjo = dudoso, rojo = probablemente mal leída.

Uso:
    python benchmark/show_boxes.py data/docs/doc000_leve.png out/cajas.png
    python benchmark/show_boxes.py data/docs/doc000_leve.png out/cajas_paddle.png paddleocr
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from resguarda.ocr import get_engine  # noqa: E402


def main(entrada: str, salida: str, motor: str = "tesseract") -> None:
    img = Image.open(entrada).convert("RGB")
    result = get_engine(motor).read(img)
    draw = ImageDraw.Draw(img)
    for w in result.words:
        color = (40, 160, 60) if w.confidence >= 0.9 else (230, 140, 0) if w.confidence >= 0.6 else (210, 40, 40)
        b = w.box
        draw.rectangle([b.left, b.top, b.right, b.bottom], outline=color, width=2)
    img.save(salida)
    print(result.text)


if __name__ == "__main__":
    main(*sys.argv[1:4])
