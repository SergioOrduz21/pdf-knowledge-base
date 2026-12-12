# 0025. Una rama corta por lote y un PR a main

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
Desde el 11 de diciembre todo se hizo en la rama `ventana-ajustable`, que llegó a 15
commits por delante de `main` (ventana, pix2tex, lectura por posición, versión 0.2.0 y los
arreglos de las pruebas con Braja). Sergio quiere puntos de control en `main` y no un solo
salto grande al final.

## Por qué
Un PR por lote deja en `main` un punto al que se puede volver, con la lista de lo que entró
y sus pruebas. Si un lote sale mal, se deshace ese PR sin tocar los demás. Una rama que vive
semanas acumula tanto que ya no se puede revisar de una vez.

## Decisión
- `main` es la versión que funciona. No se trabaja directo en ella.
- Cada lote de arreglos va en una rama corta, con nombre `lote-<tema>` (por ejemplo
  `lote-tabla-aashto`). Al terminar el lote se abre un PR a `main` con lo que entra.
- Sergio prueba el lote desde la rama (`git switch lote-<tema>`, luego `abrir.bat`) y
  fusiona el PR cuando le sirve. Después vuelve a `main` (`git switch main`).
- Un PR a `main` por cada lote que pasa la prueba de Sergio, no uno por versión.
- Cada PR fusionado sube el último número y lleva su etiqueta: `v0.2.1`, `v0.2.2`… Así cada
  punto de control tiene nombre y se sabe con cuál se probó. Esas etiquetas no arman programa.
- Cuando se juntaron varios lotes y vale la pena un .exe nuevo, sube el número del medio y
  el último vuelve a cero: `v0.3.0`. Solo las etiquetas que terminan en `.0` arman y
  publican el programa.
- El número va en `pyproject.toml` y en `src/pdfkb/__init__.py` (una prueba revisa que
  coincidan), se cambia en el mismo PR y la ventana lo muestra en su título.
- Lo que entró en cada versión se anota en [CAMBIOS.md](../CAMBIOS.md).

## Alternativas descartadas
- Etiquetar solo las versiones con .exe: entre una y otra hay varios lotes sin nombre, y
  no se sabe cuál de ellos se estaba probando.
- Seguir en una rama larga y fusionar solo en versiones grandes: el salto a `main` queda
  enorme y difícil de revisar o de deshacer por partes.
- Trabajar directo en `main`: cada arreglo a medias llegaría al `abrir.bat` de Sergio.
