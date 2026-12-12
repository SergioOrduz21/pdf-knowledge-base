# Peso de la app: qué se usa de cada librería y qué se puede quitar

Fecha: 12 de diciembre de 2026. Es un análisis: **todavía no se quitó nada**. Sergio
decide qué recortes entran en la versión 0.2.0, y cada recorte aceptado lleva su
decisión en [`decisions/`](decisions/README.md) con este razonamiento.

## En corto

- El `.zip` del programa completo pesa **405 MB** (dato del CI). Descomprimido, la
  carpeta pesa del orden de **1 GB**.
- Lo que más pesa son archivos nativos que se usan enteros: el motor de PyTorch
  (`torch_cpu.dll`, unos 330 MB) y OpenCV (`cv2.pyd`, 90 MB). Ahí no hay mucho que quitar
  mientras Docling use PyTorch para leer tablas y para el OCR.
- La sospecha sí se cumple en el código Python: de **transformers** se usa un 10 %, de
  **scikit-image** un 1 %, de **scipy** la mitad, y hay librerías enteras que no se usan
  nunca.
- **El OCR se queda** (EasyOCR, para PDF escaneados). Ninguna propuesta lo quita.
- Con los recortes seguros se ahorran unos **110 MB de carpeta y 55 a 60 MB del zip**.
  Sumando los de riesgo medio, el zip podría bajar a unos **280 a 300 MB**, y el
  programa básico de 65 a unos 30 MB.

---

## 1. La lógica, librería por librería

Para cada pieza: qué hace, por qué pdfkb la necesita (o no) y cómo se comprobó.
"Comprobado" quiere decir que se corrió una conversión real y se miró qué archivos cargó
el programa (`sys.modules` y las librerías nativas abiertas). "Deducido" quiere decir que
se leyó el código pero no se pudo correr esa parte aquí.

### 1.1 Leer el PDF (siempre)

| Librería | Qué hace | Por qué pdfkb la necesita | Cómo se comprobó |
|---|---|---|---|
| pypdfium2 (PDFium) | Abre el PDF, saca el texto con su posición y dibuja páginas como imagen | Revisar el PDF antes de convertir (`inspect_pdf.py`), recortar fórmulas para pix2tex (`formula_latex.py`), elegir páginas | Comprobado: se carga en todas las conversiones |
| pdfplumber + pdfminer.six | Leen palabras, tamaños de letra y tablas con bordes | El motor Básico (`basic_engine.py`) y MarkItDown por dentro | Comprobado. De pdfminer se usa el lector (0,6 MB); sus tablas de fuentes chinas, japonesas y coreanas (8 MB) no |
| openpyxl | Escribe archivos `.xlsx` | `tablas.xlsx` (`store.py`) | Comprobado |

### 1.2 Docling: el motor completo

