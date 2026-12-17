# 0028. Motor propio para PDF escaneados de texto y tablas

- **Fecha:** 2026-12-14
- **Estado:** aceptada (Sergio la probó en su PC con el estudio previo de SECOP el 17 de diciembre de 2026 y salió igual que en la nube)

## Contexto
Con un estudio previo de SECOP escaneado (22 páginas), Docling con EasyOCR perdía o movía frases enteras, las X de las listas de chequeo y algunos números sueltos de las tablas. Pasando solo EasyOCR por las mismas páginas, las frases y las X sí aparecían: la falla estaba en cómo Docling arma párrafos y celdas, no en la lectura.

## Decisión
Un motor nuevo, `ocr` («Escaneados»): EasyOCR lee cada página y pdfkb arma el texto con las posiciones. Las tablas salen de sus líneas dibujadas; las celdas vacías con tinta (una X, un 1) se leen otra vez solas. Los encabezados y pies repetidos quedan una vez. Las tablas y los párrafos cortados por el cambio de página se unen. Las cifras «($…)» se comparan con su valor en letras para corregir el «$» leído como 5 u 8.

## Por qué
No instala nada nuevo (EasyOCR ya viene con Docling) y ataca justo lo que fallaba. En el estudio previo recuperó las frases perdidas y las 19 X de la lista de la página 13.

## Alternativas descartadas
- Marker: Sergio no quiere instalarlo, y no va en el `.exe`.
- OCRmyPDF: en Windows pide instalar Tesseract y Ghostscript aparte.
- Un modelo de lenguaje pequeño que reordene el texto: lento sin tarjeta gráfica y puede cambiar cifras.
- Google Docs desde Drive: archivos de 2 MB o menos y pierde las tablas.
- Para libros escaneados con dibujos sigue siendo mejor Docling, porque este motor no saca figuras.
