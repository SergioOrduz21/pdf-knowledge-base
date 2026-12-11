# 0018. Fórmulas a LaTeX apagado por defecto

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
En la prueba de GitHub (procesador de 4 núcleos, sin tarjeta gráfica), Docling tardó 1517 s (unos 25 minutos) en pasar a LaTeX las 7 fórmulas de 3 páginas, y 39 s con las 2 de la página 3 sola: de 20 segundos a 4 minutos por fórmula. Sin LaTeX, las mismas 3 páginas tardaron 35 s. Un libro con cientos de fórmulas tardaría horas o días.

## Decisión
Pasar fórmulas a LaTeX es opcional y viene apagado: casilla en la ventana y `--latex` en la terminal. Sin LaTeX, Docling igual detecta cada fórmula y la guarda con su página en `formulas_revision.md`, con el texto que trae el PDF.

## Por qué
Así se convierte rápido el texto y las tablas de un libro entero, y se activa LaTeX solo en las páginas o capítulos que importan (`--pages`).

## Alternativas descartadas
Dejarlo encendido siempre (demasiado lento). Usar un servicio en la nube (cuesta, ver 0002). Exigir tarjeta gráfica (la herramienta debe correr en cualquier PC, con el procesador).
