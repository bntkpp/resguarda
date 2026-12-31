"""Mide cuántos datos personales encuentra el sistema completo: OCR + detectores.

En simple: para cada RUT, teléfono y correo del documento original buscamos
dónde quedó en el texto que leyó el OCR y revisamos si los detectores lo
marcaron entero, a medias o nada. También contamos las "trampas" (folios,
montos, páginas web...) que se marcaron por error.

Un dato que el OCR no pudo leer cuenta como escapado: el programa no lo ve,
pero una persona que mire la imagen quizás sí.

Uso:
    python benchmark/generate_documents.py --variado --n 24 --out data/variados
    python benchmark/eval_detection.py --docs data/variados
    python benchmark/eval_detection.py --docs data/variados --engine paddleocr --device cpu
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eval_ocr import leer_json

from resguarda.detectors import EmailDetector, PhoneDetector, RutDetector
from resguarda.ocr import ENGINES, get_engine

TIPOS = ("RUT", "PHONE", "EMAIL")
NIVELES = ("limpio", "leve", "fuerte")
COLUMNAS = ("perfecto", *NIVELES)  # "perfecto" = texto original, sin pasar por el OCR
ESTADOS = ("encontrado", "a medias", "escapado")
MAX_ERRORES = 0.5  # con más de la mitad de las letras mal, el dato se considera ilegible

Marca = tuple[int, int, float]  # inicio, fin, puntaje

# El "antes": lo que haría una búsqueda que no tolera errores del OCR.
ESTRICTA = re.compile(
    r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b"
    r"|\+56 ?9 ?\d{4} ?\d{4}\b"
    r"|[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+"
)


@dataclass(frozen=True)
class Item:
    """Un dato personal o una trampa, con su posición en el texto original."""

    tipo: str
    start: int
    end: int


def marcar_estricta(texto: str) -> list[Marca]:
    return [(m.start(), m.end(), 1.0) for m in ESTRICTA.finditer(texto)]


def marcar_resguarda(texto: str) -> list[Marca]:
    detectores = (RutDetector(), PhoneDetector(), EmailDetector())
    return [(e.start, e.end, e.score) for d in detectores for e in d.detect(texto)]


def cargar(gt: dict) -> tuple[list[Item], list[Item]]:
    """Datos y trampas de un documento, sea de los originales o de los variados."""
    if "datos" in gt:
        return tuple([Item(x["type"], x["start"], x["end"]) for x in gt[k]] for k in ("datos", "trampas"))
    datos = []
    for tipo in TIPOS:
        valor = gt["entities"][tipo]
        inicio = gt["text"].index(valor)
        datos.append(Item(tipo, inicio, inicio + len(valor)))
    return datos, []


def alinear(linea: str, leido: str) -> list[int | None]:
    """Para cada letra de la línea original, su posición en el texto leído (None = se perdió).

    Es la misma idea de Levenshtein, pero la línea puede calzar en cualquier
    parte del texto leído sin costo por lo que sobra antes o después.
    """
    filas = [[0] * (len(leido) + 1)]
    for i, a in enumerate(linea, 1):
        prev, cur = filas[-1], [i]
        for j, b in enumerate(leido, 1):
            cur.append(min(prev[j - 1] + (a != b), prev[j] + 1, cur[j - 1] + 1))
        filas.append(cur)
    posiciones: list[int | None] = [None] * len(linea)
    i, j = len(linea), min(range(len(leido) + 1), key=filas[-1].__getitem__)
    while i > 0:
        if j > 0 and filas[i][j] == filas[i - 1][j - 1] + (linea[i - 1] != leido[j - 1]):
            i, j = i - 1, j - 1
            posiciones[i] = j
        elif filas[i][j] == filas[i - 1][j] + 1:
            i -= 1
        else:
            j -= 1
    return posiciones


def ubicar(item: Item, original: str, leido: str) -> list[int] | None:
    """Posiciones, en el texto leído, de las letras y números del dato. None = ilegible."""
    inicio = original.rfind("\n", 0, item.start) + 1
    fin = original.find("\n", item.end)
    linea = original[inicio : fin if fin >= 0 else len(original)]
    posiciones = alinear(linea, leido)
    pares = [(original[k], posiciones[k - inicio]) for k in range(item.start, item.end) if original[k].isalnum()]
    buenas = sum(p is not None and leido[p].lower() == c.lower() for c, p in pares)
    if buenas < len(pares) * MAX_ERRORES:
        return None
    return [p for _, p in pares if p is not None]


def clasificar(posiciones: list[int] | None, marcas: list[Marca]) -> str:
    if posiciones is None:
        return "escapado"
    tapadas = sum(any(a <= p < b for a, b, _ in marcas) for p in posiciones)
    return "encontrado" if tapadas == len(posiciones) else "a medias" if tapadas else "escapado"


def marcas_de_mas(
    marcas: list[Marca], datos: list[list[int] | None], trampas: list[tuple[str, list[int] | None]]
) -> list[tuple[str, int, int, float]]:
    """Marcas que no tocan ningún dato personal, con el tipo de trampa en que cayeron."""

    def toca(marca: Marca, posiciones: list[int] | None) -> bool:
        return any(marca[0] <= p < marca[1] for p in posiciones or [])

    sobrantes = []
    for marca in marcas:
        if not any(toca(marca, d) for d in datos):
            tipo = next((t for t, pos in trampas if toca(marca, pos)), "OTRO")
            sobrantes.append((tipo, *marca))
    return sobrantes


def leer_documentos(docs: Path, motor: str, device: str | None, releer: bool) -> dict[str, str]:
    """Lee las imágenes con el OCR y guarda lo leído, para no repetirlo en la próxima medición."""
    guardado = docs / f"lecturas_{motor}.json"
    cache = json.loads(guardado.read_text(encoding="utf-8")) if guardado.exists() and not releer else {}
    imagenes = sorted(docs.glob("doc*.png"))
    huella = {p.name: [p.stat().st_size, p.stat().st_mtime_ns] for p in imagenes}
    cache = {n: v for n, v in cache.items() if huella.get(n) == v["imagen"]}
    pendientes = [p for p in imagenes if p.name not in cache]
    if pendientes:
        if motor == "tesseract":  # varias lecturas a la vez, un hilo cada una; a PaddleOCR lo haría muy lento
            os.environ.setdefault("OMP_THREAD_LIMIT", "1")
        engine = get_engine(motor, device=device)
        hilos = 3 if motor == "tesseract" else 1
        with ThreadPoolExecutor(hilos) as ex:
            for i, (p, texto) in enumerate(zip(pendientes, ex.map(lambda p: _leer(engine, p), pendientes)), 1):
                cache[p.name] = {"imagen": huella[p.name], "texto": texto}
                guardado.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"[{i}/{len(pendientes)}] {p.name}", file=sys.stderr, flush=True)
    return {n: v["texto"] for n, v in cache.items()}


def _leer(engine, path: Path) -> str:
    with Image.open(path) as img:
        return engine.read(img).text


def imprimir_datos(titulo: str, conteo: dict[tuple[str, str], Counter]) -> None:
    print(f"\n{titulo}")
    print(f"{'':<20}" + "".join(f"{c:>12}" for c in COLUMNAS))
    for tipo in TIPOS:
        for estado in ESTADOS:
            celdas = "".join(
                f"{f'{conteo[c, tipo][estado]}/{sum(conteo[c, tipo].values())}':>12}" for c in COLUMNAS
            )
            print(f"{tipo:<7}{estado:<13}{celdas}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--docs", type=Path, default=Path("data/variados"))
    p.add_argument("--engine", choices=ENGINES, default="tesseract")
    p.add_argument("--device", default=None, help='solo PaddleOCR: "cpu" o "gpu:0"')
    p.add_argument("--releer", action="store_true", help="ignora las lecturas guardadas")
    args = p.parse_args()

    lecturas = leer_documentos(args.docs, args.engine, args.device, args.releer)
    metodos = {"Búsqueda estricta": marcar_estricta, "Detectores de resguarda": marcar_resguarda}
    conteos = {m: defaultdict(Counter) for m in metodos}
    trampas_total: Counter = Counter()
    trampas_marcadas = {m: Counter() for m in metodos}
    puntajes: Counter = Counter()
    fallos: list[str] = []
    de_mas: list[str] = []

    for gt_path in sorted(args.docs.glob("doc*.json")):
        gt = leer_json(gt_path)
        datos, trampas = cargar(gt)
        for columna in COLUMNAS:
            leido = gt["text"] if columna == "perfecto" else lecturas[f"{gt_path.stem}_{columna}.png"]
            pos_datos = [ubicar(d, gt["text"], leido) for d in datos]
            pos_trampas = [(t.tipo, ubicar(t, gt["text"], leido)) for t in trampas]
            trampas_total.update((columna, t.tipo) for t in trampas)
            for metodo, marcar in metodos.items():
                marcas = marcar(leido)
                for d, pos in zip(datos, pos_datos):
                    estado = clasificar(pos, marcas)
                    conteos[metodo][columna, d.tipo][estado] += 1
                    if marcar is marcar_resguarda and estado != "encontrado":
                        visto = leido[min(pos) : max(pos) + 1] if pos else "(ilegible)"
                        real = gt["text"][d.start : d.end]
                        fallos.append(f"  [{columna}] {estado}: {real}  ->  {visto!r}")
                sobrantes = marcas_de_mas(marcas, pos_datos, pos_trampas)
                # Una trampa marcada por dos detectores se cuenta una vez, con su mejor puntaje.
                unicos = {}
                for tipo, a, b, score in sorted(sobrantes, key=lambda s: s[3]):
                    clave = next((k for k in unicos if k[1] < b and a < k[2]), (tipo, a, b))
                    unicos[clave] = score
                for (tipo, a, b), score in unicos.items():
                    trampas_marcadas[metodo][columna, tipo] += 1
                    if marcar is marcar_resguarda:
                        puntajes[score] += 1
                        de_mas.append(f"  [{columna}] {tipo} ({score}): {leido[a:b]!r}")

    print(f"\nMotor: {args.engine}   Documentos: {args.docs}")
    for metodo in metodos:
        imprimir_datos(metodo, conteos[metodo])
    if trampas_total:
        tipos = sorted({t for _, t in trampas_total}) + ["OTRO"]
        for metodo in metodos:
            print(f"\nTapados de más: {metodo}")
            print(f"{'':<20}" + "".join(f"{c:>12}" for c in COLUMNAS))
            for tipo in tipos:
                celdas = "".join(
                    f"{str(trampas_marcadas[metodo][c, tipo]) + (f'/{trampas_total[c, tipo]}' if tipo != 'OTRO' else ''):>12}"
                    for c in COLUMNAS
                )
                print(f"{tipo:<20}{celdas}")
        print("\nPuntaje de lo tapado de más:", dict(sorted(puntajes.items())))
    if fallos:
        print("\nDatos que quedaron a la vista:\n" + "\n".join(fallos))
    if de_mas:
        print("\nTapados de más:\n" + "\n".join(de_mas))


if __name__ == "__main__":
    main()
