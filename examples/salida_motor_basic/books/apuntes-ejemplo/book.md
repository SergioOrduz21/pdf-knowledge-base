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

Para una zapata corrida sobre un suelo con cohesión 𝑐′ , ángulo de fricción 𝜙′ y peso unitario 𝛾 , la capacidad de carga última es: 1 𝑞 = 𝑐′𝑁 +𝑞𝑁 + 𝛾𝐵𝑁 𝑢 𝑐 𝑞 2 𝛾 donde 𝑞 = 𝛾𝐷 es la sobrecarga al nivel de desplante, 𝐵 es el ancho de la zapata y 𝑁 , 𝑁 , 𝑁 son los 𝑓 𝑐 𝑞 𝛾 factores de capacidad de carga.

## 1.2 Factores de capacidad de carga

Los factores dependen solo del ángulo de fricción. Una forma usual de calcularlos es:

𝜙′ 𝑁 = tan 2 (45°+ )𝑒 𝜋tan𝜙′ 𝑞 2

𝑁 = (𝑁 −1)cot𝜙′ 𝑐 𝑞

𝑁 = 2(𝑁 +1)tan𝜙′ 𝛾 𝑞

La siguiente tabla resume valores calculados con esas expresiones.

φ’ (grados) Nc Nq Nγ 0 5.14 1.00 0.00 10 8.35 2.47 1.22 20 14.83 6.40 5.39 30 30.14 18.40 22.40 40 75.31 64.20 109.41

La variación de 𝑁 con el ángulo de fricción se ve en la siguiente gráfica. 𝑞

<!-- página 2 -->

![[apuntes-ejemplo-fig0001-p0002.png]]
*Figura 1.1 Variación del factor Nq con el ángulo de fricción · p. 2*

## 1.3 Capacidad de carga admisible

La capacidad admisible se obtiene dividiendo la capacidad última entre un factor de seguridad 𝐹𝑆 , normalmente entre 2.5 y 3: 𝑞 𝑞 = 𝑢 𝑎𝑑𝑚 𝐹𝑆

# Capítulo 2. Estabilidad de taludes

## 2.1 Método de las dovelas de Fellenius

El método ordinario de las dovelas divide la masa deslizante en franjas verticales. El factor de seguridad es la relación entre las fuerzas resistentes y las actuantes a lo largo de la superficie de falla circular: ∑[𝑐′Δ𝐿 +𝑊 cos𝛼 tan𝜙′] 𝐹𝑆 = 𝑛 𝑛 𝑛 ∑𝑊 sin𝛼 𝑛 𝑛

donde 𝑊 es el peso de la dovela 𝑛 , 𝛼 es el ángulo de la base de la dovela con la horizontal y Δ𝐿 es la 𝑛 𝑛 𝑛 longitud de la base.

## 2.2 Ejemplo de tabla de dovelas

Dovela W (kN/m) α (grados) ΔL (m) 1 22.4 70 2.15 2 294.4 54 3.68 3 504.2 38 2.94 4 600.1 24 2.60 5 571.2 12 2.38

<!-- página 3 -->

## 2.3 Método de Bishop simplificado

Bishop considera las fuerzas entre dovelas en dirección horizontal. Su factor de seguridad se obtiene por iteración: ∑[𝑐′𝑏 +𝑊 tan𝜙′] 1 𝑛 𝑛 𝑚 𝐹𝑆 = 𝛼(𝑛) ∑𝑊 sin𝛼 𝑛 𝑛

con tan𝜙′sin𝛼 𝑚 = cos𝛼 + 𝑛 𝛼(𝑛) 𝑛 𝐹𝑆
