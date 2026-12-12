# Errores y soluciones

Registro de los problemas que han salido usando pdfkb y cómo se resolvieron. Una
entrada por problema, la más nueva arriba. Al arreglar algo nuevo, agrega aquí su
entrada en el mismo commit.

Cada entrada dice: fecha, lo que se vio, la causa, la solución y dónde quedó
(commit o decisión en [`decisions/`](decisions/README.md)).

---

### El recorte de PyTorch borraba un archivo de más

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la primera prueba de la 0.2.0, el registro del CI mostró que además de `protoc.exe` se había borrado `torch/distributed/checkpoint/protocol.py`.
- **Causa:** el recorte buscaba "protoc*" en toda la carpeta de PyTorch, y "protocol.py" también empieza así. pdfkb no usa esa parte de PyTorch, por eso las pruebas pasaron igual.
- **Solución:** el recorte busca solo dentro de `torch/bin`, donde están las dos herramientas.
- **Dónde:** `packaging/build.py` (`PRUNE`).

### La licencia de pluggy no se copiaba junto al programa

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** al preparar los recortes de la 0.2.0, se comprobó qué librerías carga Docling al arrancar. Una es pluggy, que estaba en la lista de "solo para probar" de `build.py`.
- **Causa:** se la había puesto en esa lista junto con pytest, que también la trae. Por eso el programa la llevaba dentro pero su licencia no se copiaba a la carpeta `licencias/`.
- **Solución:** pluggy sale de esa lista y queda en `THIRD_PARTY_NOTICES.md`. Los recortes de la 0.2.0 se probaron importando pdfkb, Docling y pix2tex con las librerías recortadas bloqueadas.
- **Dónde:** `packaging/build.py`, [decisión 0024](decisions/0024-programa-mas-liviano.md).

### Cifras de tablas al revés y separadas por espacios

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la segunda prueba con Braja (páginas 50 a 100), unas 52 celdas salían como "0 5 7 . 4" en vez de 4.750, "0 1" en vez de 10, "4 . 1 - 9 . 0" en vez de 0.9-1.4 (Tablas 2.5 y 3.1, entre otras). Otras celdas de la misma tabla salían bien.
- **Causa:** el PDF dibuja esas cifras de derecha a izquierda, cada letra en su sitio. Docling copia el orden del archivo, no el de la página. El arreglo anterior solo daba vuelta los casos que se notaban por la forma (como "058.0"), así que "057.4" o "12" pasaban.
- **Solución:** cada celda, párrafo y fórmula se vuelve a leer por la posición de sus letras en la página, solo cuando usa las mismas letras y la mayoría de sus palabras salieron al revés. La tabla queda con una nota en `tablas_revision.md`.
- **Dónde:** `src/pdfkb/glyphs.py`, [decisión 0023](decisions/0023-leer-texto-por-posicion.md).

### La Tabla 2.5 perdió su fila de títulos

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** la tabla de tamices empezaba en "4 | 4.750", sin "Tamiz núm. | Abertura (mm)".
- **Causa:** en el PDF esos títulos están dibujados como figuras, no como texto, así que no hay letras que leer sin OCR.
- **Solución:** toda tabla cuya primera fila son solo números queda marcada en `tablas_revision.md` para poner los títulos a mano.
- **Dónde:** `src/pdfkb/textfix.py` (`check_table`).

### La Tabla 2.4 juntaba 11 minerales en una sola celda

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** los nombres de los minerales quedaban todos en una celda y sus valores en otra, con Hornblenda en una fila aparte.
- **Causa:** Docling no vio las líneas que separan las filas porque la tabla no las tiene.
- **Solución:** si las celdas de una fila apilan varias líneas, la fila se parte en una por línea, juntando las líneas que están a la misma altura. Queda con una nota para compararla con el PDF.
- **Dónde:** `src/pdfkb/glyphs.py` (`stack_rows`), [decisión 0023](decisions/0023-leer-texto-por-posicion.md).

### Tabla AASHTO: mitad de abajo al revés y "Tabla 4.1" dentro de la primera celda

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** de A-4 a A-7 salía "N 002 úm." y ".ním 63"; la primera celda empezaba con "Tabla 4.1".
- **Causa:** la mitad de abajo es el mismo caso de letras dibujadas al revés. El rótulo de la tabla está escrito aparte del resto del título y Docling lo metió en la tabla.
- **Solución:** la mitad de abajo se arregla con la lectura por posición. Un "Tabla N.N" al comienzo de la primera celda se pasa al título de la tabla.
- **Dónde:** `src/pdfkb/glyphs.py`, `src/pdfkb/textfix.py` (`move_label_to_caption`).

