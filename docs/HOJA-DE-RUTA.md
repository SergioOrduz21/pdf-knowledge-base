# Hoja de ruta

Qué falta para la versión 1.0 y qué ideas quedan para después. Las ideas a futuro no se
hacen hasta que la 1.0 esté lista.

## Siguiente lote (0.3.1): tablas

Lo que quedó pendiente de la corrida completa de Braja con la 0.3.0
([registro](pruebas/2026-12-13-braja-lote-completo.md)):

- Tabla AASHTO (Tabla 4.1), mitad de arriba: la celda de A-2-6 sale partida («35» y «máx.», «4» y «0 máx.»).
- Las 68 tablas que siguen con aviso en `tablas_revision.md`: revisar cuáles se pueden arreglar y cuáles quedan como límite conocido. En la prueba a ciegas con 6 de ellas las cifras salieron bien; lo que se pierde son símbolos de los rótulos (δ′, φ′, Σ, «× 10⁻⁵»).
- Candidato: unos 9 pasos de ejemplo que van después de «De la ecuación (N),» salen con el número N, y 35 números de ecuación salen repetidos (ver el punto 5 de abajo).

**Propuesta, sin decidir:** antes de arreglar estas tablas, probar si de verdad estorban al
buscar. La idea es vectorizar los fragmentos de `chunks.jsonl` en el PC (bge-m3 con LanceDB) y
hacer 20 a 30 preguntas cuya página se conoce. Si las respuestas salen bien con las tablas
como están, la 0.3.1 puede esperar. Sergio decide si se hace así.

## Hacia la 1.0

Propuesta de lo que debe cumplirse para llamarla 1.0. Cada punto se puede comprobar.

### El libro real, de punta a punta

1. El programa completo convierte el libro de Braja entero (no solo las páginas 1 a 100)
   sin cerrarse ni quedarse sin memoria. Se anota cuánto tardó y en qué PC.
   *Cumplido el 13 de diciembre de 2026 con la 0.3.0: 5182 s en el PC de Sergio.*
2. En `book.md` no queda ninguna cifra al revés (como "0 5 7 . 4").
3. Los capítulos que salen son los del índice del libro, ni más ni menos.
   *Cumplido con la 0.3.0: Inicio y los 19 capítulos, cada uno desde su primera página.*
4. La tabla AASHTO (Tabla 4.1) sale con sus filas bien, en las dos mitades.
   *Con la 0.3.0 la mitad de abajo sale bien; falta la celda de A-2-6 arriba (lote 0.3.1).*
5. En dos capítulos revisados a mano contra el PDF, cada ecuación numerada del libro
   aparece en `formulas.json` con su número, y ningún paso de un ejemplo sale numerado.
   *Con la 0.3.0, unos 9 pasos de ejemplo del libro completo heredan el número de la
   ecuación que citan ([registro](pruebas/2026-12-13-braja-lote-completo.md)).*
6. Las tablas con nota en `tablas_revision.md` se revisan una por una y cada nota es cierta.

### Un segundo libro

7. Se prueba con otro libro de otra editorial, y con uno escaneado, para no ajustar el
   programa solo a Braja. Lo que salga mal se arregla o se anota como límite conocido.

### El programa

8. Las dos versiones del .exe abren en un PC con Windows sin Python instalado.
9. El menú de Motor ya no se congela al cambiarlo (confirmado en tu PC).
10. Ante un problema común el programa da un mensaje claro en español y no se cierra: PDF
    protegido con contraseña, PDF dañado, disco lleno, carpeta de salida sin permiso.
11. La ventana muestra el número de versión (ya lo hace, en su título).
12. La app trae una herramienta para partir un PDF en trozos, por tamaño (por ejemplo, menos
    de 10 MB cada uno, para subirlos a Drive) o por rangos de páginas. (Pedido por Sergio el 14
    de diciembre de 2026, tras partir un estudio previo de SECOP con otra página; se hace
    después de la prueba con ese pliego.)
13. Convertir por lotes: elegir varios PDF a la vez, o una carpeta entera, y que la app los
    convierta todos seguidos con el motor elegido, sin ir uno por uno. Hoy tanto la ventana como
    `pdfkb convert` reciben un solo PDF. (Pedido por Sergio el 17 de diciembre de 2026, para
    juntar rápido la información de muchos PDF para un informe o un artículo.)

### Nombre y logo

14. La app tiene su nombre definitivo y un logo propio, y los dos se ven en la ventana, en el
    ícono del .exe y en el manual. (Pedido por Sergio el 12 de diciembre de 2026: entra en la 1.0.)

### Documentación y publicación

15. El manual (`README.md`) y `SALIDA.md` describen la 1.0 tal como es.
16. `THIRD_PARTY_NOTICES.md` revisado contra lo que de verdad va en el .exe.
17. La 1.0 se publica con la etiqueta `v1.0.0`, que arma y sube los dos zips.

## Ideas a futuro (después de la 1.0)

### Actualizador automático

- Al abrir, el programa revisa si hay una versión más nueva y **pregunta antes de
  bajarla**. Nunca actualiza solo.
- Las versiones se publicarían en un repositorio público aparte, solo con los zips. Así
  el programa no necesita ninguna clave para leerlas, y el código sigue privado.
- Más adelante, bajar solo lo que cambió en vez del zip completo (el completo pesa unos
  355 MB, casi todo librerías que no cambian entre versiones).
- Antes de hacerlo: decidir cómo se comprueba que el archivo bajado es el original (por
  ejemplo con su huella SHA-256 publicada junto a la versión) y qué pasa si la descarga se
  corta a mitad.

### Otras

- Versión en Google Colab: convertir en la nube gratis y bajar el `.md`.
- Servidor propio solo si algún día se vende la herramienta.
- Bajar más el peso del programa: ver la propuesta en [peso-de-la-app.md](peso-de-la-app.md),
  sección 6.4 (F7 a F9).
