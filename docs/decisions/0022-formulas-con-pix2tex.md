# 0022. Fórmulas a LaTeX con pix2tex

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
El modelo de fórmulas de Docling tarda de 20 s a 4 min por fórmula en un PC sin tarjeta
gráfica ([0018](0018-latex-opcional.md)). Un libro como el de Braja Das tiene cientos.
Además, de 111 fórmulas que Docling encontró en 100 páginas, unas 57 eran ecuaciones
numeradas como (3.4) y unas 36 pasos de ejemplos resueltos que solo repiten esas ecuaciones.

## Decisión
- Docling sigue encontrando dónde está cada fórmula. Cada fórmula se recorta de la página
  y la lee pix2tex (LaTeX-OCR, MIT). El modelo de Docling queda como opción ("con Docling").
- Por defecto solo se pasan las ecuaciones numeradas; el número impreso se guarda en
  `equation_number` de `formulas.json`. "Todas las fórmulas" sigue disponible.
- Cada resultado se compara con el texto que el PDF tiene en ese recorte. Si sobran o
  faltan letras, se lee otra vez a otro tamaño; si sigue sin coincidir, la fórmula queda
  marcada «Revisar» en `formulas_revision.md`.
- Los pesos (unos 120 MB) se descargan la primera vez y se revisa su SHA-256.

## Por qué
Medido en CPU con las páginas 57 y 70 a 85 del libro (41 ecuaciones numeradas):
unos 0,75 s por fórmula, contra minutos con Docling. Los 41 números de ecuación salieron
bien. 33 fórmulas coincidieron con el PDF y las 33 están correctas; 8 quedaron marcadas
para revisar (7 de verdad tienen errores; la otra es una falsa alarma por la fuente griega).
Ninguna fórmula mala pasó sin marca.

## Alternativas descartadas
- Solo el modelo de Docling: correcto pero demasiado lento para un libro.
- Pasar todas las fórmulas siempre: triplica el tiempo con pasos de ejemplos que no aportan.
- Otros lectores de fórmulas (Nougat, Marker/Texify): licencias que no sirven para vender
  cerrado o mucho más pesados.
