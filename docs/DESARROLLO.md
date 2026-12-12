# Desarrollo

## Instalar

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[docling,markitdown,dev]"
```

Extras de `pyproject.toml`: `docling`, `marker`, `markitdown`, `dev` (pytest), `build` (PyInstaller).

## Pruebas

```powershell
pytest -q
```

| Archivo | Qué prueba |
|---|---|
| `tests/test_api.py` | La API pública, validaciones, registro de motores y la **frontera** interfaz/lógica |
| `tests/test_notes.py` | Notas por sección, partes, que no se corten fórmulas ni tablas |
| `tests/test_pipeline.py` | Niveles de títulos, fragmentos, guardado, búsqueda, motor básico de punta a punta |
| `tests/test_docling_mapping.py` | Traducción de un documento de Docling a bloques (sin descargar modelos) |
| `tests/test_markitdown_engine.py` | Títulos, páginas y tablas con MarkItDown |

Los PDFs de prueba están en `examples/` y son de dominio público. No subas libros con derechos de autor.

Para ver la ventana sin pantalla (Linux): `xvfb-run python -m pdfkb.gui`.

## Construir el programa de Windows

```powershell
pip install -e ".[docling,markitdown,build]"
python packaging/build.py basico     # sin Docling (zip de unos 35 MB)
python packaging/build.py completo   # con Docling y OCR
python packaging/build.py completo --console   # con consola, para ver errores
```

Sale en `dist/<versión>/pdfkb/pdfkb.exe`. Si el completo falla con "No such file" o "Could not import module", falta un paquete en `DOCLING_PACKAGES` de `packaging/build.py`.

## GitHub Actions

`.github/workflows/build-windows.yml` corre en Windows al lanzar la acción a mano o al subir una etiqueta que termina en `.0` (`v0.3.0`, `v1.0.0`); las etiquetas de parche (`v0.2.1`) no lo lanzan:

1. Pruebas.
2. Docling de verdad, sin LaTeX, con los dos PDFs de ejemplo (imprime los resultados en el registro y los guarda como artefacto). Máximo 30 minutos.
3. Construye el .exe (con `LICENSE`, `THIRD_PARTY_NOTICES.md` y `licencias/` al lado), lo prueba convirtiendo un PDF y sube el zip al release `programa-windows`.
4. Al final mide fórmulas a LaTeX en una sola página. Es lento y, si falla o se pasa de 25 minutos, no frena la publicación. Solo se mide en `main`.

Si la lanzas desde otra rama, sube los zips a un release aparte llamado `prueba-<rama>`, así una prueba nunca reemplaza el programa de `main`.

## Ramas, PRs y versiones

Ver [decisión 0025](decisions/0025-ramas-por-lote-y-pr-a-main.md).

- `main` es lo que funciona. Cada lote de arreglos va en una rama corta `lote-<tema>`.
- Al terminar el lote se abre un PR a `main`. Se fusiona cuando el lote pasa la prueba
  con el libro real.
- Para probar un lote desde el código: `git switch lote-<tema>` y luego `abrir.bat`.
  Después de fusionar: `git switch main`. `abrir.bat` trae los cambios de la rama en la
  que esté la carpeta.
- Cada PR sube el último número de la versión (`0.2.1`, `0.2.2`…) en `pyproject.toml` y
  `src/pdfkb/__init__.py`, y anota lo que entra en [CAMBIOS.md](CAMBIOS.md).
- Después de fusionar, se etiqueta ese punto en `main`:
  ```powershell
  git switch main
  git pull
  git tag -a v0.2.1 -m "Lote: lo que entró"
  git push origin v0.2.1
  ```
- Para sacar un .exe nuevo, sube el número del medio (`0.3.0`) y etiqueta igual. Solo las
  etiquetas que terminan en `.0` arman y publican el programa en la release
  `programa-windows`; las demás solo marcan el punto.

## Al terminar un cambio

- `pytest -q` en verde.
- Si cambiaste lo que ve el usuario: README.
- Si cambiaste módulos, nombres o la API: el documento de `docs/` que corresponde y la tabla de [INDEX.md](INDEX.md).
- Si cambiaste el formato de salida: [SALIDA.md](SALIDA.md) y regenera `examples/salida_motor_basic`:
  ```powershell
  pdfkb --kb examples/salida_motor_basic convert examples/apuntes_cimentaciones.pdf --engine basic --title "Apuntes de geotecnia (ejemplo)" --author "Documento de prueba" --book-id apuntes-ejemplo
  ```
- El PDF de ejemplo se arma con Typst desde `examples/apuntes_cimentaciones.typ` (`pip install typst`, luego `python -c "import typst; typst.compile('examples/apuntes_cimentaciones.typ', output='examples/apuntes_cimentaciones.pdf')"`). El escaneado son esas páginas pasadas a imagen a 200 ppp.
