# Errores y soluciones

Registro de los problemas que han salido usando pdfkb y cómo se resolvieron. Una
entrada por problema, la más nueva arriba. Al arreglar algo nuevo, agrega aquí su
entrada en el mismo commit.

Cada entrada dice: fecha, lo que se vio, la causa, la solución y dónde quedó
(commit o decisión en [`decisions/`](decisions/README.md)).

---

### En un pliego escaneado se perdían frases, las X y algunos números

- **Fecha:** 14 de diciembre de 2026
- **Se vio:** con un estudio previo de SECOP escaneado (22 páginas, motor Docling con OCR), se perdían frases enteras en las páginas 1, 4 y 6, las X de la lista de permisos de la página 13 y números sueltos de las tablas. Los encabezados de cada página salían como títulos (56 notas) y una tabla cortada entre las páginas 3 y 4 quedaba en dos. Además, el «$» se leía como 5 u 8 («52.133.333,33»).
- **Causa:** pasando solo EasyOCR por las mismas páginas, las frases y las X sí aparecían: se perdían cuando Docling arma párrafos y celdas. El «$» leído como 5 u 8 sí es de la lectura.
- **Solución:** motor nuevo `ocr` («Escaneados»): EasyOCR lee y pdfkb arma el texto con las posiciones. Las tablas salen de sus líneas; las celdas con tinta pero sin texto, y las filas que el OCR juntó, se leen otra vez solas. Los encabezados y pies repetidos quedan una vez; las tablas y párrafos cortados por la página se unen; una lista numerada seguida no abre capítulos. Las cifras «($…)» se comparan con su valor en letras para corregir el «$» ([decisión 0028](decisions/0028-motor-propio-para-escaneados.md)). En el pliego: las frases y las 19 X de la página 13 aparecen, y las tres cifras con el «$» mal leído se corrigen.
- **Dónde:** rama `lote-ocr-escaneados`, `src/pdfkb/engines/ocr_engine.py`, pruebas en `tests/test_ocr_engine.py`.

### Las fórmulas «Revisar» solo con su LaTeX no se entendían

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en las franjas 99 a 148 y 287 a 336 de Braja, de 106 ecuaciones numeradas, 30 tenían errores pequeños de pix2tex y 12 salían inservibles. Una IA o una persona que leyera solo ese LaTeX no podía saber cuál era la fórmula.
- **Causa:** pix2tex adivina la forma desde la imagen y a veces cambia letras, subíndices o números. El texto del PDF trae bien las letras y los números, pero no se guardaba junto a la fórmula dudosa.
- **Solución:** cada fórmula marcada «Revisar» lleva debajo, en los capítulos y en `formulas_revision.md`, el texto tal cual del PDF. No se sigue puliendo pix2tex ([decisión 0027](decisions/0027-formulas-se-quedan-con-texto-del-pdf.md)). En las pruebas a ciegas, LaTeX más ese texto bastaron para entender 14 de 15 fórmulas (primera prueba), 21 de 22 (páginas 287 a 336) y 20 de 20 (libro completo con la 0.3.0).
- **Dónde:** commit d7af1db, `src/pdfkb/render.py` (`formula_to_markdown`), `src/pdfkb/store.py`, prueba `test_a_doubtful_formula_keeps_the_pdf_text_next_to_its_latex`.

### Con un rango de páginas, «1. Tamaño de grano» salía como capítulo

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la prueba con las páginas 99 a 148 de Braja, apareció una carpeta de capítulo «1. Tamaño de grano» entre los capítulos 4 y 5, y se llevó las secciones 4.3 y 4.4.
- **Causa:** «1. Tamaño de grano» es un punto numerado de la sección 4.2, pero un título que empieza con un número solo parece un capítulo. Con el libro completo pasaba desapercibido porque el capítulo 1 ya existía; con un rango que empieza en el capítulo 4, el programa abría un capítulo 1 nuevo.
- **Solución:** un título «N. Algo» con un número menor que el del capítulo en el que va queda como subtítulo (nivel 3), no como capítulo. En el libro completo, los 19 capítulos siguen abriendo en su página. El revisor ahora también avisa cuando sale una carpeta de capítulo que no es «Capítulo N», y en una corrida por rango solo da por arreglados los problemas de capítulos que esa corrida tiene.
- **Dónde:** `src/pdfkb/structure.py` (`fix_contents_and_chapters`), `src/pdfkb/revision.py` (`compare`, chequeo de capítulos), pruebas `test_a_numbered_point_inside_a_chapter_does_not_open_chapter_one` y `test_a_page_range_run_only_fixes_chapter_problems_of_its_own_chapters`.

