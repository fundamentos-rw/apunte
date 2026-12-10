// Plantilla Typst para la Guía de Ejercicios (Algoritmos y Programación I - FIUBA)

#let color-codigo-bg = rgb("#f5f5f5")
#let color-codigo-borde = rgb("#d4d4d8")

#set text(
  font: ("Palatino", "Libertinus Serif", "Georgia"),
  size: 10.5pt,
  lang: "es",
  region: "AR",
)
#set par(
  justify: true,
  leading: 0.6em,
  spacing: 0.8em,
)
#show raw: set text(font: ("DejaVu Sans Mono", "Menlo", "Courier New"), size: 8.6pt)
#show raw.where(block: false): box.with(
  fill: rgb("#f3f4f6"),
  inset: (x: 3pt, y: 0pt),
  outset: (y: 2.5pt),
  radius: 2pt,
)
#show raw.where(block: true): set par(justify: false, leading: 0.55em)
#show raw.where(block: true): set block(
  fill: color-codigo-bg,
  stroke: (left: 2pt + rgb("#94a3b8"), rest: 0.5pt + color-codigo-borde),
  inset: (x: 8pt, y: 6pt),
  radius: 3pt,
  width: 100%,
  breakable: true,
)

#set page(
  paper: "a4",
  margin: (x: 2.3cm, y: 2.3cm),
  footer: context {
    let p = counter(page).get().first()
    if p <= 1 { return }
    align(right, text(size: 9pt, fill: rgb("#475569"), str(p)))
  },
)

#show heading.where(level: 1): it => {
  v(0.9em)
  block(sticky: true)[
    #text(size: 14.5pt, weight: "bold", fill: rgb("#0f172a"))[#it.body]
    #v(-4pt)
    #line(length: 100%, stroke: 0.6pt + rgb("#cbd5e1"))
  ]
  v(0.3em)
}

#let kbd(label) = box(
  fill: rgb("#f1f5f9"),
  stroke: 0.6pt + rgb("#64748b"),
  inset: (x: 4pt, y: 1.5pt),
  outset: (y: 1pt),
  radius: 2.5pt,
  text(font: ("DejaVu Sans Mono", "Menlo"), size: 8.2pt, weight: "semibold", fill: rgb("#1e293b"), label),
)

#let marca-dificil = text(size: 12pt, weight: "bold", fill: rgb("#b45309"))[★ ]

#let num-circled(n) = box(
  fill: rgb("#0f172a"),
  inset: (x: 3.5pt, y: 1pt),
  outset: (y: 1pt),
  radius: 99pt,
  text(font: ("DejaVu Sans Mono", "Menlo"), size: 7.5pt, weight: "bold", fill: white, n),
)

#let caja-observacion(body) = block(
  width: 100%,
  fill: rgb("#e6e6f2"),
  stroke: (left: 3pt + rgb("#b8b8d8")),
  inset: (x: 10pt, y: 7pt),
  radius: 3pt,
  body,
)

#let bloque-nota(body) = block(
  width: 100%,
  inset: (left: 10pt, top: 4pt, bottom: 4pt),
  stroke: (left: 2pt + rgb("#94a3b8")),
  {
    text(style: "italic", weight: "semibold")[Nota. ]
    body
  },
)
