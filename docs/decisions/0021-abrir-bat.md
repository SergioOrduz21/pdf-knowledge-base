# 0021. Abrir el programa desde el código con abrir.bat

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
Para probar cambios sin esperar a que se compile el `.exe`, el programa se usa desde el código: una copia del repositorio con su entorno `.venv`. Abrirlo así pide escribir varios comandos cada vez, y hay que acordarse de traer los cambios y de reinstalar cuando cambian las dependencias.

## Decisión
`abrir.bat` en la raíz: con doble clic trae los cambios con `git pull --ff-only`, reinstala si `pyproject.toml` cambió desde la última instalación (guarda una copia en `.venv\pyproject.instalado`) y abre la ventana con el Python de `.venv`, sin activar el entorno. Si algo falla, la consola queda abierta con un mensaje en español.

## Por qué
Un doble clic es lo más simple. `--ff-only` nunca deja conflictos a medias: si no puede traer los cambios, avisa y abre la versión que ya está. Usar `.venv\Scripts\python.exe` directo evita los problemas de activar entornos en PowerShell.

## Alternativas descartadas
- Un script de PowerShell: Windows bloquea scripts `.ps1` por defecto.
- Reinstalar en cada apertura: tarda y no hace falta casi nunca.
