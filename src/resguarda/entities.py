"""Contrato común para los datos personales encontrados.

En simple: cada vez que un detector encuentra un dato personal, lo informa
con la misma ficha: qué tipo de dato es, dónde empieza y termina en el
texto, y qué tan seguro está.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EntityType(Enum):
    RUT = "RUT"
    PHONE = "PHONE"
    EMAIL = "EMAIL"
    CARD = "CARD"
    PERSON = "PERSON"
    ADDRESS = "ADDRESS"


@dataclass(frozen=True)
class Entity:
    """Dato personal encontrado. Siempre se cumple texto[start:end] == entity.text."""

    type: EntityType
    start: int
    end: int  # posición siguiente al último carácter, como en los slices de Python
    text: str  # tal como aparece en el texto, con los errores del OCR
    score: float  # 0.0 a 1.0
    source: str  # nombre del detector que lo encontró
