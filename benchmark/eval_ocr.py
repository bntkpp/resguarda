"""Mide qué tan bien lee el OCR.

En simple: comparamos letra por letra lo que leyó el motor con el texto
real. El CER (character error rate) es el porcentaje de letras que hay que
corregir para que queden iguales. 0% = perfecto.

También medimos algo más importante para nosotros: de los datos
personales (RUT, teléfono, correo...), cuántos quedaron leídos sin ningún error.
Si el OCR lee mal un RUT, después no lo vamos a detectar ni a tapar.

Uso:
    python benchmark/eval_ocr.py --docs data/docs --engine tesseract
    python benchmark/eval_ocr.py --docs data/docs --engine paddleocr --device gpu:0
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from resguarda.ocr import ENGINES, get_engine


def levenshtein(a: str, b: str) -> int:
    """Mínimo de letras a agregar, borrar o cambiar para pasar de a a b."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def normalizar(t: str) -> str:
    return " ".join(t.split())


def sin_espacios(t: str) -> str:
    """Quita todos los espacios en blanco (espacios, tabs, saltos de línea)."""
    return "".join(t.split())


def cer(referencia: str, leido: str) -> float:
    ref, hyp = normalizar(referencia), normalizar(leido)
    return levenshtein(ref, hyp) / max(len(ref), 1)


def leer_json(path: Path) -> dict:
    """Lee el JSON en UTF-8 (o cp1252, si se generó con una versión anterior en Windows)."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return json.loads(path.read_text(encoding="cp1252"))


def linea_mas_parecida(referencia: str, leido: str) -> str:
    """Busca, en lo que leyó el OCR, la línea que más se parece a la línea original."""
    lineas = [l for l in leido.splitlines() if l.strip()]
    return min(lineas, key=lambda l: levenshtein(referencia, l), default="")


def imprimir_tabla(titulo: str, resultados: dict[tuple[str, str], list[bool]]) -> None:
    """Imprime, por tipo de dato y nivel de ruido, el % de datos que se leyeron bien."""
    tipos = sorted({t for _, t in resultados})
    print(f"\n{titulo}")
    print(f"{'Tipo':<9}" + "".join(f"{n:>9}" for n in ("limpio", "leve", "fuerte")))
    for tipo in tipos:
        fila = "".join(
            f"{sum(resultados[(n, tipo)]) / len(resultados[(n, tipo)]):>9.0%}" for n in ("limpio", "leve", "fuerte")
        )
        print(f"{tipo:<9}{fila}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--docs", type=Path, default=Path("data/docs"))
    p.add_argument("--engine", choices=ENGINES, default="tesseract")
    p.add_argument("--device", default=None, help='solo PaddleOCR: "cpu" o "gpu:0"')
    args = p.parse_args()

    engine = get_engine(args.engine, device=args.device)
    primera = next(iter(sorted(args.docs.glob("doc*_limpio.png"))), None)
    if primera:  # calentamiento: la primera lectura carga los modelos y sería injustamente lenta
        print("Calentamiento (carga de modelos)...", file=sys.stderr, flush=True)
        engine.read(Image.open(primera))
    cers: dict[str, list[float]] = defaultdict(list)
    tiempos: dict[str, list[float]] = defaultdict(list)
    exactos: dict[tuple[str, str], list[bool]] = defaultdict(list)
    sin_esp: dict[tuple[str, str], list[bool]] = defaultdict(list)
    ejemplos_malos: list[str] = []

    gt_paths = sorted(args.docs.glob("doc*.json"))
    total = len(gt_paths) * 3
    hecho = 0
    inicio = time.perf_counter()
    for gt_path in gt_paths:
        gt = leer_json(gt_path)
        for nivel in ("limpio", "leve", "fuerte"):
            img = Image.open(gt_path.with_name(f"{gt_path.stem}_{nivel}.png"))
            t0 = time.perf_counter()
            leido = engine.read(img).text
            tiempos[nivel].append(time.perf_counter() - t0)
            hecho += 1
            faltan = (time.perf_counter() - inicio) / hecho * (total - hecho)
            print(
                f"[{hecho}/{total}] {gt_path.stem} {nivel:<6} {tiempos[nivel][-1]:5.1f}s"
                f"  (faltan ~{faltan / 60:.1f} min)",
                file=sys.stderr,
                flush=True,
            )
            cers[nivel].append(cer(gt["text"], leido))
            plano = normalizar(leido)
            pegado = sin_espacios(leido)
            for tipo, valor in gt["entities"].items():
                ok = normalizar(valor) in plano
                exactos[(nivel, tipo)].append(ok)
                sin_esp[(nivel, tipo)].append(sin_espacios(valor) in pegado)
                if not ok and len(ejemplos_malos) < 8 and nivel != "fuerte":
                    linea_gt = next(l for l in gt["text"].splitlines() if valor in l)
                    ejemplos_malos.append(
                        f"[{nivel}] {tipo}\n   esperaba: {linea_gt}\n   leyó:     {linea_mas_parecida(linea_gt, leido)}"
                    )

    print(f"\nMotor: {engine.name}\n")
    print(f"{'Ruido':<8} {'CER':>7} {'seg/pág':>8}")
    for nivel in ("limpio", "leve", "fuerte"):
        c = sum(cers[nivel]) / len(cers[nivel])
        t = sum(tiempos[nivel]) / len(tiempos[nivel])
        print(f"{nivel:<8} {c:>6.1%} {t:>8.2f}")

    imprimir_tabla("Datos personales leídos sin errores (exacto)", exactos)
    imprimir_tabla("Datos personales leídos sin errores (ignorando espacios)", sin_esp)
    if ejemplos_malos:
        print("\nAlgunos fallos:")
        print("\n".join(ejemplos_malos))


if __name__ == "__main__":
    main()
