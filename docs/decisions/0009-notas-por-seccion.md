# 0009. Notas por sección con un máximo de líneas

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Un libro en un solo `.md` es imposible de leer o de citar.

## Decisión
Una nota por capítulo y una por sección. Si una sección pasa del máximo, se parte en 2 o 3 partes en límites de párrafo (nunca en medio de una fórmula o tabla), enlazadas con anterior y siguiente. El máximo es 500 líneas por defecto y se cambia en la ventana o con `--max-lines`.

## Por qué
Notas de tamaño manejable que respetan la estructura del libro.

## Alternativas descartadas
Partir por número fijo de páginas (corta temas a la mitad).
