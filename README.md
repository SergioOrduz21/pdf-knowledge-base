# pdf-knowledge-base (`pdfkb`)

Convierte libros y papers de ingeniería en PDF en notas Markdown cortas, una por sección y ordenadas por capítulo, con la página de donde sale cada cosa. Las fórmulas, las tablas y las gráficas quedan aparte para revisarlas. Todo corre en tu PC, gratis y sin internet después de la primera vez.

La idea es que tus apps de cálculo (capacidad portante, estabilidad de taludes por Fellenius o Bishop, etc.) usen fórmulas que puedes verificar contra el libro, con cita: **libro · capítulo · sección · página**.

> Úsalo con libros que tengas legalmente y para tu consulta. La base guarda el texto del libro, así que no la publiques ni la compartas.

**Versión actual: 0.4.0** (sin publicar todavía). Trae el motor Escaneados para pliegos y contratos escaneados; con la 0.3.0 el libro completo de Braja Das (658 páginas) tardó unos 86 minutos en el PC de Sergio. Qué cambió en cada versión: [`docs/CAMBIOS.md`](docs/CAMBIOS.md). Qué falta para la 1.0: [`docs/HOJA-DE-RUTA.md`](docs/HOJA-DE-RUTA.md). El programa es solo para Windows; desde el código también corre en Linux.

---

## Qué hace

1. **Revisa el PDF**: si tiene texto seleccionable lo lee directo; si es escaneado activa OCR solo.
2. **Convierte a Markdown** con uno de cinco motores:
   | Motor | Para qué | Fórmulas | OCR | Costo |
   |---|---|---|---|---|
   | `docling` (por defecto) | libros de texto, papers | sí, a LaTeX | sí | gratis, código abierto (MIT, IBM) |
   | `ocr` | PDF escaneados de texto y tablas: pliegos, contratos, estudios previos | **no** | sí | gratis (EasyOCR, Apache-2.0) |
   | `marker` (opcional) | segunda opinión cuando Docling falla en algo | sí, a LaTeX | sí | gratis para uso personal; ver licencia abajo |
   | `markitdown` | PDFs simples de solo texto (MarkItDown, de Microsoft) | **no** | no | gratis, código abierto (MIT) |
   | `basic` | probar en segundos, documentos de solo texto | **no** | no | gratis, sin modelos |
