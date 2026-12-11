# pdf-knowledge-base (`pdfkb`)

Convierte libros y papers de ingeniería en PDF en notas Markdown ordenadas por capítulo, con la página de donde sale cada cosa. Las fórmulas, las tablas y las gráficas quedan aparte para revisarlas. Todo corre en tu PC, gratis y sin internet después de la primera vez.

La idea es que tus apps de cálculo (capacidad portante, estabilidad de taludes por Fellenius o Bishop, etc.) usen fórmulas que puedes verificar contra el libro, con cita: **libro · capítulo · sección · página**.

> Úsalo con libros que tengas legalmente y para tu consulta. La base guarda el texto del libro, así que no la publiques ni la compartas.

---

## Qué hace

1. **Revisa el PDF**: si tiene texto seleccionable lo lee directo; si es escaneado activa OCR solo.
2. **Convierte a Markdown** con uno de tres motores:
   | Motor | Para qué | Fórmulas | OCR | Costo |
   |---|---|---|---|---|
   | `docling` (por defecto) | libros de texto, papers | sí, a LaTeX | sí | gratis, código abierto (MIT, IBM) |
   | `marker` (opcional) | segunda opinión cuando Docling falla en algo | sí, a LaTeX | sí | gratis para uso personal; ver licencia abajo |
   | `basic` | probar en segundos, documentos de solo texto | **no** | no | gratis, sin modelos |
3. **Parte por capítulo y sección**: cada fragmento guarda libro, capítulo, sección y páginas.
4. **Separa** fórmulas (JSON + una nota para revisarlas), tablas (CSV + un Excel) y gráficas (PNG insertadas en la nota del capítulo).
5. **Busca** en todos los libros de la base, sin internet, y te da la cita.

Las notas quedan listas para **Obsidian**: cada capítulo tiene propiedades (libro, autor, edición, capítulo, páginas), el libro tiene una nota índice con enlaces `[[...]]` a sus capítulos, y las gráficas se ven dentro de la nota con `![[imagen.png]]`. Las fórmulas en `$$ ... $$` se ven bien en Obsidian.

---

## Instalación en Windows (paso a paso)

### 1. Instala Python 3.12

1. Descárgalo de <https://www.python.org/downloads/windows/> (versión 3.12).
2. En el instalador marca **"Add python.exe to PATH"** y dale *Install Now*.
3. Abre **PowerShell** y verifica:
   ```powershell
   python --version
   ```

### 2. Descarga este repo

Con Git:
```powershell
cd $HOME\Documents
git clone https://github.com/SergioOrduz21/pdf-knowledge-base.git
cd pdf-knowledge-base
```
O en GitHub: botón verde **Code → Download ZIP**, descomprímelo y abre PowerShell en esa carpeta.

### 3. Crea un entorno virtual e instala

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[docling]"
```

- Si PowerShell no deja activar el entorno, corre una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y repite.
- La instalación de Docling descarga PyTorch (versión para CPU, no necesitas tarjeta gráfica) y pesa bastante. Es una sola vez.
- **La primera conversión** descarga los modelos de Docling desde Hugging Face y los guarda en tu PC. Después funciona sin internet.

Cada vez que abras una PowerShell nueva, entra a la carpeta y activa el entorno con `.\.venv\Scripts\Activate.ps1`.

### 4. Prueba con el PDF de ejemplo

```powershell
pdfkb convert examples\apuntes_cimentaciones.pdf --title "Apuntes de geotecnia (ejemplo)" --book-id apuntes-ejemplo
pdfkb search "Fellenius dovelas"
```

Y la versión escaneada, para probar el OCR:
```powershell
pdfkb convert examples\apuntes_escaneado.pdf --title "Apuntes escaneados" --book-id apuntes-escaneado
```

---

## Uso con tus libros

### Primero, revisa el PDF
```powershell
pdfkb inspect "C:\Libros\Das - Principios de ingenieria de cimentaciones.pdf"
```
Te dice cuántas páginas tiene y si es escaneado.

### Prueba con un capítulo antes del libro completo

Un libro de 700 páginas tarda bastante en CPU. Prueba primero con un rango de páginas (páginas del PDF, como las muestra tu lector):

```powershell
pdfkb convert "C:\Libros\das-cimentaciones.pdf" `
  --title "Principios de ingeniería de cimentaciones" `
  --author "Braja M. Das" --edition 7 --year 2012 `
  --book-id das-cimentaciones-7ed `
  --pages 150-190 `
  --page-offset 18
```

- `--page-offset`: cuántas páginas del PDF van antes de la página **impresa** 1 (portada, índice, prólogo). Si la página 1 del libro es la página 19 del PDF, el offset es 18. Así las citas dicen la página del libro y no la del PDF.
- `--no-latex`: no convierte fórmulas a LaTeX. Es mucho más rápido; úsalo para libros donde no te interesan las fórmulas.
- `--batch-size 20`: procesa de a 20 páginas. Bájalo si tu PC se queda sin memoria.
- `--engine basic`: conversión en segundos, sin fórmulas. Sirve para ver si el texto sale bien.
- `--ocr on`: fuerza OCR (por ejemplo, si el texto del PDF sale con caracteres raros).

