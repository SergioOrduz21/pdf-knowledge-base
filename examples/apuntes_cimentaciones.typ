#set page(paper: "us-letter", margin: 2.5cm, numbering: "1")
#set text(lang: "es", size: 11pt)
#set par(justify: true)
#show figure.caption: it => it.body
#set figure(numbering: none)
#set table(stroke: (x, y) => if y == 0 { (bottom: 0.7pt) } else { none })
#align(center)[#text(size: 16pt, weight: "bold")[Apuntes de geotecnia: ejemplo para pdf-knowledge-base] \
Documento de prueba (dominio público, CC0)]

= Capítulo 1. Capacidad de carga de cimentaciones superficiales
Este documento de prueba se escribió solo para probar la herramienta. Su
texto es libre (CC0) y las fórmulas son conocimiento general de mecánica
de suelos.

== 1.1 Ecuación de Terzaghi
Para una zapata corrida sobre un suelo con cohesión $c prime$, ángulo de
fricción $phi.alt prime$ y peso unitario $gamma$, la capacidad de carga
última es:

$ q_u eq c prime N_c plus q N_q plus 1 / 2 gamma B N_gamma $

donde $q eq gamma D_f$ es la sobrecarga al nivel de desplante, $B$ es el
ancho de la zapata y $N_c$, $N_q$, $N_gamma$ son los factores de
capacidad de carga.

== 1.2 Factores de capacidad de carga
Los factores dependen solo del ángulo de fricción. Una forma usual de
calcularlos es:

$ N_q eq tan^2 lr((45 degree plus frac(phi.alt prime, 2))) e^(pi tan phi.alt prime) $

$ N_c eq lr((N_q minus 1)) cot phi.alt prime $

$ N_gamma eq 2 lr((N_q plus 1)) tan phi.alt prime $

La siguiente tabla resume valores calculados con esas expresiones.

#align(center)[#table(
  columns: 4,
  align: (col, row) => (auto,auto,auto,auto,).at(col),
  inset: 6pt,
  [φ’ (grados)], [Nc], [Nq], [Nγ],
  [0],
  [5.14],
  [1.00],
  [0.00],
  [10],
  [8.35],
  [2.47],
  [1.22],
  [20],
  [14.83],
  [6.40],
  [5.39],
  [30],
  [30.14],
  [18.40],
  [22.40],
  [40],
  [75.31],
  [64.20],
  [109.41],
)
]

La variación de $N_q$ con el ángulo de fricción se ve en la siguiente
gráfica.

#figure([#image("figura_nq.png", width: 80%)],
  caption: [
    Figura 1.1 Variación del factor Nq con el ángulo de fricción
  ]
)

== 1.3 Capacidad de carga admisible
La capacidad admisible se obtiene dividiendo la capacidad última entre
un factor de seguridad $F S$, normalmente entre 2.5 y 3:

$ q_(a d m) eq frac(q_u, F S) $

= Capítulo 2. Estabilidad de taludes
== 2.1 Método de las dovelas de Fellenius
El método ordinario de las dovelas divide la masa deslizante en franjas
verticales. El factor de seguridad es la relación entre las fuerzas
resistentes y las actuantes a lo largo de la superficie de falla
circular:

$ F S eq frac(sum lr([c prime Delta L_n plus W_n cos alpha_n tan phi.alt prime]), sum W_n sin alpha_n) $

donde $W_n$ es el peso de la dovela $n$, $alpha_n$ es el ángulo de la
base de la dovela con la horizontal y $Delta L_n$ es la longitud de la
base.

== 2.2 Ejemplo de tabla de dovelas
#align(center)[#table(
  columns: 4,
  align: (col, row) => (auto,auto,auto,auto,).at(col),
  inset: 6pt,
  [Dovela], [W (kN/m)], [α (grados)], [ΔL (m)],
  [1],
  [22.4],
  [70],
  [2.15],
  [2],
  [294.4],
  [54],
  [3.68],
  [3],
  [504.2],
  [38],
  [2.94],
  [4],
  [600.1],
  [24],
  [2.60],
  [5],
  [571.2],
  [12],
  [2.38],
)
]

== 2.3 Método de Bishop simplificado
Bishop considera las fuerzas entre dovelas en dirección horizontal. Su
factor de seguridad se obtiene por iteración:

$ F S eq frac(sum lr([c prime b_n plus W_n tan phi.alt prime]) 1 / m_(alpha lr((n))), sum W_n sin alpha_n) $

con

$ m_(alpha lr((n))) eq cos alpha_n plus frac(tan phi.alt prime sin alpha_n, F S) $
