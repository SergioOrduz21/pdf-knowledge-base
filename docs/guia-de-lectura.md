# Guía para leer el código

Esta guía sirve para entender el programa por partes, sin tener que leerlo todo de una vez. Empieza por la sección 1, que sigue lo que pasa cuando das clic en «Convertir». Las demás secciones las puedes leer cuando las necesites.

Los números de línea son aproximados y cambian con el tiempo. Lo que no cambia son los nombres de archivo y de función, así que búscalos con Ctrl+F.

## 1. El camino de «Convertir», paso a paso

### Resumen en un dibujo

```
Clic en «Convertir»
   │
   ▼
ui/tk_app.py      App.start_conversion ──► hilo aparte: App.run_conversion
   │                                              │
   │  (la ventana sigue viva gracias a             ▼
   │   App.poll_messages cada 100 ms)      api.py   convert(request, on_progress)
   │                                              │
   │                                              ▼
   │                                       pipeline.py   convert_pdf(...)
   │                                              │
   │             ┌────────────────────────────────┼─────────────────────────────┐
   │             ▼                                ▼                             ▼
   │      inspect_pdf.py               engines/docling_engine.py         pipeline.structure_blocks
   │      inspect_pdf                  convert_with_docling              (textfix, structure, extract)
   │      (¿tiene texto?)              (PDF ──► lista de Block)                 │
   │                                                                           ▼
   │                                                          chunker.build_chunks, extract.extract_records
   │                                                                           │
   │                                                                           ▼
   │                                                          store.py   save_book ──► book.md y demás
   │                                                                           │
   ◄──────────── mensajes ("log", "done", "error") por la cola ◄────────────────┘
```

La idea central es esta: el PDF se convierte en una **lista de bloques** (`Block`). Cada paso siguiente recibe esa lista, la arregla o la enriquece, y la pasa al siguiente. Al final, `store.py` escribe la lista en archivos.

### Los pasos, uno por uno

**En la ventana (`src/pdfkb/ui/tk_app.py`)**

1. `App.start_conversion`: es la función que corre al dar clic en «Convertir» (el botón se crea con `command=self.start_conversion`). Lee el formulario, desactiva los botones y arranca un hilo aparte con `threading.Thread(target=self.run_conversion, ...)`.
2. `App.collect_request`: junta lo que escribiste en la ventana (PDF, carpeta, título, motor, casillas) en un objeto `api.ConversionRequest`. Lo que pasa al siguiente paso es ese objeto.
3. `App.run_conversion`: corre en el hilo aparte. Llama a `api.convert(request, on_progress=...)`. Cada mensaje de progreso lo mete en la cola `self.messages`, y al final mete `("done", result)` o `("error", texto)`.
4. `App.poll_messages`: corre cada 100 ms en el hilo de la ventana (`root.after(100, ...)`). Saca los mensajes de la cola y los escribe en el registro. Cuando llega `"done"`, muestra el aviso final.

**En la puerta de entrada (`src/pdfkb/api.py`)**

5. `ConversionRequest.validate`: revisa que el PDF exista, que los números sean números y que el motor esté instalado. Devuelve las rutas, los datos del libro (`BookInfo`) y las opciones (`ConvertOptions`).
6. `convert`: llama a `pipeline.convert_pdf` con esas piezas y, al terminar, arma un `ConversionResult` (dónde quedó el libro, cuántas notas, fórmulas y tablas) con `_result_for`.

**En la línea de producción (`src/pdfkb/pipeline.py`, función `convert_pdf`)**