| Pieza | Qué hace | Por qué pdfkb la necesita | Cómo se comprobó |
|---|---|---|---|
| docling, docling-core | Organizan todo: reciben el PDF, llaman a los modelos y devuelven párrafos, títulos, tablas, fórmulas y figuras | Es el motor por defecto (`docling_engine.py`) | Comprobado: se usa el 75 % del código |
| docling-parse | Lee el texto del PDF con su posición (es su propio lector, no PDFium) | Docling lo usa en cada página | Comprobado. Trae 18 MB de tablas para fuentes chinas, japonesas y coreanas que un libro en español no usa |
| Modelo de diseño (layout heron) | Mira cada página como imagen y marca qué es párrafo, título, tabla, fórmula o figura | Es lo que separa capítulos, tablas y fórmulas | Deducido: el código se cargó con pesos de prueba, porque aquí no se pueden bajar los modelos |
| Modelo de tablas (TableFormer) | Encuentra filas y columnas dentro de cada tabla | pdfkb siempre pide tablas | Deducido: solo se comprobó que importa OpenCV y PyTorch |
| transformers | Librería de Hugging Face con unos 460 tipos de modelo | Docling la usa para el modelo de diseño (un tipo, RT-DETR) y para su modelo de fórmulas (otro tipo) | Comprobado: se cargan 5,7 de 55 MB. Hoy entra entera porque el empaquetado la pide así (`--collect-all`) |
| PyTorch (torch) | Corre los modelos de IA en el procesador | Lo necesitan el modelo de diseño, el de tablas, EasyOCR y pix2tex | Comprobado: `import torch` carga casi todo; lo pesado es una sola DLL que se usa entera. En Windows ya es la versión solo para procesador (sin tarjeta gráfica) |
| OpenCV (cv2) | Procesa imágenes | El modelo de tablas, EasyOCR y pix2tex | Comprobado: `cv2.pyd` se carga entero. Su DLL de video (41 MB) no se usa nunca |
| scipy | Matemáticas científicas | EasyOCR y una parte del OCR de Docling usan `scipy.ndimage` y otras piezas | Comprobado: se carga la mitad. Estadística, señales, interpolación y lectura de archivos (12 MB) no |
| pandas | Tablas de datos | docling-core lo importa al arrancar y MarkItDown también | Comprobado: se usa casi todo salvo sus pruebas |
| sympy | Matemáticas simbólicas | No la usa pdfkb ni Docling: la importa PyTorch al arrancar | Comprobado: se carga un tercio; va comprimida, pesa poco en el programa |
| faker, polyfactory | Generan datos falsos para pruebas | **No se necesitan.** Entran porque el empaquetado pide "todo Docling", y una parte de Docling que no usamos (extracción con modelos de visión) los importa | Comprobado: 0 % cargado |
| tree-sitter (y sus lenguajes) | Analiza código fuente | **No se necesita.** Sirve para partir código en trozos; pdfkb parte el texto con su propio código | Comprobado: 0 % cargado |
| hf_xet | Acelera descargas grandes de Hugging Face | Opcional: sin ella, las descargas usan HTTP normal | Comprobado: no se cargó |
| kernels | Núcleos de cálculo para tarjetas gráficas | transformers 5 la exige al arrancar, aunque en procesador no la use | Comprobado: se carga |

### 1.3 OCR (se queda)

| Pieza | Qué hace | Por qué pdfkb la necesita | Cómo se comprobó |
|---|---|---|---|
| EasyOCR | Lee texto de páginas escaneadas | PDF escaneados o con páginas sin texto | Comprobado con una lectura real. Usa 2 de sus 104 archivos de idiomas (español e inglés); los otros 102 ocupan 15 MB |
| scikit-image | Procesamiento de imágenes | EasyOCR lo importa al arrancar, pero solo usa la función de abrir un archivo, que Docling no llama | Comprobado: 0,3 de 30 MB |
| RapidOCR | **Otro** motor de OCR, de respaldo | pdfkb lo usa solo si EasyOCR no está instalado. En el programa completo EasyOCR siempre está, así que nunca se usa | Comprobado: 0 % cargado. Quitarlo no quita el OCR |

### 1.4 Fórmulas a LaTeX

| Pieza | Qué hace | Por qué pdfkb la necesita | Cómo se comprobó |
|---|---|---|---|
| pix2tex, timm, x-transformers, albumentations | Leen la imagen de una fórmula y escriben su LaTeX | La opción "Pasar fórmulas a LaTeX" ([decisión 0022](decisions/0022-formulas-con-pix2tex.md)) | Comprobado con fórmulas reales. Son pequeñas (unos 5 MB en total) |

### 1.5 MarkItDown (motor rápido)

| Pieza | Qué hace | Por qué pdfkb la necesita | Cómo se comprobó |
|---|---|---|---|
| markitdown | Convierte muchos tipos de archivo a Markdown | Motor "MarkItDown"; pdfkb solo usa su parte de PDF, que por dentro es pdfminer | Comprobado |
| magika + onnxruntime | Adivinan el tipo de un archivo con un modelito de IA | MarkItDown los crea siempre al arrancar, aunque pdfkb ya sabe que el archivo es PDF | Comprobado: es lo único que usa onnxruntime (37 MB cargados). En el programa básico, la mitad del peso está ahí solo por esto |

