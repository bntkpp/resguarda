from .base import Box, OCREngine, OCRResult, Word
from .tesseract import TesseractEngine

ENGINES = ("tesseract", "paddleocr")


def get_engine(name: str, device: str | None = None) -> OCREngine:
    """Crea un motor por nombre. PaddleOCR se importa solo si se pide."""
    if name == "tesseract":
        return TesseractEngine()
    if name == "paddleocr":
        from .paddle import PaddleEngine

        return PaddleEngine(device=device)
    raise ValueError(f"Motor desconocido: {name}. Opciones: {', '.join(ENGINES)}")


__all__ = ["Box", "OCREngine", "OCRResult", "Word", "TesseractEngine", "get_engine", "ENGINES"]
