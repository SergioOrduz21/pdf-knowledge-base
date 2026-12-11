# 0001. Llevar un registro de decisiones

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Varias personas (y asistentes de IA) van a tocar el código. Sin un registro, nadie sabe por qué algo está como está y se repiten discusiones.

## Decisión
Cada decisión importante queda en un archivo corto en `docs/decisions/`, numerado, con contexto, decisión, por qué y alternativas.

## Por qué
Es barato de mantener y una IA o un desarrollador lo encuentra rápido desde `docs/INDEX.md`.

## Alternativas descartadas
Un solo documento largo de diseño (se vuelve difícil de leer). No registrar nada.
