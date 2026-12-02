"""Contrato común para cualquier motor de OCR.

En simple: no importa qué motor usemos (Tesseract, PaddleOCR u otro),
todos deben devolver lo mismo: una lista de palabras, cada una con su
texto, el rectángulo donde aparece en la imagen y qué tan seguro está
el motor de haberla leído bien.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from PIL import Image


@dataclass(frozen=True)
class Box:
    """Rectángulo en píxeles: esquina superior izquierda + ancho y alto."""

    left: int
    top: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height


@dataclass(frozen=True)
class Word:
    text: str
    box: Box
    confidence: float  # 0.0 a 1.0
    line_id: int  # palabras con el mismo line_id están en la misma línea


@dataclass
class OCRResult:
    words: list[Word] = field(default_factory=list)
    engine: str = ""

    @property
    def text(self) -> str:
        """Reconstruye el texto respetando los saltos de línea."""
        lines: dict[int, list[str]] = {}
        for w in self.words:
            lines.setdefault(w.line_id, []).append(w.text)
        return "\n".join(" ".join(ws) for _, ws in sorted(lines.items()))


class OCREngine(Protocol):
    name: str

    def read(self, image: Image.Image) -> OCRResult: ...
