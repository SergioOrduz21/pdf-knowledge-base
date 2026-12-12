# 0023. Leer por posición el texto que el PDF dibuja al revés

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
En el libro de Braja Das muchas cifras de tablas salían al revés y con espacios:
"0 5 7 . 4" en vez de 4.750, "N 002 úm." en vez de Núm. 200. Las letras están en su
sitio en la página, pero el archivo las dibuja de derecha a izquierda, y Docling copia
ese orden. Pasa en tablas de casi todos los capítulos (52 líneas en las primeras 100
páginas) y en algunas fórmulas, como la (2.6). Las mismas fórmulas guardan las letras
griegas como latinas ("r" por ρ) con una fuente griega.

## Decisión
- `src/pdfkb/glyphs.py` lee con pypdfium2 cada letra de la página con su caja y su fuente,
  y arma el texto de una zona por posición: líneas de arriba abajo, letras de izquierda a
  derecha, espacios donde hay hueco.
- Después de cada lote de Docling se revisan las celdas de tabla, los párrafos y las
  fórmulas. El texto de Docling se cambia solo si (1) usa exactamente las mismas letras que
  la zona de la página y (2) la mayoría de sus palabras están escritas al revés. Si no, se
  deja como venía.
- En las fórmulas, las letras de una fuente griega se cambian por la letra griega.
- Una fila de tabla cuyas celdas apilan varias líneas (la Tabla 2.4) se parte en una fila
  por línea, según la altura de cada línea.
- Toda tabla tocada lleva una nota en `tablas_revision.md`.

## Por qué
El orden en el archivo es lo que falla, y la posición en la página es lo que se ve impreso,
así que leer por posición da lo que el lector ve. Las dos condiciones impiden cambiar texto
bueno: probado en las 3487 líneas de las primeras 100 páginas, arregla 52 y no estropea
ninguna. pypdfium2 ya viene con Docling, no agrega peso.

## Alternativas descartadas
- Invertir cualquier grupo de letras separadas por espacios: no distingue "12" de "21",
  ni sirve para celdas de dos cifras como "0 1".
- OCR de la tabla: más lento y con sus propios errores, cuando el texto correcto ya está en
  el PDF.

## Ampliación (12 de diciembre de 2026, tras la prueba de la 0.2.0)
Por qué: en la tabla AASHTO, Docling reparte las letras de una palabra al revés entre
varias celdas, así que ninguna celda tiene todas sus letras y la regla de arriba no la
toca. Las mismas dos condiciones siguen protegiendo el texto bueno si se aplican a la fila
entera: las letras de toda la fila tienen que ser exactamente las de las cajas de sus
celdas en la página.

- Si una fila no se arregló celda por celda, se prueba la fila completa con las mismas dos
  condiciones. Si se cumplen, cada celda toma el texto que hay dentro de su caja. Solo en
  filas donde cada celda ocupa una fila y una columna.
- Una fila sin nombre que llena justo las celdas vacías de la fila de arriba (la
  Hornblenda de la Tabla 2.4) se junta con esa fila. La tabla lleva su nota.
- Las letras de la página se piden a pdfium una por una, por su número. Antes se tomaban
  del texto de la página y se emparejaban con sus cajas por su lugar en ese texto, pero ese
  texto puede tener letras de más o de menos, y desde ahí todo quedaba corrido.

## Segunda ampliación (12 de diciembre de 2026, tras la prueba con Braja3)
Por qué: en la mitad de abajo de la tabla AASHTO las filas de Docling no siguen las líneas
del libro (cada una toma dos), así que ni la celda ni la fila tienen las letras de una sola
fila del libro. La página sí tiene cada línea bien, así que ahí la posición es la mejor
fuente para todo el tramo, no solo para el orden de las letras.

- Si una fila tiene al menos tres letras de palabras al revés, ella y sus vecinas revueltas
  se arman de nuevo desde la página: una fila por línea, y cada trozo de texto separado por
  un espacio ancho va a la columna cuyas celdas más lo cubren.
- Se aplica solo si el tramo tiene exactamente las letras que Docling puso en esas filas
  (se prueba también con hasta dos filas más a cada lado). Si no, se deja como venía y el
  registro lo dice. La tabla lleva una nota propia en `tablas_revision.md`.
