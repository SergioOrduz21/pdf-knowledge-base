# 0007. La lógica está separada de la ventana

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Sergio quiere poder cambiar la ventana por otra tecnología sin tocar la lógica.

## Decisión
La ventana (`ui/tk_app.py`) y la terminal (`cli.py`) solo importan `pdfkb.api`. Una prueba (`tests/test_api.py`) falla si alguna importa otra cosa del núcleo.

## Por qué
Cambiar Tkinter por otra cosa (web, Qt, etc.) es escribir un archivo nuevo en `ui/` que use la misma API.

## Alternativas descartadas
Ventana y lógica mezcladas (más rápido al inicio, caro de cambiar).
