# 0008. Ventana básica en Tkinter primero, estética después

- **Fecha:** 2026-12-11
- **Estado:** aceptada

## Contexto
Sergio pidió una ventana sencilla estilo programa de ingeniería clásico (como AASHTO 93) y dejar la estética para después.

## Decisión
La primera ventana usa Tkinter con ttk: formulario, botón Convertir y un recuadro de registro.

## Por qué
Viene con Python, no agrega dependencias y se empaqueta fácil. Gracias a 0007 se puede cambiar luego.

## Alternativas descartadas
CustomTkinter, Qt o una interfaz web (más bonitas, más peso o licencias por revisar).
