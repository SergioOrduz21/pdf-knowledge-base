---
title: "Apuntes de geotecnia (ejemplo)"
book: "Apuntes de geotecnia (ejemplo)"
book_id: "apuntes-ejemplo"
author: "Documento de prueba"
pdf_page_start: 1
pdf_page_end: 3
source_file: "apuntes_cimentaciones.pdf"
tags: ["pdfkb", "apuntes-ejemplo"]
---

# Apuntes de geotecnia (ejemplo)

<!-- página 1 -->

## Apuntes de geotecnia: ejemplo para pdf-knowledge-base

Documento de prueba (dominio público, CC0)

# Capítulo 1. Capacidad de carga de cimentaciones superficiales

Este documento de prueba se escribió solo para probar la herramienta. Su texto es libre (CC0) y las fórmulas son conocimiento general de mecánica de suelos.

## 1.1 Ecuación de Terzaghi

Para una zapata corrida sobre un suelo con cohesión , ángulo de fricción y peso unitario , la capacidad de carga última es:

donde es la sobrecarga al nivel de desplante, es el ancho de la zapata y , , son los factores de capacidad de carga.

## 1.2 Factores de capacidad de carga

Los factores dependen solo del ángulo de fricción. Una forma usual de calcularlos es:

La siguiente tabla resume valores calculados con esas expresiones.

φ ’ (grados) Nc Nq N γ 0 5.14 1.00 0.00 10 8.35 2.47 1.22 20 14.83 6.40 5.39 30 30.14 18.40 22.40 40 75.31 64.20 109.41

La variación de con el ángulo de fricción se ve en la siguiente gráfica.

<!-- página 2 -->

![[apuntes-ejemplo-fig0001-p0002.png]]
*Figura 1.1 Variación del factor Nq con el ángulo de fricción · p. 2*

## 1.3 Capacidad de carga admisible

La capacidad admisible se obtiene dividiendo la capacidad última entre un factor de seguridad , normalmente entre 2.5 y 3:

# Capítulo 2. Estabilidad de taludes

## 2.1 Método de las dovelas de Fellenius

El método ordinario de las dovelas divide la masa deslizante en franjas verticales. El factor de seguridad es la relación entre las fuerzas resistentes y las actuantes a lo largo de la superficie de falla circular:

donde es el peso de la dovela , es el ángulo de la base de la dovela con la horizontal y es la longitud de la base.

## 2.2 Ejemplo de tabla de dovelas

Dovela W (kN/m) α (grados) Δ L (m) 1 22.4 70 2.15 2 294.4 54 3.68 3 504.2 38 2.94 4 600.1 24 2.60 5 571.2 12 2.38

<!-- página 3 -->

## 2.3 Método de Bishop simplificado

Bishop considera las fuerzas entre dovelas en dirección horizontal. Su factor de seguridad se obtiene por iteración:

con
