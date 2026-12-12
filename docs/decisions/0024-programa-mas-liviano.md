# 0024. Programa más liviano: fuera lo que pdfkb nunca carga

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
El programa completo pesaba unos 1000 MB en carpeta y 405 MB en zip. Al medirlo
([peso-de-la-app.md](../peso-de-la-app.md)) salió que una parte venía con Docling y
MarkItDown pero pdfkb nunca la carga. Sergio eligió la opción 1 para la versión 0.2.0.

## Decisión
`packaging/build.py` deja fuera, en los dos programas:

1. **La DLL de video de OpenCV** (`opencv_videoio_ffmpeg*.dll`, 41 MB). Lógica: pdfkb
   abre PDF e imágenes, nunca video, y OpenCV solo carga esa DLL al abrir un video.
2. **RapidOCR y onnxruntime**. Lógica: RapidOCR es el OCR de respaldo de Docling para
   cuando EasyOCR no está. EasyOCR siempre va en el completo, así que RapidOCR nunca se
   elige. El OCR queda igual que antes.
3. **Los alfabetos de EasyOCR salvo español e inglés.** Lógica: EasyOCR solo abre el
   archivo de alfabeto de cada idioma pedido, y pdfkb pide siempre `es` y `en`
   ([decisión 0013](0013-ocr-espanol-ingles.md)).
4. **faker y polyfactory.** Lógica: Docling los usa solo para extraer datos con un modelo
   de visión y lenguaje, una función que pdfkb no llama.
5. **tree-sitter.** Lógica: docling-core lo usa para partir código fuente en trozos;
   pdfkb parte el texto con su propio `chunker.py`.
6. **pytest, pygments e iniconfig.** Lógica: son para probar el código o colorear la
   consola. pix2tex importa pygments solo dentro de una función de su consola, que pdfkb
   no usa.
7. **Dos herramientas sueltas de PyTorch** (`protoc`, `torch_shm_manager`). Lógica: una
   compila extensiones y la otra reparte memoria entre procesos; pdfkb corre en un solo
   proceso y no compila nada.
8. **magika (y con él onnxruntime) en el motor MarkItDown.** Lógica: MarkItDown usa magika
   para adivinar el tipo de archivo, pero pdfkb siempre le da un PDF. Ahora
   `markitdown_engine.py` llama directo al lector de PDF de MarkItDown, que es el mismo que
   usaba por dentro, y pone un sustituto vacío de magika si no está. La salida del ejemplo
   es idéntica byte a byte.

pluggy **sí se queda**: Docling lo carga al arrancar para sus complementos. Se comprobó
importando pdfkb, Docling y pix2tex con todo lo de arriba bloqueado.

## Por qué
Baja el programa sin quitar nada que pdfkb use: Docling, el OCR en español e inglés,
pix2tex y MarkItDown siguen igual. El CI lo prueba con el programa ya armado: un PDF
digital con Docling y con pix2tex, uno escaneado con OCR, y MarkItDown en el básico.

## Alternativas descartadas
- **Quitar el OCR**: no, el OCR es parte del programa.
- **Recortes de riesgo medio (hf_xet, kernels, partes de transformers, fuentes asiáticas,
  partes de scipy)**: quedan para después, uno por uno y con su prueba.
- **Comprimir con UPX**: los antivirus lo marcan y el programa arranca más lento.