### 1.6 Herramientas de desarrollo que se cuelan

pytest y pygments vienen del extra `dev`, que el CI instala en el mismo Python con el que
arma el programa. El programa no los usa. Hoy solo se evita copiar sus licencias, no los
archivos.

---

## 2. Cuánto pesa cada parte

### 2.1 Dentro del programa completo (Windows, carpeta)

Estimado con los tamaños reales de los paquetes para Windows y una construcción de
prueba en Linux. El total coincide con el zip de 405 MB que da el CI.

| Parte | MB aprox. |
|---|---:|
| PyTorch (DLL 333, código 53, comprimido 23) | ~410 |
| OpenCV (130 de imagen + 41 de video) | ~132 |
| transformers | ~81 |
| scipy (con su librería de álgebra) | ~60 |
| onnxruntime (para magika) | ~46 |
| docling-parse | ~40 |
| RapidOCR | ~32 |
| numpy | ~30 |
| pandas, sympy | ~25 |
| EasyOCR | ~16 |
| pillow, lxml, cryptography, pdfminer, pypdfium2 | ~52 |
| faker, tree-sitter, hf_xet, kernels, tokenizers | ~45 |
| Python, Tcl/Tk y lo demás | ~40 |
| **Total** | **~1000 a 1100** |

### 2.2 Modelos que se descargan la primera vez (no van en el programa)

| Modelo | Cuándo | MB | Dato |
|---|---|---:|---|
| Diseño de página (layout heron) | Siempre con Docling | ~170 | Público, sin verificar aquí |
| Tablas (TableFormer) | Siempre con Docling | ~200 el preciso + ~140 el rápido | Público, sin verificar. Docling baja los dos aunque pdfkb solo usa el preciso |
| EasyOCR (detector + lector latino) | Solo con OCR | 83 + 15 | Medido |
| pix2tex | Solo LaTeX con pix2tex | 102 + 19 | Medido |
| Fórmulas de Docling (CodeFormula) | Solo LaTeX con Docling | del orden de 500 a 1000 | Público, sin verificar |

---

## 3. Propuesta de recortes, del más seguro al más riesgoso

Cada recorte se prueba con el paso del CI que ya convierte el PDF de ejemplo con Docling,
con OCR y con pix2tex desde el programa armado. MB de carpeta, y entre paréntesis lo que
baja el zip.

### 3.1 Seguros

| # | Recorte | Ahorro | Qué se rompería |
|---|---|---:|---|
| S1 | Quitar la DLL de video de OpenCV | 41 (≈18) | Nada: nadie lee video |
| S2 | Quitar RapidOCR, el OCR de respaldo | 32 (≈28) | Nada mientras EasyOCR esté. El OCR sigue igual |
| S3 | EasyOCR solo con español e inglés | 15 (≈5) | Leer escaneados en otros idiomas, que hoy pdfkb tampoco permite elegir |
| S4 | Quitar faker y polyfactory | 11 (≈3) | Nada: son de una parte de Docling que no se usa |
| S5 | Quitar tree-sitter | 7 (≈3) | Nada: pdfkb parte el texto con su propio código |
| S6 | No meter pytest ni pygments | 3 (≈1) | Nada dentro del programa |
| S7 | Quitar dos herramientas sueltas de PyTorch (`protoc.exe`, `torch_shm_manager`) | 3 (≈1) | Nada: son para compilar y para memoria compartida entre procesos |
| | **Total seguro** | **~112 (≈55 a 60)** | |

### 3.2 Riesgo bajo o medio

