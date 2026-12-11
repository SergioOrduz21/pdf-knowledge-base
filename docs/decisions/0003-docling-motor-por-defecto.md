# 0003. Docling como motor por defecto

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Los libros de ingeniería tienen fórmulas, tablas, figuras y a veces son escaneados. Hace falta un motor que haga todo eso gratis y en CPU.

## Decisión
Docling (IBM) es el motor por defecto.

## Por qué
Licencia MIT (permite uso comercial), corre en CPU, saca fórmulas a LaTeX, tablas, figuras y trae OCR.

## Alternativas descartadas
Marker (mejor en algunos libros, pero con licencia restrictiva, ver 0004). PyMuPDF4LLM (AGPL, ver 0015).