7. `inspect_pdf` (de `inspect_pdf.py`): mira el PDF sin convertirlo. Devuelve un `PdfReport` con el número de páginas, si es escaneado, el desfase de páginas y en qué páginas hay letras griegas.
8. `decide_ocr`: con ese reporte y la opción OCR que elegiste, decide si hace falta OCR.
9. `get_engine_info` (de `engines/__init__.py`): busca el motor elegido en el registro de motores y lo carga con `engine.load()`. Aquí también se escribe `engine.first_run_note`, el aviso de la primera vez.
10. `choose_formula_reader`: si marcaste LaTeX, decide si se usa pix2tex o Docling para leer las fórmulas.
11. `convert_with_docling` (de `engines/docling_engine.py`): el trabajo pesado. Convierte el PDF por lotes de páginas y devuelve una lista de `Block` (párrafos, títulos, tablas, fórmulas, figuras). Escribe «Docling: páginas X-Y de Z» en cada lote. Antes de pasar cada lote a bloques, `reorder_backwards_text` y `split_stacked_rows` arreglan con `glyphs.py` las cifras al revés y las filas pegadas.
12. `add_equation_numbers` y, si aplica, `read_formulas_with_pix2tex` (de `formula_latex.py`): le ponen el número «(2.1)» a cada fórmula y, con pix2tex, su LaTeX.
13. `structure_blocks`: ordena la lista. Por dentro llama a `textfix.clean_blocks` (arregla texto roto), `attach_captions` (pega cada pie de figura o tabla a su bloque), `structure.assign_heading_levels` (decide qué es capítulo y qué es sección), `structure.fix_contents_and_chapters` (separa el índice del libro) y `extract.label_ids` (le da un id a cada tabla y fórmula, como `t0003_p0055`).
14. `chunker.build_chunks`: corta el libro en fragmentos pequeños para buscar y citar.
15. `extract.extract_records`: saca de los bloques la lista de fórmulas y la de tablas, con su página y su capítulo.
16. Se arma el diccionario `metadata` (título, autor, motor, segundos, versión).
17. `store.save_book` (de `store.py`): escribe todo en la carpeta del libro: `metadata.json`, `book.md` (con `render.blocks_to_markdown`), las notas por capítulo (`notes.write_notes`), `chunks.jsonl`, `formulas.json`, `formulas_revision.md`, las tablas, `tablas_revision.md`, las imágenes y `blocks.jsonl`.
18. El mensaje final «Listo en … s: N notas, …» sale con `say(...)`, y `convert_pdf` devuelve la carpeta del libro. De ahí se vuelve al paso 6 y luego al 4.

### Qué viaja entre los pasos

| Dato | Qué es | Dónde se define |
|---|---|---|
| `ConversionRequest` | lo que escribiste en la ventana, tal cual | `api.py` |
| `ConvertOptions`, `BookInfo` | lo mismo, ya revisado y con tipos correctos | `pipeline.py` |
| `PdfReport` | lo que se sabe del PDF antes de convertir | `inspect_pdf.py` |
| `list[Block]` | el libro como lista de bloques, el dato principal | `blocks.py` |
| `list[Chunk]` | fragmentos para buscar | `chunker.py` |
| `ConversionResult` | el resumen que ve la ventana al final | `api.py` |

## 2. Mapa de archivos

Todo está en `src/pdfkb/`. La columna «¿Cuándo?» dice en qué orden conviene leerlos.

| Archivo | Qué hace | ¿Cuándo? |
|---|---|---|
| `blocks.py` | define `Block`, la pieza básica del libro | primero, es corto |
| `api.py` | la puerta de entrada que usan la ventana y la consola | primero |
| `pipeline.py` | la línea de producción, `convert_pdf` | primero |
| `ui/tk_app.py` | la ventana | primero, solo `start_conversion`, `run_conversion` y `poll_messages` |
| `store.py` | escribe los archivos de salida | segundo |
| `structure.py` | capítulos, secciones y niveles de título | segundo |
| `render.py` | convierte bloques en texto Markdown | segundo |
| `engines/__init__.py`, `engines/base.py` | el registro de motores y lo que todo motor debe cumplir | segundo |
| `engines/docling_engine.py` | el motor Docling | tercero, es largo |
| `textfix.py` | arreglos de texto (números al revés, letras griegas) | tercero, cuando arregles errores |
| `glyphs.py` | lee las letras de la página con su posición, para arreglar texto que el PDF guarda al revés | tercero |
| `extract.py` | ids y listas de tablas y fórmulas | tercero |
| `chunker.py`, `notes.py`, `search.py` | fragmentos, notas por capítulo y búsqueda | cuando los necesites |
| `formula_latex.py` | fórmulas con pix2tex | cuando trabajes con LaTeX |
| `inspect_pdf.py` | mira el PDF antes de convertir | cuando trabajes con OCR o páginas |
| `revision.py` | revisa un libro convertido contra el PDF original y deja el registro de la corrida en `docs/pruebas/` | cuando pruebes un lote |
| `cli.py` | la versión de consola (`pdfkb convert ...`) | cuando uses la consola |
| `ui/screen.py` | dónde y de qué tamaño abre la ventana, que se vea nítida, y la última carpeta donde elegiste un PDF | cuando toques la ventana |
| `runtime.py` | rutas de la app (`APP_HOME`) y ajustes del .exe | puedes ignorarlo al principio |
| `gui.py`, `__main__.py` | solo arrancan la ventana o la consola | puedes ignorarlos |
| `engines/basic_engine.py`, `markitdown_engine.py`, `marker_engine.py`, `markdown_parser.py` | los otros motores | puedes ignorarlos al principio |