### Fórmulas sin número de ecuación, con letras latinas en vez de griegas y la (2.6) al revés

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** `equation_number` vacío aunque el texto traía "(2.1)"; "r" y "h" en vez de ρ y η; la fórmula de la página 58 salía ") 6 . 2 ( K B 30h"; todas las fórmulas con la misma prioridad.
- **Causa:** la prueba se hizo antes de que existiera la búsqueda del número de ecuación, que además no aceptaba "( 2 . 7 )" con espacios ni números al revés. El libro guarda las letras griegas como latinas con una fuente griega, y la lista de letras de cada página solo se explicaba en la hoja de revisión.
- **Solución:** el número se reconoce también con espacios o al revés. El texto de cada fórmula se lee por posición cuando está al revés o tiene letras de una fuente griega, que pasan a ser griegas (ρs, γd). Las fórmulas sin número quedan con prioridad baja, porque suelen ser pasos de un ejemplo.
- **Dónde:** `src/pdfkb/formula_latex.py`, `src/pdfkb/glyphs.py`, `src/pdfkb/extract.py`.

### Rangos con un carácter raro en vez del guion

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la Tabla 2.4 los rangos como 2.65–2.80 llegaban con un carácter de control en el medio.
- **Causa:** la fuente del libro guarda el guion de los rangos con el código 5.
- **Solución:** ese código entre dos cifras se cambia por "–".
- **Dónde:** `src/pdfkb/textfix.py`, `src/pdfkb/glyphs.py`.

### pix2tex marcaba «Revisar» fórmulas que estaban bien

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en el PDF de ejemplo, 6 de 7 fórmulas salían para revisar, y una de ellas, `m_α(n) = cos α_n + ...`, estaba bien.
- **Causa:** la comparación con el texto del PDF no contaba las letras de `\cos`, `\tan` y `\sin`, que el PDF sí escribe; contaba como letras los nombres de `\begin{array}{c c}`; y no reconocía como griegas las letras en cursiva matemática (𝛾, 𝜙).
- **Solución:** se cuentan las letras de esas funciones, se ignoran los nombres de entornos y las letras matemáticas se pasan a su forma normal antes de comparar. En las 41 ecuaciones de Braja el resultado no cambió: 33 bien y 8 marcadas.

### En una prueba del CI, la conversión con OCR se cerró sola

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** la conversión del PDF escaneado de ejemplo terminó sin mensaje de error y sin resultado.
- **Causa:** no se encontró; al repetir la misma prueba sin cambiar nada, pasó. Se toma como una falla pasajera del computador del CI.
- **Solución:** ninguna por ahora. Si vuelve a pasar, investigar si es falta de memoria.

### Al cambiar de motor la ventana se trababa un momento

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** al abrir el desplegable de Motor y elegir otro, la app se ponía lenta y se congelaba.
- **Causa:** cada cambio de motor volvía a leer el PDF entero para contar páginas y ver si era escaneado, y lo hacía en el mismo hilo que dibuja la ventana.
- **Solución:** el PDF se revisa una sola vez por archivo y en segundo plano; cambiar el motor solo reescribe la línea de aviso.
- **Dónde:** commit `50712b5`, [decisión 0019](decisions/0019-ventana-se-ajusta-a-la-pantalla.md).

### La ventana abría corrida hacia arriba, con la barra de título fuera de la pantalla

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** con la barra de tareas de Windows arriba, la barra de título y el inicio de "1. Archivo PDF" quedaban detrás de ella y no se podía arrastrar la ventana.
- **Causa:** la posición suponía la barra de tareas abajo y ponía la ventana pegada al borde superior de la pantalla.
- **Solución:** se pide a Windows el área libre de la pantalla, esté donde esté la barra de tareas, y la ventana se centra ahí con el marco completo dentro. Al cerrar se guarda la posición en `Documents\pdfkb\ventana.txt` y se reusa si cabe.
- **Dónde:** commit `50712b5`, [decisión 0019](decisions/0019-ventana-se-ajusta-a-la-pantalla.md).

### Había que repetir varios pasos cada vez que se quería abrir la app

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** para abrir la ventana desde el código había que activar el entorno, actualizar e instalar a mano.
- **Solución:** `abrir.bat` hace todo con doble clic: trae los cambios (`git pull`), reinstala solo si cambiaron las dependencias y abre la ventana.
- **Dónde:** commit `b8f1770`, [decisión 0021](decisions/0021-abrir-bat.md).

### La instalación desde el código fallaba con Python 3.15

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** `pip install` no encontraba PyTorch.
- **Causa:** Python 3.15 es más nuevo que las versiones para las que PyTorch publica paquetes.
- **Solución:** crear el entorno con Python 3.12: `py -3.12 -m venv .venv`.

