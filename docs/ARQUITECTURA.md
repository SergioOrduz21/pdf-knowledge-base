# Arquitectura

## Capas

```
┌───────────────────────────────┐   ┌────────────────────┐
│ ui/tk_app.py  (ventana)       │   │ cli.py (terminal)  │   ← interfaces: solo dibujan y leen datos
└──────────────┬────────────────┘   └─────────┬──────────┘
               └──────────────┬───────────────┘
                              ▼
                     api.py  (fachada pública)              ← única puerta de entrada
                              ▼
   pipeline.py  →  engines/  →  structure.py → extract.py → chunker.py → notes.py / store.py
   (orquesta)      (PDF→Block)   (niveles)     (ids f/t/fig) (fragmentos)  (archivos en disco)
```

## Flujo de una conversión

1. `api.convert(request)` valida el formulario (`ConversionRequest.validate`) y llama a `pipeline.convert_pdf`.
2. `inspect_pdf.inspect_pdf` cuenta caracteres por página → texto, escaneado o mixto. `pipeline.decide_ocr` decide el OCR.
3. El motor elegido (`engines.get_engine_info(key).load()`) lee el PDF y devuelve `list[Block]` en orden de lectura, cada bloque con su página del PDF.
4. `pipeline.structure_blocks`: pega títulos de figuras y tablas (`attach_captions`), asigna niveles de títulos (`structure.assign_heading_levels`) y pone ids (`extract.label_ids`).
5. `chunker.build_chunks`: fragmentos citables para buscar.
6. `extract.extract_records`: registros de fórmulas y tablas.
7. `store.save_book`: escribe todo. Las notas .md las arma `notes.write_notes` (una por sección, partes si es larga).
8. `api` devuelve un `ConversionResult` (carpeta, conteos, número de notas).

`rebuild` hace los pasos 4 a 8 desde `blocks.jsonl`, sin volver a leer el PDF.

## El bloque (`blocks.py`)

Todo pasa por `Block(kind, text, page, level, latex, table_rows, caption, extra, image)`.

| `kind` | Qué es | Campos que usa |
|---|---|---|
| `heading` | título | `level`: 0 título del libro, 1 capítulo, 2 sección, 3+ subsección |
| `text` | párrafo | `text` |
| `list_item` | viñeta | `text` |
| `formula` | ecuación | `latex` (si el motor lo dio) y `text` (texto crudo) |
| `table` | tabla | `table_rows` (fila 0 = encabezado), `caption` |
| `figure` | figura o gráfica | `caption`, `image` (PIL, solo en memoria) |
| `caption` | título suelto | `text` |
| `footnote` | nota al pie | `text` |

`extra` guarda ids (`formula_id`, `table_id`, `figure_id`), el archivo de imagen (`image_file`) y marcas del motor (`is_title`).

## Módulos

| Módulo | Responsable de | No hace |
|---|---|---|
| `api.py` | Funciones públicas, validación, resultados | Dibujar nada |
| `runtime.py` | Carpeta por defecto, .exe sin consola | Lógica de conversión |
| `pipeline.py` | Orquestar una conversión o un rebuild | Leer PDF (eso es del motor) |
| `engines/` | PDF → `list[Block]` | Escribir archivos |
| `inspect_pdf.py` | ¿Texto o escaneado? | |
| `glyphs.py` | Letras de la página con su posición: arregla texto dibujado al revés y filas pegadas | Decidir qué es tabla |
| `structure.py` | Niveles de títulos, ruta capítulo/sección | |
| `extract.py` | Ids y registros de fórmulas, tablas, figuras | |
| `chunker.py` | Fragmentos para buscar | |
| `render.py` | Bloque → Markdown | Decidir dónde va cada nota |
| `notes.py` | Partir en notas por sección y partes, enlaces | |
| `store.py` | Escribir la carpeta del libro y `library.json` | |
| `search.py` | Búsqueda BM25 y formato de la cita | |
| `ui/tk_app.py` | La ventana Tkinter | Ninguna lógica: todo va a `api` |
| `cli.py` | Comandos de terminal | Ninguna lógica: todo va a `api` |
| `gui.py` | Atajo viejo que abre `ui/tk_app.py` | |
