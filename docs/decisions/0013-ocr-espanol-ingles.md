# 0013. OCR en español e inglés para libros escaneados

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Algunos libros son escaneos sin texto seleccionable.

## Decisión
El programa detecta si el PDF es escaneado. Si lo es, Docling hace OCR en español e inglés y la ventana lo avisa. Los motores sin OCR rechazan esos PDFs.

## Por qué
El usuario sabe cuándo el resultado es más lento y menos exacto.

## Alternativas descartadas
Pedir al usuario que pase el OCR con otra herramienta antes.
