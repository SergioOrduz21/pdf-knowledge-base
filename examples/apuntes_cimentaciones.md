---
title: "Apuntes de geotecnia: ejemplo para pdf-knowledge-base"
author: "Documento de prueba (dominio público, CC0)"
---

# Capítulo 1. Capacidad de carga de cimentaciones superficiales

Este documento de prueba se escribió solo para probar la herramienta. Su texto es libre (CC0) y las fórmulas son conocimiento general de mecánica de suelos.

## 1.1 Ecuación de Terzaghi

Para una zapata corrida sobre un suelo con cohesión $c'$, ángulo de fricción $\phi'$ y peso unitario $\gamma$, la capacidad de carga última es:

$$q_u = c' N_c + q N_q + \frac{1}{2} \gamma B N_\gamma$$

donde $q = \gamma D_f$ es la sobrecarga al nivel de desplante, $B$ es el ancho de la zapata y $N_c$, $N_q$, $N_\gamma$ son los factores de capacidad de carga.

## 1.2 Factores de capacidad de carga

Los factores dependen solo del ángulo de fricción. Una forma usual de calcularlos es:

$$N_q = \tan^2\left(45^\circ + \frac{\phi'}{2}\right) e^{\pi \tan \phi'}$$

$$N_c = (N_q - 1) \cot \phi'$$

$$N_\gamma = 2 (N_q + 1) \tan \phi'$$

La siguiente tabla resume valores calculados con esas expresiones.

| φ' (grados) | Nc    | Nq    | Nγ    |
|-------------|-------|-------|-------|
| 0           | 5.14  | 1.00  | 0.00  |
| 10          | 8.35  | 2.47  | 1.22  |
| 20          | 14.83 | 6.40  | 5.39  |
| 30          | 30.14 | 18.40 | 22.40 |
| 40          | 75.31 | 64.20 | 109.41|

La variación de $N_q$ con el ángulo de fricción se ve en la siguiente gráfica.

![Figura 1.1 Variación del factor Nq con el ángulo de fricción](figura_nq.png){width=80%}

## 1.3 Capacidad de carga admisible

La capacidad admisible se obtiene dividiendo la capacidad última entre un factor de seguridad $FS$, normalmente entre 2.5 y 3:

$$q_{adm} = \frac{q_u}{FS}$$

# Capítulo 2. Estabilidad de taludes

## 2.1 Método de las dovelas de Fellenius

El método ordinario de las dovelas divide la masa deslizante en franjas verticales. El factor de seguridad es la relación entre las fuerzas resistentes y las actuantes a lo largo de la superficie de falla circular:

$$FS = \frac{\sum \left[ c' \Delta L_n + W_n \cos \alpha_n \tan \phi' \right]}{\sum W_n \sin \alpha_n}$$

donde $W_n$ es el peso de la dovela $n$, $\alpha_n$ es el ángulo de la base de la dovela con la horizontal y $\Delta L_n$ es la longitud de la base.

## 2.2 Ejemplo de tabla de dovelas

| Dovela | W (kN/m) | α (grados) | ΔL (m) |
|--------|----------|------------|--------|
| 1      | 22.4     | 70         | 2.15   |
| 2      | 294.4    | 54         | 3.68   |
| 3      | 504.2    | 38         | 2.94   |
| 4      | 600.1    | 24         | 2.60   |
| 5      | 571.2    | 12         | 2.38   |

## 2.3 Método de Bishop simplificado

Bishop considera las fuerzas entre dovelas en dirección horizontal. Su factor de seguridad se obtiene por iteración:

$$FS = \frac{\sum \left[ c' b_n + W_n \tan \phi' \right] \frac{1}{m_{\alpha(n)}}}{\sum W_n \sin \alpha_n}$$

con

$$m_{\alpha(n)} = \cos \alpha_n + \frac{\tan \phi' \sin \alpha_n}{FS}$$