### Pasar fórmulas a LaTeX era demasiado lento

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** con la opción de LaTeX, un libro tardaba horas: el modelo de fórmulas de Docling tarda de 20 s a 4 min por fórmula en un computador sin tarjeta gráfica.
- **Solución en dos pasos:** primero la opción quedó apagada por defecto (commit `2c38ce0`, [decisión 0018](decisions/0018-latex-opcional.md)). Después, Docling solo encuentra las fórmulas y pix2tex las lee: cerca de 0,75 s por fórmula, y por defecto solo las ecuaciones numeradas ([decisión 0022](decisions/0022-formulas-con-pix2tex.md)).

### La página del PDF se confundía con la página impresa

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** en el libro de Braja Das las citas decían una página que no coincidía con la impresa: había un desfase de 21.
- **Causa:** la portada, el prólogo y el índice ocupan páginas del PDF antes de la página 1 impresa.
- **Solución:** el desfase se detecta solo leyendo los números impresos al pie o arriba de las páginas; también se puede escribir a mano en "Páginas antes de la página 1 impresa".
- **Dónde:** commit `b9741e0`, [decisión 0020](decisions/0020-arreglos-tras-la-primera-prueba-con-un-libro.md).

### OCR en un PDF digital, palabras partidas y letras griegas cambiadas

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** el OCR corría aunque el PDF tenía texto; salían palabras partidas como "específi ca"; ρ salía como r y η como h.
- **Causa:** el OCR estaba encendido para todas las páginas; las ligaduras (fi, fl) venían como un carácter aparte; la fuente griega del libro guarda las letras griegas como letras latinas.
- **Solución:** el OCR corre solo en las páginas escaneadas; las ligaduras partidas se unen; las páginas con letras griegas quedan listadas para revisarlas.
- **Dónde:** commit `b9741e0`, [decisión 0020](decisions/0020-arreglos-tras-la-primera-prueba-con-un-libro.md).

### Una tabla con varias filas metidas en una sola celda

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** en la Tabla 2.4 (p. 54) los minerales quedaban todos en una celda y una fila desalineada.
- **Causa:** el detector de tablas de Docling no separó bien las filas de esa tabla.
- **Solución:** no se puede arreglar sola con seguridad, así que las tablas sospechosas se marcan en `tablas_revision.md` para revisarlas a mano.
- **Dónde:** commit `b9741e0`.

### Texto girado salía al revés

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** en las páginas 23, 68 y 100 había texto escrito de atrás para adelante.
- **Causa:** ese texto está girado en la página (rótulos de figuras y tablas de lado).
- **Solución:** se detecta el texto invertido y se voltea.
- **Dónde:** commit `b9741e0`.

### Todo el libro quedaba dentro del último capítulo

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** todas las notas quedaban bajo "19 Pozos perforados".
- **Causa:** las líneas del índice del libro (tabla de contenido) se tomaban como títulos de capítulo, y el último del índice se quedaba con todo.
- **Solución:** las líneas del índice ya no cuentan como capítulos.
- **Dónde:** commit `b9741e0`.

### El aviso de celdas de tabla descartadas no decía dónde

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** el registro avisaba que se descartaron celdas, sin decir de qué tabla.
- **Solución:** el aviso ahora dice la página y la tabla.
- **Dónde:** commit `b9741e0`.

### Avisos raros de Docling en la primera corrida

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** mensajes sobre descarga de modelos, `HF_TOKEN` y `hf_xet`.
- **Causa:** son avisos normales de la librería que descarga los modelos; salen solo la primera vez.
- **Solución:** no era un error; esos avisos se ocultaron para no asustar.
- **Dónde:** commit `b9741e0`.

### La ventana abría más grande que la pantalla

- **Fecha:** 11 de diciembre de 2026
- **Se vio:** casi no se podía cambiar el tamaño ni maximizar.
- **Solución:** la ventana abre al tamaño de la pantalla, el formulario se desplaza con la rueda y los botones quedan siempre abajo.
- **Dónde:** commit `a732b7a`, [decisión 0019](decisions/0019-ventana-se-ajusta-a-la-pantalla.md).

### Problemas encontrados al armar el .exe

- **Docling no encontraba fórmulas en el PDF de ejemplo** porque ese PDF, hecho con LibreOffice, no tenía las ecuaciones dibujadas. Se rehízo con Typst, y de paso MarkItDown dejó de convertir ecuaciones en tablas (commit `cecbbcd`).
- **Al .exe completo le faltaban archivos de datos de `kernels`**, que necesita el procesador de imágenes de transformers. Se incluyeron al empaquetar (commit `1b1d91f`).
