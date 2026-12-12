// Small PDF for tests: two numbered equations and one worked-example step without number.
// Rebuild with: python -c "import typst; typst.compile('ecuaciones.typ', output='ecuaciones.pdf')"
#set page(width: 14cm, height: 9cm, margin: 1cm)
#set text(font: "New Computer Modern", size: 11pt, lang: "es")
#set math.equation(numbering: n => "(3." + str(n) + ")")
Relación de vacíos:
$ e = V_v / V_s $
Porosidad:
$ n = e / (1 + e) $
Ejemplo:
#math.equation(numbering: none, block: true, $ e = 0.52 / 0.48 = 1.08 $)
