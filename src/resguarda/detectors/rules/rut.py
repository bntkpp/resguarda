"""Detector de RUT tolerante a errores de OCR.

En simple: primero busca algo con forma de RUT, aunque los puntos o algún
dígito estén mal leídos. Después revisa que el dígito verificador calce.
Si no calza, solo lo marca cuando hay otra pista fuerte: la palabra "RUT"
antes, o los puntos y el guion en su lugar.
"""

from __future__ import annotations

import re

from ...entities import Entity, EntityType
from .confusiones import CONFUSIONES, DIGITO, mayoria_digitos

RUT_MINIMO = 1_000_000

# Un punto (o ":" o "," mal leídos) con espacios sobrantes. También puede faltar.
SEPARADOR = r"[ \t]*[.,:]?[ \t]*"

CANDIDATO = re.compile(
    rf"""
    (?: (?<=(?i:RU[TN])) | (?<![^\Wº_]) )    # empieza tras "RUT"/"RUN" o fuera de otra palabra o número
    (?P<millones> {DIGITO}{{1,2}} )
    (?P<sep1> {SEPARADOR} )
    (?P<miles> {DIGITO}{{3}} )
    (?P<sep2> {SEPARADOR} )
    (?P<unidades> {DIGITO}{{3}} )
    [ \t]* (?: (?P<guion> [-\u2013\u2014] ) | [.,:] )? [ \t]*   # el guion a veces se lee como punto
    (?P<dv> [0-9OoIlSBKk] )
    (?![^\W_])                               # no sigue otra letra o dígito ("_" suele ser una mancha)
    """,
    re.VERBOSE,
)

# "RUT", "RUN" o "R.U.T." justo antes: entre medio solo signos, espacios o "N°".
PALABRA_RUT = re.compile(r"(?<![^\W_])R\.?U\.?[TN](?:[^\w]*N[°ºo])?[^\w]*$", re.IGNORECASE)
# "+56" o "+56 9" justo antes: lo que sigue es un teléfono.
PREFIJO_TELEFONO = re.compile(r"\+[ \t]*56[ \t).\-]*(?:9[ \t.\-]*)?$")
CONTEXTO = 20  # cuántos caracteres hacia atrás se miran


def dv_rut(numero: int) -> str:
    """Dígito verificador del RUT (algoritmo módulo 11)."""
    total, factor = 0, 2
    for d in reversed(str(numero)):
        total += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - total % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


class RutDetector:
    name = "rut"

    def detect(self, text: str) -> list[Entity]:
        entities: list[Entity] = []
        pos = 0
        while m := CANDIDATO.search(text, pos):
            score = self._score(m)
            if score is None:
                pos = m.start() + 1  # puede haber un RUT que empiece dentro de lo descartado
                continue
            entities.append(Entity(EntityType.RUT, m.start(), m.end(), m.group(), score, self.name))
            pos = m.end()
        return entities

    def _score(self, m: re.Match[str]) -> float | None:
        """Qué tan seguro es que el candidato sea un RUT. None = no se marca."""
        original = m["millones"] + m["miles"] + m["unidades"]
        if not mayoria_digitos(original):
            return None
        numero = int(original.translate(CONFUSIONES))
        if numero < RUT_MINIMO:
            return None

        antes = m.string[max(0, m.start() - CONTEXTO) : m.start()]
        con_palabra = PALABRA_RUT.search(antes) is not None
        dv_valido = m["dv"].translate(CONFUSIONES).upper() == dv_rut(numero)
        if con_palabra:
            return 1.0 if dv_valido else 0.6
        if PREFIJO_TELEFONO.search(antes):
            return None

        if m["guion"]:
            if dv_valido:
                return 1.0
            # Puntos y guion en su lugar: probablemente un RUT con un dígito mal leído.
            return 0.4 if m["sep1"].strip() and m["sep2"].strip() else None
        # Sin guion ni "RUT" se exige agrupación pareja: "1451 4170" es un teléfono.
        return 0.7 if dv_valido and bool(m["sep1"]) == bool(m["sep2"]) else None
