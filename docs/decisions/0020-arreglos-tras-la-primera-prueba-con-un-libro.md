# 0020. Arreglos tras la primera prueba con un libro real

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
La primera conversión de un libro de geotecnia en español (100 páginas, Docling, sin LaTeX) mostró varios problemas: las líneas del índice se volvieron capítulos y todo el contenido cayó en el último; Docling pasó OCR a un PDF digital porque había páginas en blanco; el texto girado de algunas tablas salió al revés letra por letra; algunas tablas juntaron filas en una celda; las ligaduras quedaron partidas ("específi ca"); las letras griegas de la fuente del libro salieron como latinas; algunas "fórmulas" eran frases o resultados; el aviso de Docling sobre celdas descartadas no decía la página; y la ventana decía "notas" y el registro "fragmentos" con números distintos.

## Decisión
- Las páginas de índice (3 o más líneas que terminan en número de página) se tratan como texto. Los títulos de capítulo se toman de ahí, y cada capítulo empieza donde aparece su primera sección real (N.1, N.2…).
- La página impresa se lee sola de los números en encabezados y pies. Las notas, tablas y fórmulas dicen las dos: "p. 57 del PDF (impresa 36)". `--page-offset` sigue sirviendo para forzarla.
- El OCR automático solo se activa si hay páginas escaneadas (sin texto y cubiertas por una imagen). Las páginas en blanco ya no cuentan.
- Se unen las ligaduras partidas y se quitan los guiones blandos del texto, títulos y nombres de archivo.
- Las celdas con letras sueltas al revés se dan vuelta; las tablas con letras sueltas, celdas con muchos números o filas con un solo valor quedan con un aviso en `tablas_revision.md`.
- El aviso de celdas descartadas dice la página del PDF y qué tabla de la página es, y queda también en `tablas_revision.md`.
- Las letras griegas no se reemplazan en el texto: `formulas_revision.md` dice en cada fórmula qué letra latina es cuál griega en esa página, leído de la fuente del PDF.
- Las fórmulas que parecen frases o resultados ("D60 = 0.41 mm") quedan con prioridad baja.
- El mensaje final dice notas, fórmulas, tablas y figuras, y aparte los fragmentos de búsqueda, explicando la diferencia.
- Se silencian los avisos de Hugging Face de la primera descarga.

## Por qué
Cada arreglo sale de un error visto en un libro real. Donde no hay forma segura de arreglar (letras griegas, tablas mal leídas), se marca para revisión en vez de adivinar, porque un dato de ingeniería cambiado sin aviso es peor que uno marcado.

## Alternativas descartadas
- Cambiar r por ρ en todo el texto de la página: rompería las palabras normales que usan la misma fuente en otras líneas.
- Mantener el OCR con páginas en blanco: hace la conversión más lenta y puede meter errores en texto que ya era bueno.
- Exigir siempre `--page-offset`: casi nadie lo sabe calcular, y los encabezados ya lo dicen.
