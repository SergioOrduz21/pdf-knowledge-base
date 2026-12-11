# 0015. Licencia propietaria y revisión de licencias de dependencias

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Sergio quiere proteger el código desde el inicio por si algún día lo distribuye o lo vende.

## Decisión
El proyecto es propietario, todos los derechos reservados, a nombre de Sergio Alejandro Orduz. Se revisó la licencia de cada dependencia en `THIRD_PARTY_NOTICES.md`. No se usan componentes que obliguen a abrir el código (Marker fuera del `.exe`, PyMuPDF no se usa, se usa pypdfium2). El `.zip` incluye los textos de licencia.

## Por qué
Es lo más protector y se puede abrir después; al revés no se puede.

## Alternativas descartadas
MIT u otra licencia abierta (lo que tenía al principio). Esto no es asesoría legal.
