# Archivos que genera pdfkb

Todo queda en `knowledge_base/books/<book_id>/`. La lista completa con ejemplos está en el [README](../README.md#qué-queda-en-la-carpeta-knowledge_base).

## Propiedades YAML de cada nota (.md)

| Campo | Ejemplo | Notas |
|---|---|---|
| `title` | `"3.2 Teoría de Terzaghi (parte 1 de 2)"` | |
| `book`, `book_id`, `author`, `edition`, `year` | | del formulario |
| `chapter`, `chapter_index` | `"Capítulo 3 …"`, `3` | 0 = antes del primer capítulo |
| `section`, `section_index` | `"3.2 Teoría de Terzaghi"`, `2` | no está en la nota del capítulo |
| `part`, `parts` | `1`, `2` | solo si la sección se partió |
| `pdf_page_start`, `pdf_page_end` | `45`, `52` | |
| `printed_page_start`, `printed_page_end` | `27`, `34` | solo con offset |
| `source_file`, `tags` | | |

## `chunks.jsonl` (un JSON por línea)

`id`, `book_id`, `book_title`, `chapter`, `section`, `section_path`, `page_start`, `page_end`, `printed_page_start`, `printed_page_end`, `formula_ids`, `table_ids`, `text`.

## `formulas.json`

`id`, `latex`, `raw_text` (el texto tal cual del PDF; es el que va debajo de las fórmulas «Revisar»), `has_latex`, `context_before`, `equation_number`, `review_status`, `latex_reader` (`pix2tex` o `null`), `latex_check`, `priority`, `priority_reason`, `greek_letters`, `book_id`, `page`, `printed_page`, `chapter`, `section`.

- `review_status`: `revisar` si el LaTeX no coincide con el texto del PDF (el motivo va en `latex_check`); `pendiente` hasta que la revises; `revisada` cuando la marques tú.
- `priority`: `normal` para las ecuaciones numeradas y `baja` para lo que parece un paso de ejemplo, un resultado numérico o texto; el motivo va en `priority_reason`.
- `greek_letters`: letras griegas que el PDF guarda con otra letra en esa página (por ejemplo `{"g": "γ"}`), para leer bien el `raw_text` de una fórmula sin LaTeX.

## `tables/index.json`

`id`, `caption`, `rows`, `columns`, `csv_file`, `context_before`, `review_status` (`revisar` si tiene avisos en `review_notes`), `fixed_notes` (arreglos que hizo el programa, sin necesidad de revisar), más libro, página, capítulo y sección.

## `images/index.json`

`id`, `caption`, `image_file`, `book_id`, `page`, `printed_page`, `chapter`, `section`.

## `metadata.json`

Datos del libro, archivo de origen y su SHA-256, páginas, `page_range` (`null` si es el libro entero), `page_offset` y `page_offset_detected`, `greek_pages`, `max_note_lines`, `engine`, `scanned`, `ocr_used`, `latex_formulas`, `formula_reader`, `latex_numbered_only`, versión de la herramienta (`tool_version`), tiempos, fecha (`converted_at`) y `counts` (bloques, fragmentos, fórmulas, fórmulas con LaTeX, tablas, figuras).

## `blocks.jsonl`

Los bloques tal cual salieron del motor (sin imágenes). Es lo que usa `rebuild`. No lo edites a mano.