Si conviertes otra vez el mismo `--book-id`, se reemplaza.

### Buscar

```powershell
pdfkb search "capacidad de carga Terzaghi"
pdfkb search "bearing capacity factors" --book das-cimentaciones-7ed --limit 3
pdfkb search "factor de seguridad taludes" --json    # para que lo lea otra app
pdfkb list                                           # libros en la base
```

La búsqueda ignora tildes y mayúsculas. Busca en el idioma del libro.

### Rehacer sin volver a convertir

Si cambias el offset de páginas o el tamaño de los fragmentos:
```powershell
pdfkb rebuild das-cimentaciones-7ed --page-offset 18
```

---

## Qué queda en la carpeta `knowledge_base`

```
knowledge_base/
  library.json                          catálogo de libros
  books/das-cimentaciones-7ed/
    Principios de ingeniería....md      nota índice con enlaces a los capítulos (Obsidian)
    chapters/01 Capítulo 3 ....md       un archivo por capítulo, con propiedades YAML
    book.md                             el libro completo en un solo archivo
    chunks.jsonl                        fragmentos citables (para buscar y para tus apps)
    formulas.json                       cada fórmula: LaTeX, página, capítulo, sección
    formulas_revision.md                las mismas fórmulas, fáciles de revisar a ojo
    tables/t0001_p0045.csv              cada tabla en CSV
    tables/index.json                   página, capítulo y título de cada tabla
    tablas.xlsx                         todas las tablas en un Excel (una hoja cada una)
    images/das-...-fig0001-p0046.png    figuras y gráficas
    images/index.json                   título, página y capítulo de cada figura
    metadata.json                       datos del libro y de la conversión
    blocks.jsonl                        datos crudos (para `rebuild`)
```

En el Markdown, `<!-- página 45 -->` marca dónde empieza cada página del PDF. Obsidian no lo muestra, pero queda en el archivo.

### Llevarlo a Obsidian

Copia la carpeta `knowledge_base\books` dentro de tu bóveda de Obsidian (o abre `knowledge_base` como bóveda). Las imágenes se llaman distinto en cada libro, así que los enlaces `![[...]]` no se cruzan.

### Usarlo desde tus apps en Python

```python
import json

with open("knowledge_base/books/das-cimentaciones-7ed/formulas.json", encoding="utf-8") as f:
    formulas = json.load(f)

for formula in formulas:
    if formula["review_status"] == "revisada":
        print(formula["id"], formula["latex"], "p.", formula["printed_page"] or formula["page"])
```

O la búsqueda:
```python
from pathlib import Path
from pdfkb.search import load_chunks, search_chunks, format_citation

chunks = load_chunks(Path("knowledge_base"))
for score, chunk in search_chunks(chunks, "Fellenius", limit=3):
    print(format_citation(chunk))
```

---

## Revisa antes de calcular

Los modelos leen bien la mayoría de páginas, pero no son perfectos. Antes de usar una fórmula o una tabla en un cálculo:

1. Abre `formulas_revision.md` y compara cada fórmula con la página del PDF.
2. Si está bien, cambia su `review_status` a `"revisada"` en `formulas.json`. Si no, corrige el `latex`.
3. Haz lo mismo con las tablas (`tablas.xlsx` o los CSV).

Errores comunes: subíndices perdidos (`N_c` sale como `Nc`), primas de `c'` y `φ'`, fracciones partidas, tablas con celdas combinadas.

---

## Límites conocidos

- **Gráficas**: se guardan como imagen con su título y página. La herramienta no "lee" los valores de una gráfica; si necesitas un ábaco como datos, hay que digitalizarlo aparte.
- **Motor `basic`**: no lee ecuaciones (salen vacías o rotas) y solo detecta tablas con bordes. Es para pruebas rápidas.
- **Títulos de capítulo**: se detectan por el texto (`Capítulo 3`, `Chapter 3`, `3.2 ...`). Si un libro usa otro formato, avísame y se ajusta.
- **Velocidad**: en CPU, la conversión de fórmulas a LaTeX es la parte lenta. Para un libro grande, déjalo corriendo o convierte por capítulos con `--pages`.
- **Notas al pie y encabezados de página**: los encabezados repetidos se quitan; las notas al pie quedan como texto pequeño.

## Licencias

- Este proyecto: MIT.
- [Docling](https://github.com/docling-project/docling): MIT (IBM). Sin restricción de uso comercial.
- [Marker](https://github.com/datalab-to/marker): el código es GPL-3.0 y los pesos de sus modelos tienen una licencia propia que es gratis para uso personal, investigación y empresas pequeñas por debajo de un límite de ingresos. Revisa la licencia vigente en su página antes de usarlo en un trabajo pagado. Se instala aparte con `pip install -e ".[marker]"`.
- pdfplumber y pypdfium2 (motor `basic` e inspección): MIT / Apache-2.0 / BSD.

## Pruebas

```powershell
pip install -e ".[dev]"
pytest
```

Ver [`docs/RESULTADOS_PRUEBA.md`](docs/RESULTADOS_PRUEBA.md) para lo que se probó y cómo salió.
