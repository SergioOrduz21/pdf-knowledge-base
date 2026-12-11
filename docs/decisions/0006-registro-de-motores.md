# 0006. Motores enchufables con un registro

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Sergio quiere poder agregar más motores en el futuro sin rehacer el programa.

## Decisión
Cada motor se registra en `src/pdfkb/engines/__init__.py` con un `EngineInfo` (nombre, qué sabe hacer, qué instalar). Se importa solo cuando se usa. La ventana y la terminal leen la lista del registro.

## Por qué
Agregar un motor es un archivo nuevo y una línea de registro. Ver `docs/MOTORES.md`.

## Alternativas descartadas
Un `if` por motor en el pipeline (se vuelve inmanejable).