### Cifras como «9 . 9» salían con espacios en las tablas

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la corrida completa de Braja, 12 celdas en 10 tablas salían como «9 . 9», «2 0 . 0 2» o «4 4», y algunas tablas pedían revisión por «letras separadas».
- **Causa:** el PDF dibuja esas cifras de derecha a izquierda, como otras de la misma tabla, y Docling separa sus letras con espacios. El arreglo de cifras al revés decide la dirección comparando con el texto leído por posición, pero un número que se lee igual al derecho y al revés (9.9, 20.02, 44) no deja decidirla, así que la celda quedaba como venía.
- **Solución:** si la celda tiene las mismas letras que el PDF en ese sitio y solo cambian los espacios, se toma el texto del PDF. Da igual la dirección, porque se lee igual de los dos lados.
- **Dónde:** `src/pdfkb/glyphs.py` (`_spaced_palindrome`), prueba `test_backwards_number_that_reads_the_same_both_ways_loses_its_spaces`.

### El revisor marcaba como faltantes dos palabras con letra griega

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** el registro de la corrida completa decía que «es𝚫s» (p. 295) y «hn𝛄w» (p. 385) no estaban en la página.
- **Causa:** en esas dos páginas el PDF dibuja la letra griega como imagen o con un código que no es texto, así que su texto dice «ess» y «hn·w». La conversión sí trae la letra, así que la salida estaba bien y el error era del revisor.
- **Solución:** una palabra con letras griegas también cuenta como encontrada si, sin ellas, está en la página. El registro de la corrida completa se volvió a sacar: 0 palabras faltantes.
- **Dónde:** `src/pdfkb/revision.py` (`_found`), prueba `test_a_greek_letter_the_page_text_lacks_is_not_a_missing_word`.

### Fórmulas bien leídas marcadas «no coincide» y errores típicos de pix2tex

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la corrida completa de Braja, 388 de 707 fórmulas leídas por pix2tex salían con «no coincide con el texto del PDF». Casi todas decían «sobra una letra griega».
- **Causa:** dos cosas. El comparador ignoraba la letra Δ del libro, porque la fuente de operadores («Optr») la guarda como «¢», así que cada Δ bien leída contaba como sobrante. Y pix2tex se equivoca siempre igual: lee el subíndice v o w como \nu, el 50 de D50 como «so», la s de Gs como \circ y el «(%)» como una letra con subíndice.
- **Solución:** la «¢» de esa fuente cuenta como letra griega. Después de leer cada fórmula, el programa prueba esos cambios uno a uno y solo deja el que acerca el LaTeX a las letras que el PDF imprime; si el PDF de verdad tiene la letra griega, no se toca. Con la salida de esta corrida, 62 de las 388 pasan a coincidir y ninguna de las que coincidían se daña. Las demás son errores reales de lectura y siguen marcadas.
- **Dónde:** `src/pdfkb/formula_latex.py` (`repair_with_pdf`, `OPERATOR_FONT_GREEK`), pruebas `test_pix2tex_slips_are_fixed_only_when_the_pdf_agrees` y `test_delta_in_the_operator_font_counts_as_a_greek_letter`.

### 42 tablas pedían revisión solo porque se habían arreglado cifras al revés

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la corrida completa de Braja, 111 de 186 tablas salían con aviso. En 42 el único aviso era «Algunas cifras venían al revés en el PDF».
- **Causa:** el aviso se ponía cada vez que el programa volvía a ordenar cifras por su posición en la página, aunque el arreglo hubiera salido bien. La revisión contra el PDF original encontró todas esas cifras en su página.
- **Solución:** ese aviso pasa a `fixed_notes` (arreglos hechos) y ya no marca la tabla para revisar. En `tablas_revision.md` aparece como «Arreglado: …». Sergio eligió sacarlas de la lista.
- **Dónde:** `src/pdfkb/engines/docling_engine.py` (`NOTE_REORDERED`), `extract.py`, `store.py`.

### Con el libro completo, los capítulos empezaban unas páginas tarde

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la corrida de las 658 páginas de Braja, cada capítulo empezaba en la página de su primer encabezado repetido («Capítulo 2: Origen…»), no en su primera página. Las secciones 2.1 y 2.2 y sus subtítulos quedaban dentro del capítulo 1, y así en los 19 capítulos (40 secciones sin título). Con solo las páginas 1 a 100 no pasaba.
- **Causa:** para reconocer el índice, el programa buscaba páginas con varias líneas que terminan en número y luego tomaba todo lo que había entre la primera y la última. En el libro completo hay páginas sueltas así muy adentro (listas de resultados, el índice alfabético del final), y el «índice» terminó abarcando casi todo el libro. Los títulos de las primeras páginas de cada capítulo se volvían texto.
- **Solución:** el índice tiene que ser un grupo de páginas seguidas (a 2 páginas o menos una de otra); una página suelta en medio del libro ya no cuenta. Además, un «N.1 Título» corto que salió como párrafo abre el capítulo N, y la línea «C A P Í T U L O N» se quita. Con la salida de esta corrida, los 19 capítulos abren en su primera página y no falta ninguna sección.
- **Dónde:** `src/pdfkb/structure.py` (`contents_pages`, `_missed_section`), prueba `test_chapters_open_on_their_first_page_in_the_whole_book`.

