# Índice para desarrolladores (y para asistentes de IA)

Empieza aquí. Cada fila te manda al archivo exacto; no hace falta leer todo.

## Documentos

| Documento | Qué tiene | Léelo cuando |
|---|---|---|
| [ARQUITECTURA.md](ARQUITECTURA.md) | Capas, flujo PDF → bloques → notas, qué hace cada módulo | Vas a tocar código por primera vez |
| [INTERFAZ_Y_API.md](INTERFAZ_Y_API.md) | La frontera entre la ventana y la lógica; funciones de `pdfkb.api` | Vas a cambiar la ventana o hacer otra interfaz |
| [MOTORES.md](MOTORES.md) | Cómo funciona el registro de motores y cómo agregar uno | Quieres otro motor de conversión |
| [guia-de-lectura.md](guia-de-lectura.md) | El camino de «Convertir» paso a paso, mapa de archivos, conceptos de Python y ejercicios | Estás aprendiendo y quieres entender el código por partes |
| [CONVENCIONES.md](CONVENCIONES.md) | Nombres, prefijos, idiomas, estilo | Vas a crear un archivo, función o campo |
| [SALIDA.md](SALIDA.md) | Archivos que se generan y sus campos | Una app va a leer la base de conocimiento |
| [DESARROLLO.md](DESARROLLO.md) | Instalar, pruebas, construir el .exe, GitHub Actions | Vas a probar, compilar o publicar |
| [decisions/README.md](decisions/README.md) | Registro de decisiones: qué se decidió, por qué y qué se descartó | Vas a cambiar algo de fondo o no entiendes por qué algo está así |
| [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) | Licencia de cada dependencia y si permite vender cerrado | Vas a agregar una biblioteca o un motor |
| [RESULTADOS_PRUEBA.md](RESULTADOS_PRUEBA.md) | Qué se probó y cómo salió | Quieres saber qué está verificado |
| [peso-de-la-app.md](peso-de-la-app.md) | Qué se usa de cada librería, cuánto pesa y qué se podría quitar | Quieres bajar el tamaño del programa |
| [CAMBIOS.md](CAMBIOS.md) | Qué entró en cada versión (0.2.0, 0.2.1, 0.3.0, 0.4.0…) | Quieres saber con qué versión probaste algo |
| [HOJA-DE-RUTA.md](HOJA-DE-RUTA.md) | Qué falta para la 1.0 e ideas para después (actualizador, Colab, logo) | Vas a planear la siguiente versión |
| [pruebas/README.md](pruebas/README.md) | Errores de cada corrida por tipo y página (nuevos, siguen, arreglados) y las pruebas a ciegas | Quieres ver si un lote mejoró o dañó algo |
| [errores-y-soluciones.md](errores-y-soluciones.md) | Errores que han salido usando pdfkb, su causa y cómo se resolvieron | Algo falla y quieres ver si ya pasó antes |
| [../README.md](../README.md) | Manual de uso para el usuario final | Quieres saber cómo se usa |

## "Quiero cambiar…" → ve a

