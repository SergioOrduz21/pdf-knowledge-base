# Motores de conversión

Un motor lee el PDF y devuelve `list[Block]` (ver [ARQUITECTURA.md](ARQUITECTURA.md#el-bloque-blockspy)). Lo demás (capítulos, notas, fragmentos, fórmulas, tablas) es común a todos.

## Motores que hay

| Clave | Archivo | Fórmulas | OCR | Figuras | Extra de pip |
|---|---|---|---|---|---|
| `docling` | `engines/docling_engine.py` | sí (LaTeX) | sí | sí | `.[docling]` |
| `ocr` | `engines/ocr_engine.py` | no | sí (EasyOCR) | no | `.[docling]` (trae EasyOCR) |
| `marker` | `engines/marker_engine.py` | sí (LaTeX) | sí | sí | `.[marker]` |
| `markitdown` | `engines/markitdown_engine.py` | no | no | no | `.[markitdown]` |
| `basic` | `engines/basic_engine.py` | no | no | sí | ninguno (pdfplumber) |

`markdown_parser.py` convierte Markdown (de Marker o MarkItDown) en bloques; úsalo si tu motor saca Markdown.

## El registro (`engines/__init__.py`)

Cada motor se describe con un `EngineInfo` (`engines/base.py`):

| Campo | Para qué |
|---|---|
| `key` | Nombre corto: `--engine`, `metadata.json` |
| `label` | Lo que se ve en la ventana |
| `description` | Una línea para `pdfkb engines` |
| `module`, `function` | Dónde está la función; se importa solo cuando se usa |
| `requires` | Paquetes que deben estar instalados (si falta uno, no aparece en la ventana) |
| `install_hint` | Qué instalar si falta |
| `supports_ocr` | Si es `False` y el PDF es escaneado, la conversión se detiene con un mensaje |
| `supports_formulas`, `supports_tables`, `supports_figures` | Informativos para interfaces |
| `first_run_note` | Aviso antes de convertir (p. ej. que baja modelos la primera vez) |

El orden de registro es el orden en el selector de la ventana.

## Agregar un motor en 4 pasos

1. Crea `src/pdfkb/engines/<clave>_engine.py` con:
   ```python
   def convert_with_<clave>(pdf_path, page_range=None, on_progress=None, **_unused) -> list[Block]:
       ...
   ```
   Debe aceptar `**_unused` (el pipeline le pasa también `use_ocr`, `with_latex`, `languages`, `batch_size`, `threads`). Cada bloque lleva su **página del PDF** (desde 1). Respeta `page_range`. Usa `on_progress("…")` con líneas cortas en español.
2. Regístralo en `engines/__init__.py` con `register_engine(EngineInfo(...))`.
3. Si necesita paquetes, agrégalos como extra en `pyproject.toml` y, si va en el .exe, en `packaging/build.py` (`--collect-all` del paquete) y en la instalación de `.github/workflows/build-windows.yml`.
4. Agrega una prueba en `tests/` con `examples/apuntes_cimentaciones.pdf` (como `tests/test_markitdown_engine.py`) y una fila en la tabla de arriba y en el README.

No hay que tocar `pipeline.py`, la ventana ni la terminal: lo leen del registro.

Un plugin externo también puede llamar `pdfkb.engines.register_engine(...)` antes de usar la API.

## Detalles de cada motor

- **Docling**: convierte por tandas de páginas (`batch_size`) para no llenar la RAM. Con OCR usa EasyOCR en español e inglés; si EasyOCR no está (solo instalando desde el código sin él), RapidOCR. El programa armado no trae RapidOCR ([decisión 0024](decisions/0024-programa-mas-liviano.md)). Al final dice cuántos párrafos, títulos, fórmulas, tablas y figuras encontró.
- **MarkItDown**: entrega todo el PDF como un solo texto sin páginas, por eso se convierte página por página (`page_markdown`). No marca títulos: `looks_like_heading` convierte en título las líneas cortas numeradas (`Capítulo 3 …`, `3.2 …`).
- **Básico**: pdfplumber; títulos por tamaño de letra, tablas solo con bordes, recorta figuras a 150 dpi.
- **Marker**: Markdown paginado (`{N}-----`), lo lee `markdown_parser`.
