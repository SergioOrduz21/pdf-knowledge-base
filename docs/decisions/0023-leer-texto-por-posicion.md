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