| # | Recorte | Ahorro | Qué se rompería |
|---|---|---:|---|
| M1 | Quitar hf_xet | 12 (≈4) | La primera descarga de modelos puede ir algo más lenta |
| M2 | Quitar kernels | 7 (≈3) | transformers podría quejarse al arrancar; hay que probarlo |
| M3 | Meter solo las partes de transformers que se usan, no la librería entera | 70 (≈20) | Si falta una pieza, el modelo de diseño o las fórmulas con Docling fallan al correr. El CI prueba el diseño y pix2tex, no las fórmulas con Docling |
| M4 | Que el motor MarkItDown llame directo a su lector de PDF, sin magika ni onnxruntime | 50 en el completo; **90 a 100 en el básico** | Hay que cambiar `markitdown_engine.py`. El resultado debería ser el mismo, porque por dentro ya usa pdfminer |
| M5 | Quitar las tablas de fuentes chinas, japonesas y coreanas | 26 (≈7) | PDF con esas fuentes perderían texto. En libros de ingeniería en español es muy raro |
| M6 | Quitar las partes de scipy que no se cargaron (estadística, señales, interpolación, archivos) | 12 (≈4) | Algo que el modelo de tablas usa por dentro podría pedirlas; aquí no se pudo correr completo |

### 3.3 No recomendados

- **Quitar el código fuente de PyTorch (53 MB)**: PyTorch lo lee mientras corre en algunos casos; se rompe fácil.
- **Quitar PyTorch**: no se puede mientras Docling use PyTorch para tablas y OCR.
- **Comprimir las DLL con UPX**: los antivirus lo marcan como sospechoso y el programa arranca más lento.
- **Cambiar PyTorch con tarjeta gráfica por PyTorch para procesador**: ya es la versión para procesador.

### 3.4 Fuera del programa: la primera descarga

Docling baja los dos modelos de tablas aunque pdfkb solo use el preciso. pdfkb podría bajar
solo ese y ahorrar unos 140 MB en la primera vez (deducido, sin verificar).

### 3.5 Propuesta

> **Aplicado en la 0.2.0:** S1 a S7 y M4 ([decisión 0024](decisions/0024-programa-mas-liviano.md)).
> Al probarlo salió que pluggy no se puede quitar (Docling lo carga al arrancar), así que
> S6 queda en pytest, pygments e iniconfig. El peso real se mide en el CI, en el paso
> "Medir qué pesa cada parte".

1. Para la versión 0.2.0: los siete seguros (S1 a S7) y M4, que es el que más baja el
   programa básico.
2. Después, si la 0.2.0 funciona bien en tu PC: M1, M2 y M3, uno por uno, con su prueba.
3. M5 y M6 solo si hace falta bajar más.

---

## 4. Cómo se midió

- **Tamaños**: del registro de cada paquete instalado, y de los paquetes para Windows con
  Python 3.12 bajados de PyPI y leídos sin instalarlos.
- **Qué se usa**: se corrieron conversiones reales con el motor Básico, MarkItDown, el OCR
  de EasyOCR y pix2tex, y al final se miró qué archivos había cargado el programa. Para
  Docling se cargó su código y el modelo de diseño con pesos de prueba, porque aquí no se
  pueden bajar sus modelos de Hugging Face.
- **El programa armado**: se armaron las dos versiones con `packaging/build.py` en Linux y
  se listó qué quedó dentro.
- **Para confirmarlo en Windows**: [`packaging/modules_report.py`](../packaging/modules_report.py)
  envuelve una conversión y anota qué archivos cargó, con su tamaño, y también mide la
  carpeta del programa armado. Se puede correr en el CI, donde Docling sí baja sus modelos:

  ```powershell
  python packaging/modules_report.py informe.json -m pdfkb -- --kb salida convert examples/apuntes_cimentaciones.pdf
  python packaging/modules_report.py --folder dist/completo/pdfkb/_internal carpetas.json
  ```

## 5. Lo que falta confirmar

- Una conversión completa con Docling midiendo qué carga el modelo de tablas por dentro.
- Los tamaños de los modelos de Hugging Face.
- La composición exacta de la carpeta de Windows (se estimó; el total sí cuadra con el zip).
