# 0014. Programa .exe portable armado con GitHub Actions

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Sergio quiere abrir el programa sin instalar Python, y sin pagar por compilarlo.

## Decisión
PyInstaller arma una carpeta con `pdfkb.exe` (sin instalador) en GitHub Actions, gratis. Hay dos versiones en la release: básica (pequeña) y completa (con Docling y PyTorch).

## Por qué
Se descomprime y se abre; para quitarlo se borra la carpeta. La carpeta (en vez de un solo archivo) arranca más rápido y deja las bibliotecas LGPL como archivos aparte.

## Alternativas descartadas
Instalador (Inno Setup, MSI): más trabajo y pide permisos. Un solo `.exe` (onefile): más lento al abrir, y con PyTorch sería enorme.
