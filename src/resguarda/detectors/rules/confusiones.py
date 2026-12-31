"""Letras que el OCR suele poner en lugar de un dígito, compartidas por los detectores."""

from __future__ import annotations

DIGITO = "[0-9OoIlSB]"  # para expresiones regulares: un dígito o una letra que se le parece
CONFUSIONES = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "S": "5", "B": "8"})


def mayoria_digitos(texto: str) -> bool:
    """Evita convertir palabras en números: más de la mitad deben ser dígitos reales."""
    return sum(c.isdigit() for c in texto) * 2 > len(texto)
