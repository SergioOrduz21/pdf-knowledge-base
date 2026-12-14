# Registro de corridas

Cada vez que se convierte un libro de prueba, queda aquí un archivo con los errores que
salieron, por tipo y página, comparados con la corrida anterior: cuáles son **nuevos**,
cuáles **siguen** y cuáles se **arreglaron**. Así se ve si cada lote mejora o daña algo.

Cada corrida deja dos archivos con el mismo nombre (fecha, libro, versión y páginas):

- `.md`: para leer. Una tabla con el conteo por tipo y la lista de cada error.
- `.json`: para el programa. La corrida siguiente lo usa como `--anterior`.

## Tipos de error

| Tipo | Qué es |
|---|---|
| Números que no están en la página | Una cifra del texto o de una tabla que no aparece en la página del PDF original |
| Palabras que no están en la página | Una palabra que no aparece en el PDF (letras dobles, revueltas o al revés) |
| Tablas con aviso | Tablas que el propio programa marcó para revisar, con su motivo |
| Fórmulas para revisar | Fórmulas cuyo LaTeX no coincide con el PDF o que pix2tex no pudo leer |
| Capítulos y secciones | Capítulos que faltan, secciones «N.M» que no salieron como título o que quedaron dentro de otro capítulo |

Se compara contra el PDF original, no contra el resultado de otra corrida. Un error cuenta
como arreglado solo si su página entró en la corrida nueva.

## Cómo se hace

```
python -m pdfkb.revision "D:\PDF Knowledge Base\books\<libro>" libro.pdf --nombre 2026-12-12-braja-0.2.1-p1-100 --anterior docs/pruebas/<corrida-anterior>.json
```

El PDF puede ir entero o en partes, en orden. Los libros con derechos de autor no se suben
al repositorio: el reporte guarda solo pedazos cortos (una palabra, un número, una celda).

## Corridas

Conteo por tipo: tablas con aviso, fórmulas para revisar y capítulos o secciones. Los
números y palabras que no están en la página quedaron en 0 desde la corrida completa con la 0.2.1.

| Corrida | Libro y páginas | Errores | Tablas | Fórmulas | Capítulos | Comparada con |
|---|---|---|---|---|---|---|
| [2026-12-12-braja-0.2.1-p1-100](2026-12-12-braja-0.2.1-p1-100.md) | Braja 4.ª ed., 1 a 100 | 45 | 20 | 19 | 0 | (primera; además 1 número y 5 palabras) |
| [2026-12-12-braja-0.2.1-completo](2026-12-12-braja-0.2.1-completo.md) | Braja 4.ª ed., 1 a 658 | 537 | 111 | 386 | 40 | p1-100 |
| [2026-12-12-braja-lote-p99-148](2026-12-12-braja-lote-p99-148.md) | Braja 4.ª ed., 99 a 148 | 22 | 8 | 13 | 1 | 0.2.1-completo |
| [2026-12-12-braja-lote-p287-336](2026-12-12-braja-lote-p287-336.md) | Braja 4.ª ed., 287 a 336 | 41 | 8 | 30 | 3 | 0.2.1-completo |
| [2026-12-12-braja-lote-p287-336-b](2026-12-12-braja-lote-p287-336-b.md) | Braja 4.ª ed., 287 a 336 | 38 | 8 | 30 | 0 | lote-p287-336 |
| [2026-12-13-braja-lote-completo](2026-12-13-braja-lote-completo.md) | Braja 4.ª ed., 1 a 658 (versión 0.3.0) | 380 | 68 | 312 | 0 | 0.2.1-completo |

En la corrida `p287-336-b`, los 3 capítulos de más de la corrida anterior ya no salen, pero
el conteo no los marca como arreglados: esos problemas no tienen página y su número de
capítulo (2, 3 y 4) no es de la franja. Las notas del registro lo explican.

## Pruebas a ciegas

Además del conteo, se toma una muestra de fórmulas «Revisar» o de tablas con aviso, se lee
solo con lo que quedó en la salida (sin mirar el PDF) y después se compara con el PDF.

| Fecha | Muestra | Entendidas |
|---|---|---|
| 12 de diciembre de 2026 | 15 fórmulas dudosas de las franjas (5 inservibles en LaTeX) | 14 de 15 |
| 12 de diciembre de 2026 | 22 fórmulas «Revisar» de las páginas 287 a 336 | 21 de 22 |
| 13 de diciembre de 2026 | 20 fórmulas «Revisar» del libro completo, versión 0.3.0 | 20 de 20 |
| 13 de diciembre de 2026 | 6 tablas con aviso del libro completo, versión 0.3.0 | 4 completas y 2 con ayuda del título; cifras bien en las 6 |

La primera está en la [decisión 0027](../decisions/0027-formulas-se-quedan-con-texto-del-pdf.md); las otras, en las notas del registro de su corrida (`p287-336-b` y `lote-completo`).
