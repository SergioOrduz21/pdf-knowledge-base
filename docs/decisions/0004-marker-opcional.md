# 0004. Marker queda opcional y fuera del .exe

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Marker a veces lee mejor algunas páginas, pero su código es GPL-3.0 y los pesos de sus modelos tienen límite de ingresos para uso comercial.

## Decisión
Marker se puede instalar aparte como segunda opinión. No va en el `.exe` y `packaging/build.py` lo excluye.

## Por qué
Así el programa principal se puede vender cerrado más adelante sin problemas de licencia.

## Alternativas descartadas
Hacerlo motor por defecto. Quitarlo del todo (se pierde la segunda opinión).
