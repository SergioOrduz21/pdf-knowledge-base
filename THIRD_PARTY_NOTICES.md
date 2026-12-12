# Licencias de terceros

Este proyecto es propietario (ver [LICENSE](LICENSE)). Usa bibliotecas y modelos de otros autores, cada uno con su propia licencia. Esta página dice cuáles permiten **vender o distribuir el programa con el código cerrado** y cuáles no.

> Esto es una revisión técnica, **no es asesoría legal**. Antes de vender el programa, conviene que un abogado revise esta lista. Las licencias cambian: la fecha de esta revisión es diciembre de 2026.

## Resumen

- Con los motores **Docling**, **MarkItDown** y **Básico**, todo lo que va dentro del `.exe` tiene licencias permisivas (MIT, Apache-2.0, BSD) o con condiciones fáciles de cumplir (MPL-2.0, LGPL). Sí se puede distribuir cerrado si se incluyen los avisos de licencia. `packaging/build.py` ya copia `LICENSE`, este archivo y la carpeta `licencias/` junto al `.exe`.
- **Marker bloquea** vender cerrado: su código es GPL-3.0 y sus modelos tienen límite de ingresos. Por eso es opcional, no va en el `.exe` y `build.py` lo excluye a propósito.
- **PyMuPDF no se usa** (es AGPL-3.0, obligaría a abrir el código). Para leer PDFs se usa pypdfium2, que es Apache-2.0/BSD. `build.py` también lo excluye.

## Detalle

| Componente | Licencia | ¿Sirve para vender cerrado? | Qué hay que hacer |
|---|---|---|---|
| Python | PSF | Sí | Incluir el aviso (va en `licencias/`) |
| Tkinter / Tcl/Tk (la ventana) | Licencia Tcl (estilo BSD) | Sí | Ninguna especial |
| pypdfium2 + PDFium | Apache-2.0 / BSD-3-Clause | Sí | Incluir avisos |
| pdfplumber, pdfminer.six, openpyxl | MIT | Sí | Incluir avisos |
| Docling, docling-core, docling-parse, docling-ibm-models | MIT | Sí | Incluir avisos |
| MarkItDown | MIT | Sí | Incluir avisos |
| PyTorch, torchvision | BSD-3-Clause (y otras permisivas) | Sí | Incluir avisos |
| transformers, huggingface_hub, accelerate, safetensors, tokenizers | Apache-2.0 | Sí | Incluir avisos |
| numpy, scipy, pandas, scikit-image, shapely, lxml | BSD | Sí | Incluir avisos |
| opencv-python-headless, EasyOCR | Apache-2.0 | Sí | Incluir avisos |
| pluggy (lo usa Docling para sus complementos) | MIT | Sí | Incluir aviso |
| certifi, tqdm | MPL-2.0 | Sí | Si se modifican esos archivos, publicar esos cambios. Sin cambios, solo el aviso |
| python-bidi (lo trae EasyOCR) | LGPL-3.0 | Sí, con condiciones | Va como archivo aparte (el `.exe` es carpeta, no un solo archivo), así el usuario puede cambiarlo. Incluir el texto LGPL y decir dónde está su código |
| PyInstaller (arma el `.exe`) | GPL-2.0 con excepción | Sí | La excepción permite distribuir el programa armado con cualquier licencia |
| Librerías NVIDIA CUDA | Propietarias de NVIDIA | No aplica | Solo se instalan en Linux con GPU. El `.exe` de Windows usa PyTorch para CPU y no las trae |
| pix2tex (fórmulas a LaTeX) | MIT | Sí | Incluir aviso |
| x-transformers, einops, munch, entmax, albumentations, albucore, qudida | MIT | Sí | Incluir avisos |
| timm, stringzilla, simsimd | Apache-2.0 | Sí | Incluir avisos |
| **Marker / surya** | Código GPL-3.0; pesos con licencia propia y límite de ingresos | **No** | Mantenerlo fuera del `.exe`. Para venderlo con Marker haría falta una licencia comercial de Datalab |
| **PyMuPDF** | AGPL-3.0 | **No** | No usarlo. Ya se usa pypdfium2 en su lugar |

## Lo que ya no va en el programa

Desde la versión 0.2.0 el programa no trae magika, onnxruntime, RapidOCR, faker, polyfactory, tree-sitter, pytest ni pygments ([decisión 0024](docs/decisions/0024-programa-mas-liviano.md)). Sus licencias eran permisivas; ya no hace falta incluir sus avisos.

## Modelos que Docling descarga

El `.exe` no trae los modelos de IA: Docling los descarga de Hugging Face la primera vez, en el PC de quien lo usa. Según sus fichas públicas, los modelos de diseño de página y tablas (docling-models, docling-layout-heron) y el de fórmulas (CodeFormula) tienen licencias permisivas (CDLA-Permissive-2.0 o Apache-2.0). **No pude abrir esas fichas desde aquí para confirmarlo**, así que hay que revisarlas antes de vender, sobre todo si algún día se meten los modelos dentro del programa.

## Pesos de pix2tex

Tampoco van dentro del `.exe`. La primera vez que se pasan fórmulas a LaTeX con pix2tex, el programa descarga dos archivos (unos 120 MB) de la versión v0.0.1 del repositorio de pix2tex en GitHub, revisa que su huella SHA-256 sea la esperada y los guarda en `%LOCALAPPDATA%\pdfkb\modelos\pix2tex`. El repositorio es MIT y no encontré una licencia aparte para los pesos, así que se entiende que van con la misma. **No pude abrir la página de la versión desde aquí para confirmarlo**: revisarlo antes de vender.

## Cómo revisar de nuevo

Con el entorno del proyecto activo:

```powershell
pip install pip-licenses
pip-licenses --from=mixed --order=license
```

Si aparece algo con GPL, AGPL, LGPL, "Non-commercial" o una licencia propia, revísalo y agrégalo aquí antes de publicar una versión.
