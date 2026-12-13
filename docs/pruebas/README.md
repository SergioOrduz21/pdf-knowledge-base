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

| Corrida | Libro y páginas | Errores | Comparada con |
|---|---|---|---|
| [2026-12-12-braja-0.2.1-p1-100](2026-12-12-braja-0.2.1-p1-100.md) | Braja 4.ª ed., 1 a 100 | 45 | (primera) |
| [2026-12-12-braja-0.2.1-completo](2026-12-12-braja-0.2.1-completo.md) | Braja 4.ª ed., 1 a 658 | 539 | p1-100 |
