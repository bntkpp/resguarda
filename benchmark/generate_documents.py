"""Genera documentos sintéticos como imágenes, con datos personales ficticios.

En simple: fabricamos "cartas" y "formularios" falsos, los dibujamos como
si fueran una hoja escaneada y guardamos aparte el texto exacto que
contienen. Así podemos comparar lo que lee el OCR con la respuesta correcta.

Todos los datos son inventados. Nunca usamos documentos reales.

Uso:
    python benchmark/generate_documents.py --n 20 --out data/docs
    python benchmark/generate_documents.py --variado --n 24 --out data/variados
"""

from __future__ import annotations

import argparse
import io
import json
import random
import string
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from resguarda.detectors.rules.rut import dv_rut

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


# Documentos variados: más formatos y "trampas", números y textos que parecen
# datos personales pero no lo son. Los usa eval_detection.py.
DATOS_VARIADOS = {"RUT": "RUT", "PHONE": "PHONE", "FIJO": "PHONE", "EMAIL": "EMAIL"}
TRAMPAS = ("FOLIO", "MONTO", "FECHA", "ORDEN", "TARJETA", "WEB")
USUARIOS = ["{n}.{a}", "{i}{a}", "{n}_{a}", "{n}-{a}", "{i}.{a}", "{a}{d}", "ventas", "contacto"]
DOMINIOS_VARIADOS = [
    "gmail.com", "hotmail.com", "yahoo.es", "icloud.com", "pesqueraaustral.cl", "liceolosalerces.cl",
    "sol-naciente.com", "vinedosdelmaule.cl", "clinicasur.cl", "constructora-lira.cl",
]
WEBS = ["www.clinicasur.cl", "www.pagosenlinea.cl", "tiendalira.cl/contacto", "MercadoAustral.cl", "sol-naciente.com"]

PLANTILLAS_VARIADAS = [
    [
        "Boleta de honorarios N° {FOLIO}",
        "Fecha: {FECHA}",
        "",
        "{PERSON}",
        "{RUT}",
        "{PHONE}",
        "{EMAIL}",
        "",
        "Total a pagar: {MONTO}",
        "Pague antes del {FECHA} en {WEB}",
    ],
    [
        "Estimada {PERSON}:",
        "",
        "Su solicitud {FOLIO} fue recibida el {FECHA}.",
        "Registramos el RUT {RUT} y el teléfono {FIJO}.",
        "También puede llamarnos al {PHONE}",
        "o escribir a {EMAIL}.",
        "El monto aprobado es {MONTO}, según la orden {ORDEN}.",
        "Más información en {WEB}.",
    ],
    [
        "FACTURA {FOLIO}",
        "",
        "Cliente: {PERSON}, {RUT}",
        "Contacto: {EMAIL}, {PHONE}",
        "Representante: {PERSON}, RUN {RUT}",
        "Pago con tarjeta {TARJETA}",
        "Código de seguimiento {FOLIO}",
        "Orden de compra {ORDEN} por {MONTO}",
        "Fono: {FIJO}",
    ],
]


def valor_variado(campo: str, rng: random.Random) -> str:
    """Inventa un valor para un campo de las plantillas variadas."""
    def cuatro() -> str:
        return str(rng.randint(1000, 9999))

    if campo == "PERSON":
        return f"{rng.choice(NOMBRES)} {rng.choice(APELLIDOS)} {rng.choice(APELLIDOS)}"
    if campo == "RUT":
        rut = rut_falso(rng)
        return rng.choice([rut, rut, rut.replace(".", ""), rut.replace(".", "").replace("-", "")])
    if campo == "PHONE":
        a, b = cuatro(), cuatro()
        return rng.choice([f"+56 9 {a} {b}", f"+569{a}{b}", f"9 {a} {b}", f"9{a}{b}"])
    if campo == "FIJO":
        a, b = cuatro(), cuatro()
        return rng.choice([f"+56 2 2{a[1:]} {b}", f"2 2{a[1:]} {b}", f"(32) 2{a[2:]} {b}"])
    if campo == "EMAIL":
        nombre, apellido = (rng.choice(x).lower() for x in (NOMBRES, APELLIDOS))
        usuario = rng.choice(USUARIOS).format(n=nombre, a=apellido, i=nombre[0], d=rng.randint(10, 99))
        for con, sin in zip("áéíóúñ", "aeioun"):
            usuario = usuario.replace(con, sin)
        return f"{usuario}@{rng.choice(DOMINIOS_VARIADOS)}"
    if campo == "FOLIO":
        return str(rng.randint(10_000_000, 999_999_999))  # 8 o 9 dígitos, como un RUT o un celular
    if campo == "MONTO":
        return f"${rng.randint(100_000, 99_999_999):,}".replace(",", ".")
    if campo == "FECHA":
        dia, mes = rng.randint(1, 28), rng.randint(1, 12)
        return rng.choice([f"{dia:02d}-{mes:02d}-2026", f"{dia:02d}/{mes:02d}/2026", f"2026-{mes:02d}-{dia:02d}"])
    if campo == "ORDEN":
        return f"2026{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}-{rng.randint(1, 9)}"
    if campo == "TARJETA":
        return " ".join(cuatro() for _ in range(4))
    if campo == "WEB":
        return rng.choice(WEBS)
    raise ValueError(f"Campo desconocido: {campo}")


def documento_variado(rng: random.Random, i: int) -> tuple[list[str], dict]:
    """Rellena una plantilla variada y anota la posición de cada dato y de cada trampa."""
    lineas: list[str] = []
    datos: list[dict] = []
    trampas: list[dict] = []
    inicio = 0  # posición de la línea en el texto, que no incluye las líneas vacías
    for plantilla in PLANTILLAS_VARIADAS[i % len(PLANTILLAS_VARIADAS)]:
        linea = ""
        for literal, campo, _, _ in string.Formatter().parse(plantilla):
            linea += literal
            if campo is None:
                continue
            valor = valor_variado(campo, rng)
            start = inicio + len(linea)
            ficha = {"type": DATOS_VARIADOS.get(campo, campo), "value": valor, "start": start, "end": start + len(valor)}
            if campo in DATOS_VARIADOS:
                datos.append(ficha)
            elif campo in TRAMPAS:
                trampas.append(ficha)
            linea += valor
        lineas.append(linea)
        if linea:
            inicio += len(linea) + 1
    return lineas, {"text": "\n".join(x for x in lineas if x), "datos": datos, "trampas": trampas}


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
    p.add_argument("--variado", action="store_true", help="más formatos y trampas, para eval_detection.py")
    args = p.parse_args()

    rng = random.Random(args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    for i in range(args.n):
        if args.variado:
            lineas, gt = documento_variado(rng, i)
        else:
            datos = persona(rng)
            lineas = [l.format(**datos) for l in PLANTILLAS[i % len(PLANTILLAS)]]
            gt = {"text": "\n".join(l for l in lineas if l), "entities": datos}
        limpia = render(lineas)
        for nivel in ("limpio", "leve", "fuerte"):
            ensuciar(limpia, nivel, rng).save(args.out / f"doc{i:03d}_{nivel}.png")
        (args.out / f"doc{i:03d}.json").write_text(
            json.dumps(gt, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    print(f"{args.n} documentos x 3 niveles de ruido en {args.out}")


if __name__ == "__main__":
    main()