| Quiero cambiar… | Archivo | Detalle |
|---|---|---|
| La ventana (botones, textos, diseño) | `src/pdfkb/ui/tk_app.py` | Solo dibuja y llama a `pdfkb.api` |
| Qué valida el formulario y sus mensajes de error | `src/pdfkb/api.py` → `ConversionRequest.validate` | Mensajes en español |
| Los comandos de la terminal | `src/pdfkb/cli.py` | Solo llama a `pdfkb.api` |
| Agregar o quitar un motor | `src/pdfkb/engines/__init__.py` + `<nombre>_engine.py` | Ver [MOTORES.md](MOTORES.md) |
| Cómo se lee un PDF escaneado sin Docling (pliegos) | `src/pdfkb/engines/ocr_engine.py` | `read_page` (OCR y celdas), `lay_out_page` (párrafos), `build_blocks` (encabezados, tablas partidas, cifras) |
| Cómo se lee un PDF con Docling | `src/pdfkb/engines/docling_engine.py` | `build_converter`, `docling_document_to_blocks` |
| Cifras de tablas al revés, filas pegadas, letras griegas de fórmulas | `src/pdfkb/glyphs.py` + `docling_engine.reorder_backwards_text` | Ver [decisión 0023](decisions/0023-leer-texto-por-posicion.md) |
| Detectar si un PDF es escaneado | `src/pdfkb/inspect_pdf.py` | Umbrales `MIN_CHARS_PER_PAGE`, `MIN_TEXT_PAGE_RATIO` |
| Cuándo se activa el OCR | `src/pdfkb/pipeline.py` → `decide_ocr` | |
| Qué es capítulo, sección o subsección | `src/pdfkb/structure.py` → `infer_heading_level` | Expresiones regulares |
| Cómo se parten las notas .md y su tamaño | `src/pdfkb/notes.py` | `DEFAULT_MAX_LINES`, `split_into_parts` |
| Nombres de archivos y propiedades YAML | `src/pdfkb/notes.py`, `src/pdfkb/store.py` → `frontmatter`, `note_fields` | |
| Cómo se ve cada bloque en Markdown | `src/pdfkb/render.py` → `block_to_markdown` | |
| Fragmentos para buscar (chunks) | `src/pdfkb/chunker.py` | `DEFAULT_MAX_CHARS` |
| Fórmulas a LaTeX con pix2tex y su comparación con el PDF | `src/pdfkb/formula_latex.py` | `read_formulas_with_pix2tex`, `repair_with_pdf`; ver [decisión 0027](decisions/0027-formulas-se-quedan-con-texto-del-pdf.md) |
| El texto del PDF bajo las fórmulas «Revisar» | `src/pdfkb/render.py` → `formula_to_markdown` | |
| Otros arreglos de texto roto en los bloques | `src/pdfkb/textfix.py` → `clean_blocks` | |
| El registro de errores de cada corrida | `src/pdfkb/revision.py` | Ver [pruebas/README.md](pruebas/README.md) y [decisión 0026](decisions/0026-registro-de-errores-por-corrida.md) |
| Fórmulas, tablas y figuras aparte | `src/pdfkb/extract.py`, `src/pdfkb/store.py` → `write_tables`, `write_formula_review` | |
| La búsqueda | `src/pdfkb/search.py` | BM25 sin internet |
| Carpeta por defecto, comportamiento del .exe | `src/pdfkb/runtime.py` | |
| Tamaño y posición de la ventana, nitidez con la pantalla al 125 % o 150 % | `src/pdfkb/ui/screen.py` | |
| Empaquetado del .exe | `packaging/build.py`, `packaging/launcher_*.py` | |
| Compilación automática en GitHub | `.github/workflows/build-windows.yml` | |
| Licencias que van junto al .exe | `packaging/build.py` → `copy_license_files`, `BLOCKED_MODULES` | |

## Reglas que no se rompen

1. Las interfaces (`ui/`, `cli.py`) importan **solo** `pdfkb.api`. Lo vigila `tests/test_api.py::test_interfaces_only_import_the_api`.
2. Los motores devuelven `list[Block]` y nada más. Todo lo demás es común (ver [ARQUITECTURA.md](ARQUITECTURA.md)).
3. Nunca se parte una fórmula, una tabla ni una figura entre dos notas.
4. Todo lo que ve el usuario va en español; los nombres en el código, en inglés.
5. Si cambias el código, actualiza el documento de la fila correspondiente.
6. Una decisión de fondo nueva (motor, licencia, formato, tecnología) va como registro en [decisions/](decisions/README.md).
7. Cada error arreglado se anota en [errores-y-soluciones.md](errores-y-soluciones.md), en el mismo commit.
8. Nada con licencia GPL, AGPL o no comercial entra al `.exe`. Revisa [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) antes de agregar una biblioteca.
