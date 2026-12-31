"""Detector de teléfonos chilenos tolerante a errores de OCR.

En simple: un teléfono no tiene dígito verificador, así que no hay cuenta
que hacer. Buscamos números con forma de teléfono y miramos las pistas de
alrededor: el "+56", una palabra como "teléfono" antes, o cómo vienen
agrupados los dígitos.
"""

from __future__ import annotations

import re

from ...entities import Entity, EntityType
from .confusiones import CONFUSIONES, DIGITO, mayoria_digitos
from .rut import PALABRA_RUT

# Entre grupos de dígitos: espacios y hasta dos signos, o nada.
SEP = r"[ \t]*[.,:)\-\u2013\u2014]{0,2}[ \t]*"

CANDIDATO = re.compile(
    rf"""
    (?: (?<![^\W_]) | (?=\+) | (?<=(?i:tel)) | (?<=(?i:cel)) | (?<=(?i:fono)) | (?<=(?i:celular)) )
    (?P<prefijo> \(? (?P<mas> \+ | 00 )? [ \t]* \(? [5S]6 {SEP} )?
    (?:
        (?P<simple> {DIGITO} {SEP} {DIGITO}{{4}} {SEP} {DIGITO}{{4}} )            # 9 1451 4170
      | (?P<pares> {DIGITO} (?: {SEP} {DIGITO}{{2}} ){{4}} )                      # 9 14 51 41 70
      | (?P<area> {DIGITO}{{2}} {SEP} {DIGITO}{{3}} {SEP} {DIGITO}{{4}} )         # 32 212 3456
      | (?P<trios> {DIGITO}{{3}} {SEP} {DIGITO}{{3}} {SEP} {DIGITO}{{3}} )        # 914 514 170
      | (?P<corto> {DIGITO}{{4}} {SEP} {DIGITO}{{4}} )                            # 2234 5678
    )
    (?(mas) \d? )   # con "+56" se tolera un dígito de más: "8250 o al" leído como "82500 al"
    (?!\d)
    """,
    re.VERBOSE,
)

# Una palabra de teléfono poco antes, sin otros números entre medio.
PALABRA_TELEFONO = re.compile(
    r"(?<![^\W_])(?:tel[eé]f[oó]nos?|tels?|fonos?|celular(?:es)?|cel|m[oó]vil(?:es)?|whatsapp|wsp)"
    r"(?![^\W\d_])[^\d\n]{0,20}\n?[^\w]*$",
    re.IGNORECASE,
)
CONTEXTO = 45  # cuántos caracteres hacia atrás se miran


class PhoneDetector:
    name = "phone"

    def detect(self, text: str) -> list[Entity]:
        entities: list[Entity] = []
        pos = 0
        while m := CANDIDATO.search(text, pos):
            score = self._score(m)
            if score is None:
                pos = m.start() + 1  # puede haber un teléfono que empiece dentro de lo descartado
                continue
            entities.append(Entity(EntityType.PHONE, m.start(), m.end(), m.group(), score, self.name))
            pos = m.end()
        return entities

    def _score(self, m: re.Match[str]) -> float | None:
        """Qué tan seguro es que el candidato sea un teléfono. None = no se marca."""
        forma = m.lastgroup  # cuál de las agrupaciones calzó
        cuerpo = m[forma]
        original = "".join(c for c in cuerpo if c.isalnum())
        if not mayoria_digitos(original):
            return None
        numero = original.translate(CONFUSIONES)

        antes = m.string[max(0, m.start() - CONTEXTO) : m.start()]
        con_mas = m["mas"] is not None
        if not con_mas and PALABRA_RUT.search(antes):
            return None
        if con_mas or PALABRA_TELEFONO.search(antes):
            # Con 8 dígitos falta el primero: es el formato antiguo o el OCR se lo comió.
            if forma == "corto":
                return 0.8
            return 1.0 if con_mas or numero[0] in "2345679" else None

        # Sin pistas alrededor solo se aceptan celulares: 9 dígitos que parten con 9.
        despues = m.string[m.end() : m.end() + 1]
        if forma == "corto" or numero[0] != "9" or despues.isalpha() or antes.rstrip().endswith("$"):
            return None
        if m["prefijo"]:  # "56 9 ...": el OCR perdió el "+"
            return 0.8
        if forma == "trios":
            # "914.514.170" es un monto; "914 514 170" puede ser un teléfono.
            return None if re.search(r"[.,:]", cuerpo) else 0.6
        agrupado = cuerpo != original
        return 0.8 if agrupado and forma in ("simple", "pares") else 0.6
