# Resultados de la prueba (11 de diciembre de 2026)

## PDF de prueba

`examples/apuntes_cimentaciones.pdf`: 3 páginas escritas para esta prueba (texto libre, CC0), con dos capítulos, ocho ecuaciones (Terzaghi, factores Nc/Nq/Nγ, capacidad admisible, Fellenius y Bishop), dos tablas y una gráfica. Se arma con Typst desde `examples/apuntes_cimentaciones.typ`, así que las ecuaciones son texto matemático real, como en un libro hecho en LaTeX.

La primera versión de este PDF (hecha con LibreOffice) salió **sin las ecuaciones dibujadas**: por eso Docling encontraba 0 fórmulas. Se rehízo el 11 de diciembre.

`examples/apuntes_escaneado.pdf`: el mismo documento convertido a imágenes, para probar el OCR.

No se usó ningún libro con derechos de autor.

## Qué se probó y cómo salió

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
| Programa empaquetado (PyInstaller) | Bien: la versión básica convierte. La completa arranca Docling y llega hasta la descarga de modelos, que aquí está bloqueada |
| Motor MarkItDown con el PDF de ejemplo | Bien: capítulos, secciones, páginas y las 2 tablas (incluida la que no tiene bordes). No lee las ecuaciones |
| Frontera ventana / lógica (`tests/test_api.py`) | Bien: la ventana y la terminal solo importan `pdfkb.api` |
| Pruebas automáticas | 44 de 44 pasan |

La carpeta `examples/salida_motor_basic` tiene la salida real del motor `basic` para que veas el formato. Ábrela en Obsidian.

## Lo que falta probar en tu PC

**Docling y Marker no se corrieron completos aquí**: el entorno en la nube donde se armó esto no tiene acceso a Hugging Face, que es de donde los dos descargan sus modelos la primera vez. En tu PC eso no es problema.

La primera prueba en tu PC es:

```powershell
pdfkb convert examples\apuntes_cimentaciones.pdf --title "Apuntes de geotecnia (ejemplo)" --book-id apuntes-docling
```

Debería salir con 8 fórmulas en `formulas_revision.md`, 2 tablas en `tablas.xlsx` y 1 figura. Si algo sale distinto, ese resultado es lo que hay que revisar.

Después, el escaneado (prueba el OCR):

```powershell
pdfkb convert examples\apuntes_escaneado.pdf --title "Apuntes escaneados" --book-id apuntes-ocr
```
