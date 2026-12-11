# 0011. Figuras como imágenes, sin leer gráficas con IA por ahora

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Las gráficas y diagramas tienen información, pero leerlas bien necesita un modelo de visión, que es pesado o de pago.

## Decisión
Las figuras se guardan como imágenes y se insertan en la nota con su leyenda y página. No se interpreta su contenido.

## Por qué
Se conserva todo gratis y en CPU. Se puede agregar más adelante como un paso opcional.

## Alternativas descartadas
Describir cada figura con un modelo de visión local o en la nube.