### La ventana y el selector de archivo se veían borrosos

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en Windows, la ventana de pdfkb y el cuadro para elegir el PDF se veían menos nítidos que otros programas.
- **Causa:** el programa no le decía a Windows que sabe dibujarse a la resolución real de la pantalla. Con la pantalla al 125 % o 150 %, Windows dibuja la ventana pequeña y luego la estira como una imagen.
- **Solución:** antes de abrir la ventana, el programa le avisa a Windows que se dibuja a la escala de la pantalla principal (`SetProcessDpiAwareness`). Tk ajusta solo el tamaño de las letras, y el ancho preferido de la ventana se multiplica por la escala.
- **Dónde:** `src/pdfkb/ui/screen.py` (`make_sharp`), llamado en `main` de `src/pdfkb/ui/tk_app.py`.
- **Confirmado:** 12 de diciembre de 2026, Sergio lo probó en su PC desde la rama lote-libro-completo: el selector de archivos ya se ve nítido.

### En la tabla AASHTO, A-4 y A-5 quedaban en la misma celda

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la prueba con la 0.2.1 (Braja4), la mitad de abajo de la tabla AASHTO ya se leía bien, pero los valores de A-4 y A-5 salían juntos en una celda: "36 mín. 36 mín.", "40 máx. 41 mín." y "10 máx. 10 máx.", con la celda de al lado vacía.
- **Causa:** al armar las filas desde la página, cada trozo de la línea va a la columna de Docling que más lo cubre. Docling mide cada columna con todas las celdas de la tabla, y la mitad de arriba (ocho columnas de valores) está repartida distinto de la de abajo (cuatro). Así, una columna quedaba tan ancha que cubría los dos valores.
- **Solución:** si dos trozos seguidos de una línea caen en la misma columna y la columna de al lado está vacía en esa línea, el de afuera pasa a esa columna. Los valores que el libro imprime separados quedan separados.
- **Dónde:** `src/pdfkb/engines/docling_engine.py` (`_spread`).

### La fila de la plagioclasa salía con las letras repetidas

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la prueba con la 0.2.1 (Braja4), la tabla 2.1 traía "effeellddeessppaattoo ddee scoaldciioo" y "CNaa((AAll2SSi3i2OO88))" en la fila de la plagioclasa.
- **Causa:** en el libro, "Plagioclasa" va centrada entre dos líneas ("feldespato de calcio" y "feldespato de sodio") con una llave alta. La llave mide dos líneas, y al agrupar las letras por línea su altura hacía que las tres líneas contaran como una. Al ordenar esa línea de izquierda a derecha, las letras de las dos líneas se intercalaban. Lo destapó el arreglo nuevo de la tabla AASHTO, que arma filas desde la página.
- **Solución:** una letra mucho más alta que las de su línea (como una llave) ya no ensancha el margen para juntar líneas, y si un grupo tiene letras una encima de otra, se parte en sus líneas. La AASHTO queda igual en la simulación y las cifras al revés de las 100 páginas también.
- **Dónde:** `src/pdfkb/glyphs.py` (`_line_groups`, `_unstack`).

### La tabla AASHTO seguía revuelta después de releer la fila entera

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la prueba siguiente (Braja3), la mitad de abajo de la tabla AASHTO salió igual: "0 0 2 úm. N", "0 4 0 1", "á m x á m" y celdas partidas como "36 mín" y ".".
- **Causa:** en esa parte de la tabla, cada fila de Docling toma dos líneas del libro (por ejemplo "Núm. 200" con "Características de", o "Límite líquido" con "Índice de plasticidad"), y sus columnas cortan las palabras. Las letras de una fila de Docling no coinciden con las de una fila del libro, así que releer la fila entera nunca se aplicaba.
- **Solución:** cuando unas filas tienen palabras al revés, esas filas se vuelven a armar desde la página: una fila por línea del libro, y cada trozo de la línea va a la columna que más lo cubre. Las filas vecinas que también quedaron revueltas entran en el mismo arreglo. Solo se aplica si ese tramo tiene exactamente las mismas letras que Docling puso en esas filas. Si no cuadran, el registro lo dice. Probado con una simulación de la página 100 que reparte las letras como lo hace Docling, porque el modelo de tablas no corre aquí.
- **Dónde:** `src/pdfkb/engines/docling_engine.py` (`rebuild_backwards_rows`), `src/pdfkb/glyphs.py` (`pieces_by_position`).

