# 0005. MarkItDown y Básico para PDFs simples

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Muchos PDFs son de solo texto (apuntes, normas). Para esos, Docling es lento y pesado.

## Decisión
Se agregan dos motores livianos: MarkItDown (Microsoft, MIT) y Básico (pdfplumber). Ninguno hace OCR ni fórmulas; si el PDF es escaneado, el programa lo rechaza y sugiere Docling.

## Por qué
Conversión rápida y un `.exe` básico pequeño.

## Alternativas descartadas
Usar solo Docling para todo.
