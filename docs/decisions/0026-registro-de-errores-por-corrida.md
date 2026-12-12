# 0026. Un registro de errores por corrida

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
Comparar una salida contra el PDF dice qué está mal hoy, pero no qué estaba mal antes. Sin
eso no se sabe si un lote arregló algo o dañó otra cosa.

## Decisión
`python -m pdfkb.revision` revisa el libro convertido contra el PDF original y deja en
`docs/pruebas/` un archivo por corrida con los errores por tipo (número, palabra, tabla,
fórmula, capítulo) y página, marcados como nuevos, siguen o arreglados frente a la corrida
anterior.

## Por qué
Es lo que pidió Sergio: ver en cada intento qué error sale y cómo se va resolviendo. Cada
error tiene una clave fija (tipo, página y el pedazo que falla), así que se puede seguir de
una corrida a otra.

## Alternativas descartadas
- Comparar con el `.md` de la corrida anterior: repite los errores viejos como si fueran buenos.
- Anotar a mano en `errores-y-soluciones.md`: ese archivo explica causas y arreglos; el conteo por corrida sale mejor automático.
