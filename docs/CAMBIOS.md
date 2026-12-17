# Cambios por versión

La más nueva arriba. Las versiones que terminan en `.0` tienen programa para Windows; las
demás son puntos de control en `main` (ver [decisión 0025](decisions/0025-ramas-por-lote-y-pr-a-main.md)).

## 0.4.0 (sin publicar todavía)

- Motor nuevo **Escaneados** (`--engine ocr`) para pliegos, contratos y otros PDF escaneados de texto y tablas: EasyOCR lee y pdfkb arma párrafos, tablas y casillas con X. Quita encabezados y pies repetidos, une tablas y párrafos cortados por la página, y corrige el «$» leído como 5 u 8 comparando cada cifra con su valor en letras. No saca fórmulas ni figuras ([decisión 0028](decisions/0028-motor-propio-para-escaneados.md)).
- Probado con un estudio previo de SECOP de 22 páginas: en el PC de Sergio tardó 12 minutos y salió igual que en la prueba en la nube (mismas frases, casillas con X, tablas unidas y montos).

## 0.3.0 (13 de diciembre de 2026)

- Tabla AASHTO: A-4 y A-5 ya no quedan juntos en una celda.
- La ventana y el cuadro para elegir el PDF se ven nítidos con la pantalla al 125 % o 150 %.
- El cuadro para elegir el PDF abre en la última carpeta donde elegiste uno; la primera vez, en el Escritorio.
- Con el libro completo, cada capítulo vuelve a empezar en su primera página (antes las secciones N.1 y N.2 quedaban en el capítulo anterior).
- Las tablas cuyo único aviso era «cifras al revés» ya no piden revisión (el arreglo queda anotado como `fixed_notes`).
- Fórmulas: la Δ del libro ya no cuenta como letra sobrante, y los errores típicos de pix2tex (v leída como ν, «so» por 50, «(%)» leído como letra) se corrigen cuando el PDF lo confirma.
- Tablas: las cifras que el PDF dibuja al revés y se leen igual de los dos lados («9.9», «20.02») ya no salen con espacios.
- Revisor: una palabra con una letra griega que el PDF no tiene como texto ya no cuenta como faltante.
- Un punto numerado como «1. Tamaño de grano» dentro de un capítulo ya no abre un capítulo nuevo cuando se convierte un rango de páginas.
- Las fórmulas marcadas «Revisar» llevan debajo el texto tal cual del PDF, en los capítulos y en `formulas_revision.md`. En una prueba a ciegas con 15 fórmulas dudosas de Braja, LaTeX más ese texto y el título de la sección bastaron para entender 14.
- Libro completo de Braja con este lote: 380 problemas frente a 537 de la 0.2.1 (tablas con aviso 111 a 68, fórmulas 386 a 312, capítulos 40 a 0) y ninguno nuevo.
- Registro de errores por corrida en `docs/pruebas/` (`python -m pdfkb.revision`), con la corrida 0.2.1 de las páginas 1 a 100 como punto de partida.

## 0.2.1 (12 de diciembre de 2026)

Arreglos de las pruebas con las páginas 1 a 100 de Braja. Sin programa nuevo: se prueba
desde el código con `abrir.bat`.

- Las letras de la página se leen una por una con su caja; ya no quedan cifras ni rangos al
  revés (0.9–1.4, 30–50, masas retenidas).
- Solo cuentan como número de ecuación los que van sueltos entre paréntesis y son del
  capítulo en que están.
- pix2tex: si devuelve relleno, la fórmula queda sin LaTeX y marcada para revisar.
- Las páginas cortas del índice ya no salen como capítulos.
- Tabla 2.4: el valor de la Hornblenda vuelve a su fila.
- Tabla AASHTO: las filas con palabras al revés repartidas entre celdas se arman de nuevo
  desde la página. Confirmado con el libro: ya no salen al revés; A-4 y A-5 todavía quedan juntos en una celda.
- Tabla 2.1: la fila de la plagioclasa ya no sale con letras repetidas (las dos líneas que abraza la llave se leen por separado).
- Hoja de ruta hacia la 1.0 y flujo de ramas, PRs y versiones.

## 0.2.0 (12 de diciembre de 2026)

- Programa más liviano: completo 338 MB, básico 47 MB.
- pix2tex dentro del programa: pasa a LaTeX solo las ecuaciones numeradas.
- Texto dibujado al revés se lee por la posición de las letras; filas pegadas se parten.
- La ventana abre dentro de la pantalla y el menú de Motor cambia sin trabarse.
- El programa armado se prueba también con un PDF escaneado.
