# Resultados de las pruebas

## Versión 0.3.0 (13 de diciembre de 2026)

| Prueba | Resultado |
|---|---|
| Pruebas automáticas (`pytest`) | 104 de 104 pasan |
| Programa empaquetado, en Windows (GitHub Actions) | Las dos versiones abren y convierten el PDF de ejemplo. Zips de 49 MB (básico) y 355 MB (completo), en la release `programa-windows` |
| Libro completo de Braja Das (658 páginas) en el PC de Sergio, con Docling y pix2tex | Terminó sin cerrarse en 5182 s (unos 86 minutos): 682 notas, 1489 fórmulas (712 numeradas, 708 con LaTeX), 186 tablas, 415 figuras y 834 fragmentos. Inicio y los 19 capítulos, cada uno desde su primera página |
| Errores contra el PDF original (`python -m pdfkb.revision`) | 380 problemas frente a 537 de la 0.2.1, ninguno nuevo: 68 tablas con aviso, 312 fórmulas para revisar, 0 números, 0 palabras y 0 capítulos ([registro](pruebas/2026-12-13-braja-lote-completo.md)) |
| Prueba a ciegas con 20 fórmulas «Revisar» del libro completo | Las 20 se entienden con el LaTeX y el texto del PDF que va debajo |
| Prueba a ciegas con 6 tablas con aviso | Cifras bien en las 6; 4 se entienden completas y 2 necesitan el título porque se pierden símbolos de los rótulos |

Todas las corridas y pruebas a ciegas están en [pruebas/README.md](pruebas/README.md).

## Primera prueba (11 de diciembre de 2026)

Lo que sigue es la prueba con los PDFs de ejemplo, antes de probar con un libro real.

### PDF de prueba

`examples/apuntes_cimentaciones.pdf`: 3 páginas escritas para esta prueba (texto libre, CC0), con dos capítulos, ocho ecuaciones (Terzaghi, factores Nc/Nq/Nγ, capacidad admisible, Fellenius y Bishop), dos tablas y una gráfica. Se arma con Typst desde `examples/apuntes_cimentaciones.typ`, así que las ecuaciones son texto matemático real, como en un libro hecho en LaTeX.

La primera versión de este PDF (hecha con LibreOffice) salió **sin las ecuaciones dibujadas**: por eso Docling encontraba 0 fórmulas. Se rehízo el 11 de diciembre.

`examples/apuntes_escaneado.pdf`: el mismo documento convertido a imágenes, para probar el OCR.

No se usó ningún libro con derechos de autor.

### Qué se probó y cómo salió

| Prueba | Resultado |
|---|---|
| Detectar PDF con texto vs escaneado (`pdfkb inspect`) | Bien: el normal sale "con texto", el escaneado "necesita OCR" |
| Motor `basic` de punta a punta | Bien: capítulos, secciones, páginas, gráfica guardada como PNG con su título, notas con propiedades para Obsidian, búsqueda con cita |
| Motor `basic` con ecuaciones | Como se esperaba, **no las lee**: quedan huecos en el texto. Por eso Docling es el motor por defecto |
| Motor `basic` con tablas sin bordes verticales | No las detecta como tabla; salen como texto |
| Traducción de un documento de Docling a la base (`tests/test_docling_mapping.py`) | Bien: títulos, fórmula en LaTeX, tabla con su título, encabezados de página quitados |
| Lectura del Markdown de Marker (páginas, fórmulas `$$`, tablas, listas) | Bien, con un ejemplo armado a mano |
| `rebuild` sin volver a convertir | Bien, conserva las imágenes |
| Notas por sección y partes (`tests/test_notes.py`) | Bien: una nota por sección; una sección de unas 370 líneas con límite de 200 queda en 2 partes de 184 y 182 líneas, sin partir fórmulas ni tablas, con propiedades y enlaces anterior/siguiente |
| Ventana (`pdfkb.gui`) | Bien: se manejó con un script en una pantalla virtual; convierte, muestra el registro y avisa si un dato está mal |
| Programa empaquetado, en Windows (GitHub Actions) | Bien: las dos versiones abren y convierten el PDF de ejemplo. La completa con Docling tardó 20 s. Zips de 64 MB (básico) y 405 MB (completo) |
| Docling en Windows, PDF con texto, sin LaTeX | Bien: 2 tablas, 1 figura y 7 zonas de fórmula para las 8 ecuaciones (juntó o cortó algunas). Sin LaTeX quedan con el texto del PDF y su página. 35 s |
| Docling en Windows, PDF escaneado (OCR) | Bien: mismo resultado que con texto; algunos símbolos de las tablas salen cambiados (φ por Q). 87 s |
| Docling con fórmulas a LaTeX | Bien en la página 3: las 2 fórmulas de Bishop salen correctas en LaTeX (39 s). Las 3 páginas tardaron 25 minutos, por eso LaTeX viene apagado |
| Motor MarkItDown con el PDF de ejemplo | Bien: capítulos, secciones, páginas y las 2 tablas. No lee las ecuaciones: las deja como texto marcado "ecuación sin leer; revisa el PDF" (antes las confundía con tablas). 7 s |
| Frontera ventana / lógica (`tests/test_api.py`) | Bien: la ventana y la terminal solo importan `pdfkb.api` |
| Pruebas automáticas | 46 de 46 pasan |

La carpeta `examples/salida_motor_basic` tiene la salida real del motor `basic` para que veas el formato. Ábrela en Obsidian.

### Lo que quedaba por probar

En ese momento faltaba probar en el PC de Sergio y con un libro real. Eso ya se hizo con el
libro de Braja (ver la sección de la 0.3.0 arriba). Lo que sigue pendiente es otro libro de
otra editorial y uno escaneado (punto 7 de la [hoja de ruta](HOJA-DE-RUTA.md)).

Marker no se probó: su modelo se descarga de Hugging Face, que está bloqueado en el entorno donde se armó esto.
