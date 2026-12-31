"""Contrato común para cualquier detector de datos personales.

En simple: todos los detectores reciben un texto y devuelven una lista de
fichas `Entity`. Así podemos sumar detectores sin tocar el resto del sistema.
"""

from __future__ import annotations

from typing import Protocol

from ..entities import Entity


class Detector(Protocol):
    name: str

    def detect(self, text: str) -> list[Entity]: ...
