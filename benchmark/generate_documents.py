"""Genera documentos sintéticos como imágenes, con datos personales ficticios.

En simple: fabricamos "cartas" y "formularios" falsos, los dibujamos como
si fueran una hoja escaneada y guardamos aparte el texto exacto que
contienen. Así podemos comparar lo que lee el OCR con la respuesta correcta.

Todos los datos son inventados. Nunca usamos documentos reales.

Uso:
    python benchmark/generate_documents.py --n 20 --out data/docs
"""

from __future__ import annotations

import argparse
import io
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FUENTES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",  # Linux
    "C:/Windows/Fonts/arial.ttf",  # Windows
    "/System/Library/Fonts/Supplemental/Arial.ttf",  # Mac
]
FONT = next((f for f in FUENTES if Path(f).exists()), FUENTES[0])

NOMBRES = ["Camila", "Diego", "Valentina", "Matías", "Francisca", "Benjamín", "Josefa", "Tomás", "Antonia", "Vicente"]
APELLIDOS = ["González", "Muñoz", "Rojas", "Díaz", "Pérez", "Soto", "Contreras", "Silva", "Martínez", "Sepúlveda"]
CALLES = ["Av. Providencia", "Calle Los Aromos", "Pasaje El Roble", "Av. Libertador B. O'Higgins", "Calle Ñuble"]
COMUNAS = ["Ñuñoa", "Providencia", "Maipú", "Valparaíso", "Concepción", "La Florida"]
DOMINIOS = ["gmail.com", "correo.cl", "empresa.cl", "outlook.com"]


def dv_rut(numero: int) -> str:
    """Dígito verificador del RUT (algoritmo módulo 11)."""
    total, factor = 0, 2
    for d in reversed(str(numero)):
        total += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - total % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def rut_falso(rng: random.Random) -> str:
    n = rng.randint(5_000_000, 25_000_000)
    return f"{n:,}".replace(",", ".") + "-" + dv_rut(n)


def persona(rng: random.Random) -> dict[str, str]:
    nombre = rng.choice(NOMBRES)
    apellido = rng.choice(APELLIDOS)
    usuario = f"{nombre}.{apellido}".lower()
    for a, b in zip("áéíóúñ", "aeioun"):
        usuario = usuario.replace(a, b)
    return {
        "PERSON": f"{nombre} {apellido} {rng.choice(APELLIDOS)}",
        "RUT": rut_falso(rng),
        "PHONE": f"+56 9 {rng.randint(1000, 9999)} {rng.randint(1000, 9999)}",
        "EMAIL": f"{usuario}@{rng.choice(DOMINIOS)}",
        "ADDRESS": f"{rng.choice(CALLES)} {rng.randint(100, 3999)}, {rng.choice(COMUNAS)}",
    }


PLANTILLAS = [
    [
        "Santiago, 14 de noviembre de 2026",
        "",
        "Señores Servicio al Cliente:",
        "",
        "Mi nombre es {PERSON}, RUT {RUT}, y escribo para",
        "reclamar por un cobro duplicado en mi cuenta del mes pasado.",
        "Pueden contactarme al {PHONE} o al correo",
        "{EMAIL}.",
        "Mi dirección es {ADDRESS}.",
        "",
        "Atentamente,",
        "{PERSON}",
    ],
    [
        "FORMULARIO DE SOLICITUD",
        "",
        "Nombre completo: {PERSON}",
        "RUT: {RUT}",
        "Teléfono: {PHONE}",
        "Correo electrónico: {EMAIL}",
        "Domicilio: {ADDRESS}",
        "",
        "Motivo: solicito la actualización de mis datos de contacto",
        "y la emisión de un nuevo certificado de cliente.",
    ],
]


def render(lineas: list[str], ancho: int = 1240, alto: int = 900) -> Image.Image:
    img = Image.new("L", (ancho, alto), 255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 28)
    y = 70
    for linea in lineas:
        draw.text((90, y), linea, font=font, fill=0)
        y += 48
    return img


def ensuciar(img: Image.Image, nivel: str, rng: random.Random) -> Image.Image:
    """Simula un escaneo: inclinación, desenfoque, baja resolución, manchas y JPEG."""
    if nivel == "limpio":
        return img
    angulo, blur, escala, calidad, manchas = {
        "leve": (1.0, 0.6, 0.8, 70, 300),
        "fuerte": (2.5, 1.2, 0.5, 30, 2500),
    }[nivel]
    img = img.rotate(rng.uniform(-angulo, angulo), expand=False, fillcolor=255)
    img = img.filter(ImageFilter.GaussianBlur(blur))
    w, h = img.size
    img = img.resize((int(w * escala), int(h * escala))).resize((w, h))
    draw = ImageDraw.Draw(img)
    for _ in range(manchas):
        x, y = rng.randrange(w), rng.randrange(h)
        draw.point((x, y), fill=rng.randint(0, 120))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=calidad)
    return Image.open(io.BytesIO(buf.getvalue())).convert("L")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--out", type=Path, default=Path("data/docs"))
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args()

    rng = random.Random(args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    for i in range(args.n):
        datos = persona(rng)
        lineas = [l.format(**datos) for l in PLANTILLAS[i % len(PLANTILLAS)]]
        limpia = render(lineas)
        for nivel in ("limpio", "leve", "fuerte"):
            ensuciar(limpia, nivel, rng).save(args.out / f"doc{i:03d}_{nivel}.png")
        texto = "\n".join(l for l in lineas if l)
        (args.out / f"doc{i:03d}.json").write_text(
            json.dumps({"text": texto, "entities": datos}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    print(f"{args.n} documentos x 3 niveles de ruido en {args.out}")


if __name__ == "__main__":
    main()