Las pruebas están en `tests/`. Cada `test_*.py` prueba un tema (por ejemplo `test_screen.py` prueba `ui/screen.py`). Las corres con `pytest` desde la carpeta del proyecto, con el entorno activado.

Una regla de diseño que vas a ver: la ventana (`ui/`) y la consola (`cli.py`) solo hablan con `api.py`, nunca directo con `pipeline.py`. La prueba `test_api.py` revisa que se cumpla. Así, si mañana haces una página web, solo tiene que hablar con `api.py`.

## 3. Conceptos de Python para repasar

En el orden en que te los vas a encontrar.

| Concepto | Qué es, en una línea | Dónde lo ves |
|---|---|---|
| `@dataclass` | una clase que solo guarda datos, sin escribir `__init__` | `Block` en `blocks.py`, `ConvertOptions` en `pipeline.py`, `ConversionRequest` en `api.py` |
| `pathlib.Path` | rutas de archivo como objetos (`carpeta / "book.md"`) | en casi todos lados, sobre todo `store.py` |
| Hilos, cola y `after` | el trabajo pesado va en otro hilo; la ventana revisa una cola cada 100 ms | `start_conversion`, `run_conversion`, `poll_messages` en `ui/tk_app.py` |
| Funciones como argumento (callback) | pasar una función para que otra la llame después | `on_progress` en `api.convert` y `say` en `pipeline.convert_pdf` |
| `lambda` | una función pequeña sin nombre | `on_progress=lambda text: ...` en `run_conversion` |
| Indicaciones de tipo | `def f(x: int) -> str:` dice qué entra y qué sale; Python no lo obliga | en todas las funciones |
| `Optional[...]` | «puede ser esto o `None`» | `chapter_number` en `structure.py` |
| Diccionario como registro | buscar algo por su nombre en un `dict` | el registro de motores en `engines/__init__.py` |
| `Protocol` | describe qué forma debe tener una función o clase | `EngineFunction` en `engines/base.py` |
| Importar dentro de una función | cargar una librería pesada solo cuando se usa | `EngineInfo.load` y `docling_engine.py` |
| `@property` | un método que se usa como si fuera un dato | `SectionPath.chapter` en `structure.py` |
| Generadores (`yield`) | una función que entrega resultados de a uno | `iterate_with_paths` en `structure.py` |
| `collections.Counter` | un diccionario que cuenta cosas | `search.py` y `latex_letters` en `formula_latex.py` |
| `re` (expresiones regulares) | buscar patrones en texto | `textfix.py`, `formula_latex.py`, `ui/screen.py` |
| `try / except / finally` | atrapar errores sin que se caiga el programa | `run_conversion` en `ui/tk_app.py` |
| f-strings | `f"páginas {start}-{end}"` mete variables en el texto | todos los mensajes de progreso |
| `json` | guardar y leer datos como texto | `write_json` en `store.py` |

## 4. Ejercicios

Van de fácil a difícil. Cada uno dice qué cambiar, en qué archivo, una pista y cómo saber que funcionó. No traen la solución. Antes de empezar, corre `pytest` y mira que todo pase, así sabes que si algo se rompe fue tu cambio.

### Ejercicio 1. El aviso de «la primera vez» sale siempre

- **Qué pasa:** cada vez que conviertes con Docling sale «La primera vez Docling descarga sus modelos de internet…», aunque ya los tengas descargados.
- **Qué cambiar:** que el aviso salga solo si los modelos todavía no están en el computador.
- **Dónde:** `pipeline.py`, función `convert_pdf`, donde dice `if engine.first_run_note:`. El texto está en `engines/__init__.py`.
- **Pista:** Docling guarda sus modelos en la carpeta de caché de Hugging Face (`~/.cache/huggingface/hub`, o la que diga la variable de entorno `HF_HOME`). Busca si ahí hay alguna carpeta cuyo nombre contenga `docling`. Con `Path.home()`, `os.environ.get` y `Path.exists()` te alcanza.
- **Cómo comprobar:** convierte dos veces el mismo PDF en la app. El aviso debe salir solo en la primera, o en ninguna si ya tenías los modelos.

### Ejercicio 2. El progreso dice «de 100» cuando conviertes las páginas 50 a 100

- **Qué pasa:** con «desde 50 hasta 100», el registro dice «Docling: páginas 50-59 de 100». Parece que fueran 100 páginas, pero son 51.
- **Qué cambiar:** que diga algo como «páginas 50-59 (10 de 51)».
- **Dónde:** `engines/docling_engine.py`, función `convert_with_docling`, la línea con `on_progress(f"Docling: páginas {start}-{end} de {last}")`.
- **Pista:** ya tienes las variables `first`, `last`, `start` y `end`. El total es `last - first + 1`, y lo que va hecho al terminar el lote es `end - first + 1`.
- **Cómo comprobar:** convierte un rango que no empiece en 1 y mira el registro.

