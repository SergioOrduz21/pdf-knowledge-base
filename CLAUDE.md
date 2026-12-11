# Guía para asistentes de IA

pdfkb convierte libros de ingeniería en PDF a notas Markdown citables (libro, capítulo, sección, página), con fórmulas, tablas y figuras aparte. Gratis y local.

**Empieza por [docs/INDEX.md](docs/INDEX.md)**: te dice qué archivo tocar para cada cosa. Por qué se decidió cada cosa está en [docs/decisions/](docs/decisions/README.md).

## Reglas

- Las interfaces (`src/pdfkb/ui/`, `src/pdfkb/cli.py`) importan solo `pdfkb.api`. Si una interfaz necesita algo nuevo, agrégalo a `api.py` con prueba. Ver [docs/INTERFAZ_Y_API.md](docs/INTERFAZ_Y_API.md).
- Un motor nuevo = un archivo `engines/<clave>_engine.py` + un `EngineInfo` en el registro. Ver [docs/MOTORES.md](docs/MOTORES.md).
- Nombres en el código en inglés; todo lo que ve el usuario en español. Ver [docs/CONVENCIONES.md](docs/CONVENCIONES.md).
- Nunca partir una fórmula, una tabla ni una figura entre dos notas.
- Solo herramientas gratuitas y que corran sin GPU.
- El proyecto es propietario ([LICENSE](LICENSE)). No agregues dependencias GPL, AGPL o no comerciales al `.exe`; anota cada dependencia nueva en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Cada decisión de fondo nueva va como registro en `docs/decisions/` (usa `plantilla.md`).
- Antes de terminar: `pytest -q` en verde y actualizar el documento de `docs/` que corresponda.
