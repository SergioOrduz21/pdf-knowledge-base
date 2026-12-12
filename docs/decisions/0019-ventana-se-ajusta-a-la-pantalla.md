# 0019. La ventana se ajusta a la pantalla y el formulario se desplaza

- **Fecha:** 2026-12-12
- **Estado:** aceptada

## Contexto
La ventana abría con un tamaño fijo de 740x880 y no dejaba achicarla por debajo de 700x800. En un portátil de 1366x768, o con Windows al 125 % o 150 %, eso es más alto que la pantalla: la ventana no cabía, casi no se podía redimensionar y los botones quedaban fuera. El formulario completo mide unos 790 píxeles de alto, así que no cabe entero en esas pantallas aunque se quite el registro.

## Decisión
- La ventana abre con el tamaño del formulario o el de la pantalla, el que sea menor (dejando espacio para la barra de tareas), y centrada.
- Si no cabe, el formulario se desplaza con una barra a la derecha y con la rueda del ratón.
- Convertir, Abrir resultado, Salir, la barra de progreso y la línea de estado quedan fijos abajo, siempre visibles.
- El registro arranca con 6 líneas y crece cuando la ventana es más alta.
- El mínimo es el ancho del formulario y 360 de alto. Se puede maximizar.

## Por qué
El formulario no cabe en pantallas pequeñas, así que lo único que funciona en todas es que se desplace. Dejar los botones fijos permite convertir sin tener que bajar.

## Alternativas descartadas
- Solo achicar el tamaño fijo: en 150 % seguiría sin caber.
- Pestañas o dividir el formulario: más clics y más código para algo que cabe con desplazamiento.
- Quitar el registro: es donde sale el detalle de los errores, y aun sin él el formulario no cabe.