### pix2tex guardaba relleno como si fuera LaTeX

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la prueba de la 0.2.0 (páginas 1 a 100), las ecuaciones 2.4, 2.6, 3.5 y 3.42 salieron como tablas vacías o como "\mathrm{~}" repetido muchas veces.
- **Causa:** pix2tex a veces no reconoce la imagen y devuelve relleno. La comparación con el PDF las marcaba para revisar, pero igual guardaba ese relleno como LaTeX.
- **Solución:** si la respuesta no trae ni el 30 % de las letras y cifras que tiene la fórmula en el PDF, se prueba el otro tamaño de imagen, y si tampoco sirve la fórmula queda sin LaTeX y marcada "Revisar" con la explicación.
- **Dónde:** `src/pdfkb/formula_latex.py` (`unreadable`).

### Valores de los ejemplos tomados como números de ecuación

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** pasos de ejemplos salían con número de ecuación "2.66", "9.81" o "16.2", sacados de cálculos como "(0.098)(2.66)" o "Gs(9.81)".
- **Causa:** se tomaba cualquier número entre paréntesis con forma de número de ecuación, aunque estuviera pegado a otra cosa dentro de una cuenta.
- **Solución:** solo cuenta un número entre paréntesis que va suelto, sin nada pegado antes ni después. Además tiene que ser del capítulo en que está (en el capítulo 3, "16.2" no cuenta). También se acepta con espacios entre las cifras, como "( 3 . 3 9 )".
- **Dónde:** `src/pdfkb/formula_latex.py` (`_standalone_numbers`, `fits_chapter`).

### Capítulos del índice que volvían a salir

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** con la portada y el índice dentro del rango, salían capítulos falsos como "11 Mejoramiento del suelo 266" o "18 Pilotes de cimentación 533".
- **Causa:** una página del índice solo contaba como tal si tenía al menos tres líneas del índice. En las páginas 12 y 15 del libro Docling leyó solo una o dos como texto.
- **Solución:** una página que queda entre dos páginas del índice, o justo después de la última, cuenta como índice con una sola línea. Y un título "N Nombre PÁGINA" cuyo número de página está más de 30 páginas adelante de donde aparece tampoco es un capítulo.
- **Dónde:** `src/pdfkb/structure.py` (`contents_pages`, `far_ahead_contents_line`).

### Rangos y cifras de tablas que seguían al revés

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** después del arreglo de la decisión 0023 seguían al revés "4 . 1 - 9 . 0" (0.9–1.4), "0 5 - 0 3" (30–50) y las masas retenidas "0 1,6 . 1 2" (10 y 21.6) de las Tablas 2.x y 3.1.
- **Causa:** había dos. La principal: al leer las letras de la página, cada letra se emparejaba con su caja por su lugar en el texto que da pdfium, pero ese texto a veces tiene letras de más o de menos. Desde ese punto, cada letra quedaba con la caja de otra y la página no se podía releer. La segunda: el guion largo del libro (–) y el guion corto de Docling (-) se tomaban como letras distintas.
- **Solución:** cada letra se pide a pdfium por su número, junto con su caja, saltando las que pdfium agrega por su cuenta. Los distintos guiones cuentan como el mismo. Simulado en las páginas 1 a 100: 222 arreglos y ninguno equivocado.
- **Dónde:** `src/pdfkb/glyphs.py` (`read_page_glyphs`, `_squeeze`).

### Palabras al revés repartidas entre celdas de una fila

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** la mitad de abajo de la tabla AASHTO (A-4 a A-7) tenía "0 0 2 úm. N" y "á m x á m" sueltos en varias celdas.
- **Causa:** Docling reparte cada letra en la celda que más toca, así que las letras de una palabra al revés quedan en celdas distintas. Ninguna celda tiene todas sus letras y no se podía releer celda por celda.
- **Solución:** si una fila entera tiene las mismas letras que la página en esas cajas y está al revés, se relee la fila completa y cada celda se queda con lo que hay dentro de su caja. Esta parte no se pudo probar con el libro real aquí (el modelo de tablas de Docling no corre en este entorno), solo con una tabla de prueba.
- **Dónde:** `src/pdfkb/glyphs.py` (`reread_row`), `src/pdfkb/engines/docling_engine.py` (`reread_table_rows`).

### Un valor quedaba solo en la fila de abajo

- **Fecha:** 12 de diciembre de 2026
- **Se vio:** en la Tabla 2.4, "Hornblenda" salía sin valor y "3.0–3.47" en una fila aparte, sin nombre.
- **Causa:** Docling partió esa fila en dos.
- **Solución:** una fila sin nombre que llena justo las celdas vacías de la fila de arriba se junta con ella. La tabla queda con una nota para compararla con el PDF.
- **Dónde:** `src/pdfkb/engines/docling_engine.py` (`merge_orphan_rows`).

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
