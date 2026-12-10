// Plantilla y estilos Typst para el Apunte de Algoritmos y Programación I (FIUBA)
// Respeta fielmente la estética tipográfica y pedagógica del apunte original en LaTeX.

#let color-celeste = rgb("#e6e6f2")
#let color-celeste-borde = rgb("#b8b8d8")
#let color-verde = rgb("#d9ffd9")
#let color-verde-borde = rgb("#4a8f4a")
#let color-amarillo = rgb("#ffffbf")
#let color-amarillo-borde = rgb("#c9a800")
#let color-codigo-bg = rgb("#f5f5f5")
#let color-codigo-borde = rgb("#d4d4d8")

// Tipografía y espaciado general
#set text(
  font: ("Palatino", "Libertinus Serif", "Georgia"),
  size: 10.5pt,
  lang: "es",
  region: "AR",
)
#set par(
  justify: true,
  leading: 0.62em,
  spacing: 0.85em,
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

#show heading: set text(hyphenate: false)

// Encabezados y numeración de páginas
#set page(
  paper: "a4",
  margin: (x: 2.3cm, y: 2.4cm),
  header: context {
    let page-num = counter(page).get().first()
    if page-num <= 2 { return }
    let headings = query(heading.where(level: 1).before(here()))
    let current-chap = if headings.len() > 0 { headings.last().body } else { [] }
    let sub-headings = query(heading.where(level: 2).before(here()))
    let current-sec = if sub-headings.len() > 0 { sub-headings.last().body } else { [] }
    set text(size: 8.5pt, fill: rgb("#475569"))
    if calc.odd(page-num) {
      grid(
        columns: (1fr, auto),
        align: (right, right),
        gutter: 1em,
        emph(current-sec),
        strong(str(page-num)),
      )
    } else {
      grid(
        columns: (auto, 1fr),
        align: (left, left),
        gutter: 1em,
        strong(str(page-num)),
        current-chap,
      )
    }
    v(-6pt)
    line(length: 100%, stroke: 0.4pt + rgb("#94a3b8"))
  },
  footer: none,
)

#show heading.where(level: 2): it => {
  v(0.7em)
  block(sticky: true)[
    #text(size: 13pt, weight: "bold", fill: rgb("#0f172a"))[#it]
  ]
  v(0.2em)
}

#show heading.where(level: 3): it => {
  v(0.5em)
  block(sticky: true)[
    #text(size: 11pt, weight: "bold", fill: rgb("#1e293b"))[#it]
  ]
  v(0.15em)
}

// Tablas limpias
#set table(
  stroke: 0.5pt + rgb("#94a3b8"),
  inset: (x: 6pt, y: 4.5pt),
)
#show table.cell.where(y: 0): strong

// Enlaces discretos
#show link: it => {
  if type(it.dest) == str {
    text(fill: rgb("#1d4ed8"), it)
  } else {
    it
  }
}

// --- Macros inline ---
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

// --- Cajas pedagógicas ---
#let caja-observacion(body) = block(
  width: 100%,
  fill: color-celeste,
  stroke: (left: 3pt + color-celeste-borde, rest: none),
  inset: (x: 10pt, y: 8pt),
  radius: 3pt,
  breakable: false,
  {
    set text(size: 9.5pt)
    body
  },
)

#let caja-sabias-que(body) = block(
  width: 100%,
  fill: color-verde,
  stroke: 0.8pt + rgb("#1e293b"),
  inset: 0pt,
  radius: 3pt,
  breakable: true,
  {
    block(
      width: 100%,
      inset: (x: 10pt, y: 6pt),
      stroke: (bottom: 0.5pt + color-verde-borde),
      sticky: true,
      grid(
        columns: (auto, 1fr),
        align: horizon,
        gutter: 6pt,
        image("graficos/lamparita.svg", height: 15pt),
        text(size: 10pt, weight: "bold")[Sabías que…],
      ),
    )
    block(
      width: 100%,
      inset: (x: 10pt, y: 8pt),
      {
        set text(size: 9.5pt)
        body
      },
    )
  },
)

#let caja-atencion(body) = block(
  width: 100%,
  fill: color-amarillo,
  stroke: 0.8pt + rgb("#1e293b"),
  inset: 0pt,
  radius: 3pt,
  breakable: false,
  {
    block(
      width: 100%,
      inset: (x: 10pt, y: 6pt),
      stroke: (bottom: 0.5pt + color-amarillo-borde),
      sticky: true,
      grid(
        columns: (auto, 1fr),
        align: horizon,
        gutter: 6pt,
        image("graficos/atencion.svg", height: 13pt),
        text(size: 10pt, weight: "bold")[Atención],
      ),
    )
    block(
      width: 100%,
      inset: (x: 10pt, y: 8pt),
      {
        set text(size: 9.5pt)
        body
      },
    )
  },
)

#let caja-referencia-python(body) = block(
  width: 100%,
  fill: color-verde,
  stroke: (top: 1pt + rgb("#1e293b"), bottom: 1pt + rgb("#1e293b")),
  inset: 0pt,
  breakable: true,
  {
    block(
      width: 100%,
      inset: (x: 10pt, y: 6pt),
      stroke: (bottom: 0.8pt + rgb("#1e293b")),
      sticky: true,
      grid(
        columns: (1fr, auto),
        align: horizon,
        text(size: 10.5pt, weight: "bold")[Referencia Python],
        image("graficos/logo-python.svg", height: 15pt),
      ),
    )
    block(
      width: 100%,
      inset: (x: 10pt, y: 8pt),
      {
        set text(size: 9.5pt)
        body
      },
    )
  },
)

#let bloque-sintaxis(titulo, body) = block(
  width: 100%,
  inset: (top: 6pt, bottom: 4pt),
  breakable: true,
  {
    block(
      width: 100%,
      inset: (bottom: 3pt),
      stroke: (bottom: 0.4pt + color-verde-borde),
      sticky: true,
      text(size: 9.8pt, weight: "bold", fill: rgb("#14532d"), titulo),
    )
    v(2pt)
    body
  },
)

#let bloque-solucion(titulo: "Solución", body) = block(
  width: 100%,
  inset: (left: 10pt, top: 4pt, bottom: 4pt),
  stroke: (left: 2pt + rgb("#64748b")),
  breakable: true,
  {
    text(style: "italic", weight: "semibold")[#titulo. ]
    body
  },
)

#let bloque-nota(body) = block(
  width: 100%,
  inset: (left: 10pt, top: 4pt, bottom: 4pt),
  stroke: (left: 2pt + rgb("#94a3b8")),
  breakable: true,
  {
    text(style: "italic", weight: "semibold")[Nota. ]
    body
  },
)
