# Interfaz y API: la frontera

La ventana es **Tkinter** (viene con Python, no instala nada). Está en `src/pdfkb/ui/tk_app.py` y solo importa `pdfkb.api`. Lo mismo la terminal (`cli.py`). Así puedes cambiar la ventana por otra tecnología (PySide/Qt, una página web con FastAPI, Flet…) sin tocar la lógica.

La prueba `tests/test_api.py::test_interfaces_only_import_the_api` revisa que ningún archivo en `ui/` ni `cli.py` importe otro módulo de pdfkb. Si falla, mueve esa lógica a `api.py`.

## Funciones de `pdfkb.api`

| Función o clase | Para qué | Devuelve |
|---|---|---|
| `list_engines(only_available=False)` | Llenar el selector de motor | `list[EngineChoice]` (key, label, description, available, install_hint, supports_ocr, supports_formulas) |
| `inspect_pdf_file(path)` | Mostrar páginas y si es escaneado | `PdfSummary` (pages, scanned, mixed, message, details; `warning_for_engine(key)`) |
| `suggest_book_id(title)` | Llenar el identificador | `str` |
| `ConversionRequest(...)` | Lo que pide el formulario, como texto | `.validate()` lanza `ValueError` con mensaje en español |
| `convert(request, on_progress)` | Convertir (lento: úsalo en un hilo) | `ConversionResult` (book_dir, counts, notes, seconds, ocr_used) |
| `rebuild(book_id, kb_dir, max_note_lines, page_offset)` | Rehacer notas sin el PDF | `ConversionResult` |
| `list_books(kb_dir)` | Libros de la base | `list[BookSummary]` |
| `search(query, kb_dir, books, limit)` | Buscar con cita | `list[SearchHit]` (score, citation, chunk) |
| `default_kb_dir()` | Carpeta por defecto | `Path` |
| `OCR_MODES`, `DEFAULT_MAX_LINES`, `MIN_MAX_LINES`, `DEFAULT_ENGINE` | Valores para el formulario | |
| `prepare_frozen_process()`, `fix_missing_console()` | Llamar al arrancar un .exe | |

Reglas de la API:

- Recibe valores simples, como los da un formulario (`"500"` o `500` sirven igual).
- Los errores que el usuario puede corregir son `ValueError` con el mensaje listo para mostrar.
- Los errores de conversión son `RuntimeError` (por ejemplo, PDF escaneado con un motor sin OCR).
- `on_progress` recibe líneas cortas en español; puede llamarse desde otro hilo.

## Hacer otra interfaz

1. Crea `src/pdfkb/ui/<nombre>_app.py`.
2. Importa solo `from pdfkb import api`.
3. Arma un `api.ConversionRequest` con lo que escribió el usuario, llama `request.validate()` para mostrar errores, y `api.convert(request, on_progress=...)` en un hilo.
4. Agrega el archivo a la prueba de frontera si no está en `ui/` (los de `ui/` ya entran solos).
5. Si la interfaz necesita algo que la API no da, **agrégalo a `api.py`** con su prueba en `tests/test_api.py`, no lo importes de otro módulo.
