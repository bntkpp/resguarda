"""Detector de correos tolerante a errores de OCR.

En simple: el OCR casi nunca lee bien el "@", así que no podemos depender
de él. Buscamos lo que lo rodea, un usuario pegado a un dominio, y la
huella que deja al leerse mal: "Q", "(O", "GY4" y parecidas.
"""

from __future__ import annotations

import re

from ...entities import Entity, EntityType

CON_ARROBA = re.compile(r"[^\W_][\w.+\-]*[ \t]?@[ \t]?[^\W_][\w\-]*(?:[.:,][^\W_][\w\-]*)*")

# Terminaciones reales y, aparte, cómo las daña el OCR (".al" u ":ol" por ".cl").
TLD = "cl|com|net|org|edu|gob|gov|info|io|es|ar|pe|co|mx|br"
TLD_DANADO = "ol|al|ci|c1|cI|con|corn|cam|eom|c0m"
CUERPO = r"(?<![\w.+\-]) (?P<cuerpo> [\w.+\-()\[\]{}|&*©®€¢“”]{3,80} )"  # usuario + huella del "@" + dominio
SIN_ARROBA = re.compile(
    rf"""
    {CUERPO}
    [.:,]
    (?: (?P<tld> {TLD} ) | {TLD_DANADO} )
    (?![^\W_])
    """,
    re.VERBOSE,
)

# "contactohotmail. com" o "estudioQvega cl": el OCR agregó un espacio o se comió el punto.
CON_ESPACIO = re.compile(rf"{CUERPO} (?: [ \t]?[.:,][ \t] | [ \t] ) (?P<tld> cl|com|net ) (?![^\W_])", re.VERBOSE)

# Proveedores conocidos al final, con las letras que el OCR suele confundir.
PROVEEDOR = re.compile(
    r"(?:[gG]m[aá][i1lí][l1iI]|[oO0][uúü]t[l1iI][o0ó]{2}k|[hH][o0ó]tm[aá][i1lí][l1iI]|[yY]ah[o0ó]{2}|[i1l]c[l1i][o0ó]ud)"
    r"(?:\.com)?$"
)
# Huella del "@": un signo o una mayúscula en medio de minúsculas, y hasta tres caracteres más.
HUELLA = re.compile(
    r"(?P<usuario>[^\W_][\w.+\-]*?[^\W_A-Z])"
    r"(?P<huella>[(\[{|&*©®€¢“”A-Z][A-Z0-9()\[\]{}|.]{0,3})"
    r"(?P<dominio>[^\W\d_A-Z][\w\-]*(?:\.[\w\-]+)*)$"
)

_PALABRA = r"(?<![^\W_])(?:correos?|e-?mails?|mails?)(?![^\W_])"
PALABRA_CERCA = re.compile(_PALABRA + r"[^\d\n]{0,25}\n?\W*$", re.IGNORECASE)
PALABRA_JUSTO_ANTES = re.compile(_PALABRA + r"(?:\W*electr[oó]nico)?\W*$", re.IGNORECASE)
# "benjamin. rojasQgmail.com": el OCR agregó un espacio después del punto.
USUARIO_PARTIDO = re.compile(r"(?<![\w.])[^\W\d_]{2,}\.[ \t]$")
# "Correo: contacto empresa.cl": el "@" se leyó como un espacio.
USUARIO_SEPARADO = re.compile(_PALABRA + r"(?:\W*electr[oó]nico)?[ \t]*:\s*(?P<usuario>[^\W_][\w.+\-]+[ \t])$", re.IGNORECASE)
CONTEXTO = 45  # cuántos caracteres hacia atrás se miran


class EmailDetector:
    name = "email"

    def detect(self, text: str) -> list[Entity]:
        entities = [self._entity(text, m.start(), m.end(), 1.0) for m in CON_ARROBA.finditer(text)]
        for patron in (SIN_ARROBA, CON_ESPACIO):
            for m in patron.finditer(text):
                if any(m.start() < e.end and e.start < m.end() for e in entities):
                    continue
                score = self._score(m)
                if score is not None:
                    signos = re.match(r"[\W_]*", m["cuerpo"]).end()  # un "(" o una mancha al principio
                    entities.append(self._entity(text, m.start() + signos, m.end(), score))
        return sorted(entities, key=lambda e: e.start)

    def _entity(self, text: str, start: int, end: int, score: float) -> Entity:
        antes = text[max(0, start - CONTEXTO) : start]
        partido = USUARIO_PARTIDO.search(antes)
        separado = USUARIO_SEPARADO.search(antes)
        if separado and score < 1.0:
            start -= len(separado["usuario"])
        elif partido and text[start].islower():
            start -= len(partido.group())
        return Entity(EntityType.EMAIL, start, end, text[start:end], score, self.name)

    def _score(self, m: re.Match[str]) -> float | None:
        """Qué tan seguro es que el candidato sea un correo sin "@". None = no se marca."""
        texto, cuerpo = m.string, m["cuerpo"].lstrip("()[]{}|&*©®€¢“”_.-+").rstrip(".")
        antes = texto[max(0, m.start() - CONTEXTO) : m.start()]
        # Páginas web: "www.empresa.cl", "https://...", "empresa.cl/contacto".
        if cuerpo.lower().startswith("www.") or antes.endswith("//") or re.match(r"/\w", texto[m.end() :]):
            return None

        proveedor = PROVEEDOR.search(cuerpo)
        if proveedor:
            usuario = cuerpo[: proveedor.start()]
            # "mail.yahoo.com" es una página; "gmail.com" solo, un dominio.
            if sum(c.islower() for c in usuario) >= 2 and not re.search(r"[^\W_A-Z]\.$", usuario):
                return 0.9
            return None

        huella = HUELLA.search(cuerpo)
        if huella:
            if huella["huella"] == "(" and texto[m.end() : m.end() + 1] == ")":
                return None  # "contacto(empresa.cl)" es un paréntesis de verdad
            if PALABRA_CERCA.search(antes):
                return 0.9
            if "." in huella["usuario"] or USUARIO_PARTIDO.search(antes):
                return 0.7
            # Una marca como "MercadoLibre.cl" parte con mayúscula; un usuario, casi nunca.
            return 0.5 if huella["usuario"][0].islower() else None
        # Sin huella: el "@" desapareció o quedó como espacio. Solo se acepta después de "correo:".
        if m.re is SIN_ARROBA and m["tld"] and (PALABRA_JUSTO_ANTES.search(antes) or USUARIO_SEPARADO.search(antes)):
            return 0.9
        return None