### Ejercicio 3. Que el mensaje final diga cuántas páginas se convirtieron

- **Qué cambiar:** que «Listo en 120 s: …» diga también «51 páginas».
- **Dónde:** `pipeline.py`, al final de `convert_pdf`, en el `say(f"Listo en ...")`.
- **Pista:** el rango está en `options.page_range` (una tupla `(desde, hasta)`, o `None` si es todo el libro) y el total de páginas del PDF en `report.page_count`.
- **Cómo comprobar:** convierte cualquier PDF y lee el último mensaje del registro.

### Ejercicio 4. Escribir tu primera prueba

- **Qué cambiar:** nada del programa. Escribe una prueba para `chapter_number`.
- **Dónde:** crea `tests/test_structure.py`. La función está en `structure.py`.
- **Pista:** mira cómo está hecha `tests/test_screen.py`: cada prueba es una función que empieza por `test_` y usa `assert`. Prueba un título como «Capítulo 2 Origen del suelo», uno como «2.3 Tamaño de partículas» y uno sin número. Primero lee qué devuelve la función en cada caso.
- **Cómo comprobar:** `pytest tests/test_structure.py` debe pasar. Luego cambia a propósito un valor esperado y mira que falle; así sabes que la prueba sí revisa algo.

### Ejercicio 5. Que la ventana recuerde la última carpeta de la base

- **Qué cambiar:** al abrir la app, el campo de la carpeta de la base de conocimiento trae la que usaste la última vez.
- **Dónde:** `ui/tk_app.py`. Mira cómo `ui/screen.py` guarda la posición de la ventana en `ventana.txt` con `save` y la lee con `read_saved`.
- **Pista:** `ui/screen.py` ya tiene `save_folder` y `read_folder`, que el botón del PDF usa para recordar su carpeta. Guarda la carpeta en otro archivo dentro de `api.APP_HOME` cuando termines una conversión (o en `App.close`), y léela al crear la ventana. Si el archivo no existe o la carpeta ya no existe, deja el valor de siempre.
- **Cómo comprobar:** cambia la carpeta, convierte, cierra y abre la app.

### Ejercicio 6. Contar fórmulas por capítulo en la hoja de revisión

- **Qué cambiar:** que `formulas_revision.md` empiece con una tabla pequeña: capítulo y cuántas fórmulas tiene.
- **Dónde:** `store.py`, función `write_formula_review`.
- **Pista:** cada registro de `formula_records` es un diccionario; mira en `formulas.json` de un libro ya convertido qué clave tiene el capítulo. `collections.Counter` cuenta por ti.
- **Cómo comprobar:** convierte un PDF con fórmulas y abre `formulas_revision.md`. La suma de la tabla debe dar el total de fórmulas.

### Ejercicio 7. Una opción de consola para no guardar las imágenes

- **Qué cambiar:** que `pdfkb convert ... --sin-imagenes` no guarde las figuras en la carpeta `images`.
- **Dónde:** el dato tiene que viajar por cuatro lugares: `cli.py` (la opción nueva) → `api.ConversionRequest` (un campo nuevo) → `pipeline.ConvertOptions` (otro campo) → `store.save_book`, que llama a `save_figure_images`.
- **Pista:** sigue cómo viaja una opción que ya existe. `--all-formulas` en `cli.py` se vuelve `latex_numbered_only` en `api.ConversionRequest` y en `pipeline.ConvertOptions`; busca ese nombre en los tres archivos. Para el último tramo, mira cómo `options.overwrite` llega a `save_book` como argumento.
- **Cómo comprobar:** convierte con y sin la opción y mira si la carpeta `images` del libro tiene archivos. Las pruebas de `tests/test_api.py` deben seguir pasando.

### Ejercicio 8. Mostrar el tiempo que lleva la conversión

- **Qué cambiar:** que la barra de estado diga «Convirtiendo… 1 min 20 s» y se actualice cada segundo.
- **Dónde:** `ui/tk_app.py`, alrededor de `start_conversion` y `poll_messages`.
- **Pista:** guarda la hora de inicio con `time.monotonic()` en `start_conversion`. Luego usa `self.root.after(1000, ...)` para actualizar el texto de `self.status` cada segundo mientras el hilo siga vivo. No toques la ventana desde `run_conversion`: Tkinter solo se puede tocar desde su propio hilo, por eso existe la cola.
- **Cómo comprobar:** convierte un PDF largo y mira que el tiempo suba. Al terminar debe dejar de contar.
