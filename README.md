<p align="center">
  <img src="assets/logo.png" alt="resguarda" width="220">
</p>

<h1 align="center">resguarda</h1>

<p align="center">
  <img src="https://github.com/bntkpp/resguarda/actions/workflows/ci.yml/badge.svg" alt="CI">
</p>

Anonimización de datos personales chilenos (RUT, nombres, teléfonos, correos, direcciones) en documentos escaneados y texto, antes de enviarlos a un LLM.

> Estado: en desarrollo. Hoy incluye la capa de OCR (Tesseract y PaddleOCR) y un benchmark con documentos sintéticos. Ver la hoja de ruta más abajo.

## Primer hallazgo

Tesseract lee bien el texto general (CER bajo 1% en documentos limpios), pero **no reconoce el @ en ningún correo**: lo lee como O, Q o GO. Un detector de correos que exija el @ no encontraría ninguno. Por eso los detectores de la próxima etapa deben tolerar errores típicos del OCR.

## Instalación

1. Instala Tesseract **con el idioma español**:
   - Windows: el instalador de UB Mannheim (github.com/UB-Mannheim/tesseract/wiki). Durante la instalación, marca "Spanish" en *Additional language data*, y agrega la carpeta de instalación al PATH.
   - Mac: `brew install tesseract tesseract-lang`
   - Linux: `sudo apt install tesseract-ocr tesseract-ocr-spa`
2. Comprueba que funcione: `tesseract --list-langs` debe mostrar `spa`.
3. Crea un entorno e instala el proyecto:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Mac/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

## Probar

```bash
python benchmark/generate_documents.py --n 20 --out data/docs   # 20 documentos x 3 niveles de ruido
python benchmark/eval_ocr.py --docs data/docs                  # CER y datos personales bien leídos
python benchmark/show_boxes.py data/docs/doc000_fuerte.png out/cajas.png
```

## Segundo motor: PaddleOCR (Windows)

Con el entorno `.venv` activado, instala primero la versión para CPU, que es la más simple y siempre funciona:

```powershell
python -m pip install paddlepaddle==3.3.0 -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
python -m pip install paddleocr
python -c "import paddle; paddle.utils.run_check()"
```

Compara los dos motores sobre los mismos documentos:

```powershell
python .\benchmark\eval_ocr.py --docs .\data\docs --engine tesseract
python .\benchmark\eval_ocr.py --docs .\data\docs --engine paddleocr --device cpu
python .\benchmark\show_boxes.py .\data\docs\doc000_fuerte.png .\out\cajas_paddle.png paddleocr
```

La primera vez, PaddleOCR descarga sus modelos (algunos cientos de MB), así que tarda más.

**Opcional, usar la GPU (GTX 1650):** solo cuando la versión CPU ya funcione. Desinstala la de CPU e instala la de GPU para CUDA 11.8, que pide un driver de NVIDIA 452.39 o superior:

```powershell
python -m pip uninstall -y paddlepaddle
python -m pip install paddlepaddle-gpu==3.0.0 -i https://www.paddlepaddle.org.cn/packages/stable/cu118/
python .\benchmark\eval_ocr.py --docs .\data\docs --engine paddleocr --device gpu:0
```

## Tests

```powershell
python -m pytest -q
```

## Estructura actual

```
src/resguarda/ocr/base.py        contrato común: palabras + cajas + confianza
src/resguarda/ocr/tesseract.py   motor Tesseract
src/resguarda/ocr/paddle.py      motor PaddleOCR (opcional)
benchmark/generate_documents.py  documentos sintéticos con ruido de escaneo
benchmark/eval_ocr.py            medición de CER y de datos personales leídos
benchmark/show_boxes.py          dibuja las cajas que detectó el OCR
tests/                           pruebas automáticas
```

## Hoja de ruta

- [x] OCR con Tesseract y benchmark de CER
- [x] PaddleOCR como segundo motor
- [ ] Detectores de RUT, teléfono, correo y tarjeta, tolerantes a errores de OCR
- [ ] NER en español para nombres y direcciones
- [ ] Sustitutos realistas, restauración y tachado visual sobre la imagen
- [ ] Benchmark completo y publicación en PyPI

Todos los documentos de prueba son sintéticos: no se usan datos ni documentos reales.

## Licencia

MIT
