# Convenciones

## Idiomas

- Código (variables, funciones, clases, archivos .py, campos JSON): **inglés**.
- Todo lo que ve el usuario (ventana, mensajes, errores, README, notas .md, nombres de carpetas de notas): **español**.
- Comentarios y docstrings: inglés. Documentos en `docs/`: español.

## Prefijos y sufijos de nombres en el código

| Patrón | Significa | Ejemplo |
|---|---|---|
| `<clave>_engine.py` | Módulo de un motor | `markitdown_engine.py` |
| `convert_with_<clave>` | Función de un motor (PDF → bloques) | `convert_with_docling` |
| `command_<nombre>` | Un comando de la terminal | `command_convert` |
| `write_<cosa>` | Escribe un archivo en disco | `write_notes`, `write_tables` |
| `save_<cosa>` | Escribe varias cosas de una vez | `save_book`, `save_figure_images` |
| `load_<cosa>` / `read_<cosa>` | Lee de disco | `load_blocks`, `read_metadata` |
| `build_<cosa>` | Arma algo en memoria | `build_chunks`, `build_converter` |
| `split_<cosa>` | Parte una lista | `split_into_parts`, `split_by_heading_level` |
| `infer_` / `looks_like_` | Heurística sobre texto | `infer_heading_level`, `looks_like_heading` |
| `DEFAULT_*`, `MIN_*`, `MAX_*` | Constantes ajustables | `DEFAULT_MAX_LINES = 500` |
| `*Info`, `*Choice`, `*Summary`, `*Result`, `*Request` | Dataclasses de datos | `EngineInfo`, `ConversionResult` |
| `test_<qué>.py` | Pruebas | `test_notes.py` |

## Ids dentro de un libro

| Id | Qué es | Formato |
|---|---|---|
| `f0001` | Fórmula | `f` + 4 dígitos, en orden del libro |
| `t0001` | Tabla | `t` + 4 dígitos |
| `fig0001` | Figura | `fig` + 4 dígitos |
| `<book_id>-c00001` | Fragmento (chunk) | libro + `-c` + 5 dígitos |
| `book_id` | Libro | minúsculas, sin tildes, con guiones: `das-cimentaciones-7ed` |

## Nombres de archivos generados

| Archivo | Formato |
|---|---|
| Carpeta de capítulo | `NN <título del capítulo>` (00 = lo que va antes del primer capítulo) |
| Nota del capítulo | `NN.00 <título del capítulo>.md` |
| Nota de sección | `NN.MM <título de la sección>.md` |
| Sección partida | `NN.MM <título> (parte k de n).md` |
| Tabla | `tables/t0001_p0045.csv` (`p` + página del PDF con 4 dígitos) |
| Figura | `images/<book_id>-fig0001-p0046.png` |

Los nombres se limpian con `store.safe_filename` (sirven en Windows y Obsidian, conservan tildes) y se cortan en una palabra completa (`notes.short_name`): carpeta 45 caracteres, nota 55, para no pasar el límite de rutas de Windows.

## Páginas

- `page`, `pdf_page_start`, `pdf_page_end`: página del PDF, desde 1.
- `printed_page*`: página impresa = página del PDF − `page_offset`. Solo aparece si hay offset.

## Estilo

- Python 3.10+, `from __future__ import annotations`, tipos en las firmas.
- Funciones cortas con un nombre que dice qué hacen; constantes arriba del módulo.
- Imports pesados (docling, torch, markitdown) dentro de la función que los usa, para que la ventana abra rápido.
