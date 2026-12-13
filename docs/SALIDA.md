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

`id`, `latex`, `raw_text`, `has_latex`, `context_before`, `equation_number`, `review_status` (`pendiente` hasta que la revises), `book_id`, `page`, `printed_page`, `chapter`, `section`.

## `tables/index.json`

`id`, `caption`, `rows`, `columns`, `csv_file`, `context_before`, `review_status` (`revisar` si tiene avisos en `review_notes`), `fixed_notes` (arreglos que hizo el programa, sin necesidad de revisar), más libro, página, capítulo y sección.

## `images/index.json`

`id`, `caption`, `image_file`, `book_id`, `page`, `printed_page`, `chapter`, `section`.

## `metadata.json`

Datos del libro, archivo de origen y su SHA-256, páginas, `page_offset`, `max_note_lines`, `engine`, `scanned`, `ocr_used`, versión de la herramienta, tiempos y `counts` (bloques, fragmentos, fórmulas, tablas, figuras).

## `blocks.jsonl`

Los bloques tal cual salieron del motor (sin imágenes). Es lo que usa `rebuild`. No lo edites a mano.