3. **Parte por capítulo y sección**: una nota por sección, y si una sección es muy larga la parte en 2, 3 o más partes (ver [Tamaño de las notas](#tamaño-de-las-notas)). Cada nota y cada fragmento guarda libro, capítulo, sección y páginas.
4. **Separa** fórmulas (JSON + una nota para revisarlas), tablas (CSV + un Excel) y gráficas (PNG insertadas en la nota de su sección).
5. **Busca** en todos los libros de la base, sin internet, y te da la cita.

Las notas quedan listas para **Obsidian**: cada nota tiene propiedades (libro, autor, edición, capítulo, sección, páginas) y enlaces a la nota anterior y la siguiente, el libro tiene una nota índice con enlaces `[[...]]` a sus capítulos y secciones, y las gráficas se ven dentro de la nota con `![[imagen.png]]`. Las fórmulas en `$$ ... $$` se ven bien en Obsidian.

---

## Dos formas de usarlo

| | Opción A: programa listo | Opción B: desde el código en VS Code |
|---|---|---|
| Necesitas instalar Python | No | Sí |
| Cómo se abre | Doble clic en `pdfkb.exe` | `python -m pdfkb.gui` o la terminal |
| Ideal para | Usarlo sin complicarte | Modificar el código o usar la terminal |

---

## Opción A: programa para Windows (sin instalar nada)

Es **portable**: no hay instalador. Se descomprime un `.zip` y se abre `pdfkb.exe`. No toca el registro de Windows ni pide permisos de administrador; para quitarlo, borras la carpeta. Se dejó así a propósito (ver [docs/decisions](docs/decisions/README.md)).

1. Entra al repo en GitHub y abre **Releases** (columna derecha) → **Programa para Windows**.
   Si todavía no aparece, en la pestaña **Actions** abre *Construir programa Windows* y dale **Run workflow**; tarda entre 20 y 40 minutos.
2. Descarga uno de los dos `.zip`:
   - **`pdfkb-completo-windows.zip`** (unos 355 MB): trae los motores Docling, MarkItDown y Básico. Docling lee fórmulas, tablas, figuras y libros escaneados (OCR). **Es el que sirve para libros de ingeniería.** Pesa más porque trae PyTorch, y la primera vez descarga los modelos de Docling (necesita internet una sola vez).
   - **`pdfkb-basico-windows.zip`** (unos 49 MB): solo MarkItDown y Básico. Rápido y sin descargas, pero **no lee fórmulas ni escaneados**. Sirve para PDFs de solo texto (apuntes, normas) o para probar.
3. Clic derecho en el `.zip` → **Extraer todo...** → elige una carpeta, por ejemplo `Documentos\pdfkb-programa`.
4. Entra a la carpeta `pdfkb` y abre **`pdfkb.exe`**. No muevas el `.exe` fuera de su carpeta: necesita la carpeta `_internal` que está al lado.
5. Si Windows muestra **"Windows protegió su PC"**, es porque el programa no está firmado (firmarlo cuesta). Dale **Más información → Ejecutar de todas formas**.
6. **La primera conversión con Docling necesita internet**: descarga los modelos (varios cientos de MB) y los guarda en tu PC. Las siguientes funcionan sin internet.

Si algo falla, el detalle queda en el recuadro *Registro* de la ventana y en `Documentos\pdfkb\registro.txt`.

---

## Opción B: desde el código en VS Code

### 1. Instala Python 3.12 y Git

1. Python: <https://www.python.org/downloads/windows/> (versión 3.12). En el instalador marca **"Add python.exe to PATH"**.
2. Git: <https://git-scm.com/download/win> (deja las opciones por defecto).
3. En VS Code instala la extensión **Python** (de Microsoft).

### 2. Abre el proyecto

En VS Code: **Ctrl+Shift+P** → escribe `Git: Clone` → pega `https://github.com/SergioOrduz21/pdf-knowledge-base.git` → elige carpeta → **Abrir**.

(Sin Git: en GitHub, botón verde **Code → Download ZIP**, descomprime y en VS Code **Archivo → Abrir carpeta**.)

### 3. Crea el entorno e instala

Abre la terminal de VS Code (**Ctrl+ñ** o **Terminal → Nueva terminal**) y pega, una línea a la vez:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[docling,formulas,markitdown]"
```

- `py -3.12` crea el entorno con Python 3.12 aunque tengas otras versiones instaladas. Es la versión con la que se prueba el programa.
- Si sale un error de "ejecución de scripts deshabilitada", corre `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, responde `S` y repite la segunda línea.
- Cuando el entorno está activo, la terminal muestra `(.venv)` al inicio.
- Si VS Code pregunta qué intérprete usar, elige el que dice `.venv`.
- La instalación descarga PyTorch para CPU (no necesitas tarjeta gráfica). Pesa bastante; es una sola vez.

### 4. Abre la ventana

```powershell
python -m pdfkb.gui
```

**Lo más fácil:** doble clic en `abrir.bat`, en la carpeta del proyecto. Trae los últimos cambios de GitHub, reinstala si cambiaron las dependencias y abre la ventana. No hace falta activar nada.

Sin el `.bat`, desde una terminal en la carpeta del proyecto:

```powershell
.venv\Scripts\python.exe -m pdfkb.gui
```

### 5. (Opcional) Prueba con los PDFs de ejemplo desde la terminal

```powershell
pdfkb convert examples\apuntes_cimentaciones.pdf --title "Apuntes de geotecnia (ejemplo)" --book-id apuntes-ejemplo
pdfkb convert examples\apuntes_escaneado.pdf --title "Apuntes escaneados" --book-id apuntes-escaneado
pdfkb search "Fellenius dovelas"
```

---

## Cómo se usa la ventana

1. **Archivo PDF**: *Buscar...* y elige el libro. Debajo aparece cuántas páginas tiene y si es escaneado.
2. **Datos del libro**: título, autor, edición y año. Salen en cada nota y en las citas. El identificador se llena solo.
3. **Opciones**:
   - **Motor**: *Docling* para libros con fórmulas o escaneados; *Escaneados* para pliegos, contratos y otros escaneados de texto y tablas; *MarkItDown* para PDFs simples de solo texto; *Básico* para probar rápido. Solo aparecen los que están instalados.
   - **Páginas desde/hasta**: para probar con un capítulo antes del libro completo. Vacío = todo.
   - **Páginas antes de la página 1 impresa**: si la página 1 del libro es la 19 del PDF, escribe 18. Así las citas dicen la página del libro.
   - **Máximo de líneas por nota .md**: 500 por defecto. Ponle 700 si prefieres notas más largas, o 300 si las quieres más cortas (mínimo 50).
   - **Pasar fórmulas a LaTeX**: viene apagado. Sin marcarlo, las fórmulas igual se detectan y quedan con su página en `formulas_revision.md`. Al marcarlo eliges quién las lee:
     - **con pix2tex** (por defecto): cerca de 1 s por fórmula. La primera vez descarga unos 120 MB.
     - **con Docling**: más lento, de segundos a minutos por fórmula (ver [Velocidad](#velocidad)). Úsalo para una fórmula que pix2tex lea mal.
   - **Solo ecuaciones numeradas**: viene marcado. Pasa a LaTeX solo las ecuaciones con número impreso, como (3.4), y deja los pasos de los ejemplos, que repiten esas mismas ecuaciones.
4. **Carpeta de la base**: dónde se guarda todo. Por defecto `Documentos\pdfkb\knowledge_base`.
5. **Convertir**. Al terminar, **Abrir resultado** abre la carpeta del libro.

---

## Libros escaneados

No necesitas otra herramienta. Al elegir el PDF, el programa revisa si tiene texto:

- **Con texto**: lo lee directo.
- **Escaneado**: activa OCR solo, en español e inglés (EasyOCR, gratis). La ventana lo avisa.
- **Mixto** (texto con algunas páginas escaneadas): hace OCR solo en esas páginas.

Con OCR la conversión es más lenta, puede haber letras mal leídas y **las fórmulas salen menos exactas**, así que revísalas siempre contra el PDF. Mientras mejor sea el escaneo (300 dpi, derecho, sin sombras), mejor sale.

---

## Uso desde la terminal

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

- `--page-offset`: cuántas páginas del PDF van antes de la página **impresa** 1 (portada, índice, prólogo). Normalmente no hace falta: el programa lo lee de los números de página de encabezados y pies, y las citas dicen las dos páginas, "p. 57 del PDF (impresa 36)". Úsalo solo si lo detecta mal. Si la página 1 del libro es la página 19 del PDF, el offset es 18.
- `--max-lines 700`: máximo de líneas por nota .md (por defecto 500). Ver [Tamaño de las notas](#tamaño-de-las-notas).
- `--latex`: pasa las fórmulas a LaTeX. Por defecto las lee pix2tex (cerca de 1 s por fórmula) y solo las ecuaciones numeradas.
- `--formula-reader docling`: las lee el modelo de Docling en vez de pix2tex (mucho más lento).
- `--all-formulas`: pasa también las fórmulas sin número, como los pasos de los ejemplos.
- `--batch-size 20`: procesa de a 20 páginas. Bájalo si tu PC se queda sin memoria.
- `--engine ocr`: para PDF escaneados de texto y tablas (pliegos, contratos). EasyOCR lee y pdfkb arma párrafos, tablas y casillas con X; quita encabezados repetidos y revisa cifras contra su valor en letras. Sin fórmulas ni figuras.
- `--engine markitdown`: MarkItDown, para PDFs simples de solo texto. Sin fórmulas ni OCR.
- `--engine basic`: conversión en segundos, sin fórmulas. Sirve para ver si el texto sale bien.
- `pdfkb engines`: muestra los motores y si están instalados.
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

Si cambias el offset de páginas, el tamaño de las notas o el de los fragmentos, no hace falta convertir el PDF otra vez:
```powershell
pdfkb rebuild das-cimentaciones-7ed --page-offset 18
pdfkb rebuild das-cimentaciones-7ed --max-lines 300
```
Tarda segundos porque usa lo que ya se sacó del PDF.

---

## Qué queda en la carpeta `knowledge_base`

```
knowledge_base/
  library.json                          catálogo de libros
  books/das-cimentaciones-7ed/
    Principios de ingeniería....md      nota índice con enlaces a capítulos y secciones (Obsidian)
    chapters/01 Capítulo 3 .../         una carpeta por capítulo:
      01.00 Capítulo 3 ....md             nota del capítulo: su introducción y la lista de secciones
      01.01 3.1 Introducción.md           una nota por sección, con propiedades YAML
      01.02 3.2 Teoría de Terzaghi (parte 1 de 2).md   una sección larga queda en partes
      01.02 3.2 Teoría de Terzaghi (parte 2 de 2).md
    book.md                             el libro completo en un solo archivo
    chunks.jsonl                        fragmentos citables (para buscar y para tus apps)
    formulas.json                       cada fórmula: LaTeX, página, capítulo, sección
    formulas_revision.md                las mismas fórmulas, fáciles de revisar a ojo
    tablas_revision.md                  las tablas, primero las que tienen aviso (celdas perdidas, texto girado)
    tables/t0001_p0045.csv              cada tabla en CSV
    tables/index.json                   página, capítulo y título de cada tabla
    tablas.xlsx                         todas las tablas en un Excel (una hoja cada una)
    images/das-...-fig0001-p0046.png    figuras y gráficas
    images/index.json                   título, página y capítulo de cada figura
    metadata.json                       datos del libro y de la conversión
    blocks.jsonl                        datos crudos (para `rebuild`)
```

**Notas y fragmentos no son lo mismo.** Las notas son los .md de `chapters/`, para leer en Obsidian. Los fragmentos son pedazos más cortos en `chunks.jsonl`, para buscar y citar. Por eso al terminar el programa da dos números distintos.

En el Markdown, `<!-- página 45 -->` marca dónde empieza cada página del PDF. Obsidian no lo muestra, pero queda en el archivo.

### Tamaño de las notas

Ningún archivo .md queda del tamaño de un capítulo entero:

- Cada **sección** (por ejemplo `3.2 ...`) va en su propia nota. Lo que hay entre el título del capítulo y su primera sección va en la nota del capítulo, junto con la lista de sus secciones.
- Si una sección pasa del máximo de líneas (500 por defecto), se parte en partes del mismo tamaño más o menos: `(parte 1 de 3)`, `(parte 2 de 3)`, `(parte 3 de 3)`.
- El corte se hace primero entre subsecciones (`3.2.1`, `3.2.2`) y, si no alcanza, entre párrafos. **Nunca parte una fórmula, una tabla ni una figura**, y un título siempre queda con el texto que le sigue. Una frase que termina en `:` queda con la fórmula que presenta.
- Cada parte tiene las mismas propiedades (libro, capítulo, sección, páginas) más `part` y `parts`, y arriba y abajo tiene enlaces a la parte anterior, la siguiente y su capítulo.
- Las líneas que cuentan son las del archivo .md, contando las líneas en blanco (un párrafo entero es una línea del archivo). Las propiedades y los enlaces de arriba y abajo no cuentan.
- Una tabla o una fórmula que sola pase del máximo queda entera en su nota, aunque esa nota pase el límite.

El máximo lo cambias en la ventana (**Máximo de líneas por nota .md**) o en la terminal con `--max-lines`. Para cambiarlo en un libro ya convertido usa `pdfkb rebuild <libro> --max-lines 700`.

### Llevarlo a Obsidian

Copia la carpeta `knowledge_base\books` dentro de tu bóveda de Obsidian (o abre `knowledge_base` como bóveda). Los enlaces llevan el identificador del libro delante (`[[das-cimentaciones-7ed/chapters/...]]`), así que dos libros con secciones del mismo nombre no se confunden. Las imágenes se llaman distinto en cada libro, así que los enlaces `![[...]]` no se cruzan.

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

1. Abre `formulas_revision.md` y compara cada fórmula con la página del PDF. Empieza por las que dicen **«Revisar»**: son las que pix2tex leyó y no coinciden con el texto del PDF (sobra o falta alguna letra o número). Debajo de su LaTeX, en los capítulos y en esta hoja, va el texto tal cual del PDF: trae bien las letras y los números pero no los signos ni las rayas de fracción. Juntando los dos, una persona o una IA casi siempre entiende la fórmula.
2. Si está bien, cambia su `review_status` a `"revisada"` en `formulas.json`. Si no, corrige el `latex`.
3. Haz lo mismo con las tablas (`tablas.xlsx` o los CSV).

Errores comunes: subíndices perdidos (`N_c` sale como `Nc`), primas de `c'` y `φ'`, fracciones partidas, tablas con celdas combinadas.

---

## Límites conocidos

- **Gráficas**: se guardan como imagen con su título y página. La herramienta no "lee" los valores de una gráfica; si necesitas un ábaco como datos, hay que digitalizarlo aparte.
- **Motor `basic`**: no lee ecuaciones (salen vacías o rotas) y solo detecta tablas con bordes. Es para pruebas rápidas.
- **Títulos de capítulo**: se detectan por el texto (`Capítulo 3`, `Chapter 3`, `3.2 ...`). Si un libro usa otro formato, avísame y se ajusta.
- **Programa .exe**: no está firmado, así que Windows lo advierte la primera vez. El completo pesa mucho porque lleva PyTorch.
- **Velocidad**: pasar fórmulas a LaTeX con el modelo de Docling es lo lento; con pix2tex es cerca de 1 s por fórmula (ver [Velocidad](#velocidad)).
- **Notas al pie y encabezados de página**: los encabezados repetidos se quitan; las notas al pie quedan como texto pequeño.
- **Tablas con aviso**: en el libro de Braja, 68 de 186 tablas siguen marcadas para revisar en `tablas_revision.md`. En una muestra de 6 de ellas las cifras salieron bien, pero a veces se pierden símbolos de los rótulos (δ′, φ′, Σ, «× 10⁻⁵») o una celda combinada sale partida, como la de A-2-6 en la tabla AASHTO. Van en el lote 0.3.1.
- **Pasos de ejemplo con número**: un paso que va justo después de «De la ecuación (N),» puede salir con el número N, como si fuera la ecuación. En Braja pasa unas 9 veces.
- **Programa para Linux**: no hay `.exe` para Linux; ahí se usa desde el código (Opción B, creando el entorno con `python3.12 -m venv .venv` y activándolo con `source .venv/bin/activate`).

## Velocidad

Medido con el PDF de ejemplo (3 páginas, 8 ecuaciones, 2 tablas) en el computador gratis de GitHub (4 núcleos, sin tarjeta gráfica). Tu PC puede ir más rápido o más lento.

| Qué | Tiempo | Aproximado |
|---|---|---|
| MarkItDown | 7 s para 3 páginas | segundos por libro corto |
| Docling **sin** LaTeX (lo normal) | 35 s para 3 páginas, contando la carga de los modelos | unos 6 s por página: un libro de 400 páginas, del orden de 40 minutos |
| Docling escaneado (OCR), sin LaTeX | 87 s para 3 páginas | unos 30 s por página |
| Escaneados (`--engine ocr`) | 454 s para un estudio previo de SECOP de 22 páginas (computador de 4 núcleos en la nube) | unos 21 s por página |
| Escaneados (`--engine ocr`), el mismo estudio previo en el PC de Sergio | 732 s para 22 páginas | unos 33 s por página |
| Docling **con** fórmulas a LaTeX con su propio modelo | 1517 s (unos 25 minutos) para las 3 páginas; 39 s para la página 3 sola | de 20 segundos a 4 minutos **por fórmula**, según lo complicada que sea |
| Fórmulas a LaTeX con **pix2tex** | 41 ecuaciones del libro de Braja Das en unos 33 s (sin contar Docling) | cerca de 1 s **por fórmula** |
| Libro completo de Braja Das con la 0.3.0, Docling y pix2tex (solo ecuaciones numeradas), en el PC de Sergio | 5182 s (unos 86 minutos) para 658 páginas | unos 8 s por página |

Con el modelo de Docling, unas 600 fórmulas tardarían de 3 horas a más de un día; con pix2tex, unos 10 minutos más que la conversión sin LaTeX. De las 41 ecuaciones medidas con pix2tex, 33 salieron bien y las otras 8 quedaron marcadas «Revisar» ([decisión 0022](docs/decisions/0022-formulas-con-pix2tex.md)).

## Licencias

- **Este proyecto**: propietario, todos los derechos reservados, a nombre de Sergio Alejandro Orduz (ver [`LICENSE`](LICENSE)). Nadie puede copiarlo, distribuirlo ni venderlo sin permiso escrito. Se puede abrir más adelante si se decide.
- **Bibliotecas de terceros**: cada una tiene su licencia. La lista completa, y cuáles permiten vender el programa cerrado, está en [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). En corto: Docling, MarkItDown, pdfplumber, pypdfium2 y PyTorch sí lo permiten; **Marker no** (GPL-3.0 y modelos con límite de ingresos), por eso es opcional y no va en el `.exe`.
- El `.zip` del programa trae `LICENSE`, `THIRD_PARTY_NOTICES.md` y la carpeta `licencias/` con el texto de cada biblioteca incluida.
- Esto no es asesoría legal: antes de vender, conviene que lo revise un abogado.

## Construir el programa tú mismo

En el entorno de la Opción B:
```powershell
pip install -e ".[docling,formulas,markitdown,build]"
python packaging\build.py completo     # o: basico
```
Queda en `dist\completo\pdfkb\pdfkb.exe`. En GitHub lo hace solo el flujo *Construir programa Windows* (Actions), gratis dentro de los minutos mensuales de GitHub.

## Pruebas

```powershell
pip install -e ".[dev]"
pytest
```

Ver [`docs/RESULTADOS_PRUEBA.md`](docs/RESULTADOS_PRUEBA.md) para lo que se probó y cómo salió, y [`docs/errores-y-soluciones.md`](docs/errores-y-soluciones.md) para los errores que han salido y cómo se resolvieron.

Cada vez que se prueba un lote con un libro real, `python -m pdfkb.revision` compara la salida con el PDF original y deja en [`docs/pruebas/`](docs/pruebas/README.md) los errores por tipo: nuevos, siguen y arreglados. Ahí también están las pruebas a ciegas de fórmulas y tablas.

## Para desarrolladores (o una IA) que quieran meterle mano

Si estás aprendiendo y quieres leer el código por partes, empieza por [`docs/guia-de-lectura.md`](docs/guia-de-lectura.md): sigue el clic en «Convertir» hasta el `book.md`, explica qué hace cada archivo y trae ejercicios para practicar.

Empieza por [`docs/INDEX.md`](docs/INDEX.md): es un índice que dice qué archivo hace qué, sin tener que leer todo. Ahí están la arquitectura, las convenciones de nombres, cómo agregar un motor y la frontera entre la ventana y la lógica.

La ventana está hecha con **Tkinter** y solo llama a `pdfkb.api`. Si algún día quieres otra ventana (otra librería o una página web), se cambia solo la parte gráfica; la lógica queda igual.
