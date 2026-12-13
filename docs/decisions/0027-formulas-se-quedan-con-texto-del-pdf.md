# 0027. Las fórmulas se quedan así: LaTeX de pix2tex más el texto del PDF

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
Tras el lote del libro completo de Braja, en las páginas 99 a 148 y 287 a 336 había
106 ecuaciones numeradas: 62 coincidían con el PDF, 2 eran falsas alarmas, 30 tenían
errores pequeños pero se entendían y 12 eran inservibles. Las tablas y las figuras,
que son lo que más se repite entre libros y documentos, ya salen completas.

## Decisión
- No se sigue puliendo pix2tex ni se agrega un modelo de fórmulas más pesado, salvo que
  Sergio lo pida.
- Cada fórmula marcada «Revisar» lleva debajo, en los capítulos y en `formulas_revision.md`,
  el texto tal cual del PDF. El LaTeX da la forma; el texto del PDF trae bien letras y números.

## Por qué
La salida es para un RAG, no para una biblioteca bonita: tiene que servirle a una IA o a una
persona. En una prueba a ciegas con 15 fórmulas dudosas (5 de ellas inservibles), el LaTeX,
el texto del PDF y el título de la sección bastaron para entender 14. La que falló tenía la
caja de Docling cortada, algo que ni una imagen habría salvado. Con eso queda útil más del
90 % sin gastar más tiempo ni hardware.

## Alternativas descartadas
- Guardar una imagen de cada fórmula dudosa: unas 390 imágenes más por libro, más peso, y
  no arregla las cajas cortadas.
- Seguir afinando pix2tex o cambiar de modelo: mucho tiempo para pocas fórmulas.
