#!/usr/bin/env python3
"""
Genera todos los diagramas vectoriales SVG del apunte de Algoritmos y Programación I (FIUBA),
reemplazando los gráficos TikZ, pgfplots y overlays tikzmark del original en LaTeX.

Los SVGs generados son autocontenidos y se renderizan idénticos tanto en Quarto HTML como en Typst PDF.
"""

from pathlib import Path
from xml.sax.saxutils import escape

OUT_DIR = Path("graficos/diagramas")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MONO = "'DejaVu Sans Mono', 'SF Mono', Menlo, Consolas, monospace"
SERIF = "Palatino, 'URW Palladio L', 'TeX Gyre Pagella', Georgia, serif"
SANS = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

ARROW_DEFS = """
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#1e293b"/>
    </marker>
    <marker id="arrow-muted" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#475569"/>
    </marker>
    <marker id="arrow-accent" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#1d4ed8"/>
    </marker>
  </defs>
"""


def svg_wrap(width: float, height: float, body: str, extra_defs: str = "") -> str:
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}">\n'
        f'  <rect width="100%" height="100%" fill="#ffffff" rx="4"/>\n'
        f'{ARROW_DEFS}{extra_defs}\n'
        f'{body}\n'
        f'</svg>\n'
    )


def save(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"  [OK] {path}")


# ---------------------------------------------------------------------------
# 1. BMP 4x4 checkerboard (Unidad 11)
# ---------------------------------------------------------------------------
def gen_bmp():
    colors = [
        ["#0000ff", "#f91111", "#0000ff", "#f91111"],
        ["#f91111", "#0000ff", "#f91111", "#0000ff"],
        ["#0000ff", "#f91111", "#0000ff", "#f91111"],
        ["#f91111", "#0000ff", "#f91111", "#0000ff"],
    ]
    cell = 20
    rects = []
    for r, row in enumerate(colors):
        for c, col in enumerate(row):
            rects.append(
                f'  <rect x="{c * cell}" y="{r * cell}" width="{cell}" height="{cell}" fill="{col}"/>'
            )
    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="80" height="80">\n'
        + "\n".join(rects)
        + '\n  <rect x="0.5" y="0.5" width="79" height="79" fill="none" stroke="#334155" stroke-width="1"/>\n'
        "</svg>\n"
    )
    save(Path("graficos/bmp.svg"), svg)


# ---------------------------------------------------------------------------
# 2. Gráfico de barras de encuestas (Prólogo)
# ---------------------------------------------------------------------------
def gen_prologo_encuestas():
    w, h = 560, 290
    ml, mr, mt, mb = 64, 24, 34, 62
    pw, ph = w - ml - mr, h - mt - mb
    cats = ["Muy bueno", "Bueno", "Regular", "Malo", "Muy malo"]
    s1 = [295, 110, 8, 0, 0]
    s2 = [293, 81, 12, 0, 1]
    ymax = 340

    def y_of(v):
        return mt + ph - (v / ymax) * ph

    parts = []
    # Grid lines & Y ticks
    for tick in [0, 50, 100, 150, 200, 250, 300]:
        y = y_of(tick)
        if tick > 0:
            parts.append(
                f'  <line x1="{ml}" y1="{y:.1f}" x2="{ml + pw}" y2="{y:.1f}" '
                f'stroke="#e2e8f0" stroke-width="1" stroke-dasharray="3,3"/>'
            )
        if tick % 100 == 0:
            parts.append(
                f'  <line x1="{ml - 5}" y1="{y:.1f}" x2="{ml}" y2="{y:.1f}" stroke="#64748b" stroke-width="1"/>'
            )
            parts.append(
                f'  <text x="{ml - 9}" y="{y + 4:.1f}" text-anchor="end" '
                f'font-family="{SERIF}" font-size="11" fill="#334155">{tick}</text>'
            )

    # Axes
    parts.append(
        f'  <line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt + ph}" stroke="#64748b" stroke-width="1.2"/>'
    )
    parts.append(
        f'  <line x1="{ml}" y1="{mt + ph}" x2="{ml + pw}" y2="{mt + ph}" stroke="#64748b" stroke-width="1.2"/>'
    )
    # Y label
    parts.append(
        f'  <text x="18" y="{mt + ph / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {mt + ph / 2:.1f})" '
        f'font-family="{SERIF}" font-size="12" fill="#1e293b">Cantidad de respuestas</text>'
    )

    # Bars
    group_w = pw / len(cats)
    bar_w = 24
    gap = 4
    for i, cat in enumerate(cats):
        cx = ml + (i + 0.5) * group_w
        # Bar 1
        h1 = (s1[i] / ymax) * ph
        y1 = mt + ph - h1
        parts.append(
            f'  <rect x="{cx - bar_w - gap / 2:.1f}" y="{y1:.1f}" width="{bar_w}" '
            f'height="{max(h1, 0):.1f}" fill="#1e293b" stroke="#0f172a" stroke-width="0.8"/>'
        )
        # Bar 2
        h2 = (s2[i] / ymax) * ph
        y2 = mt + ph - h2
        parts.append(
            f'  <rect x="{cx + gap / 2:.1f}" y="{y2:.1f}" width="{bar_w}" '
            f'height="{max(h2, 0):.1f}" fill="#cbd5e1" stroke="#334155" stroke-width="0.8"/>'
        )
        # X tick & label
        parts.append(
            f'  <line x1="{cx:.1f}" y1="{mt + ph}" x2="{cx:.1f}" y2="{mt + ph + 5}" stroke="#64748b" stroke-width="1"/>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{mt + ph + 16}" text-anchor="end" '
            f'transform="rotate(-25 {cx:.1f} {mt + ph + 16})" '
            f'font-family="{SERIF}" font-size="11.5" fill="#1e293b">{cat}</text>'
        )

    # Legend
    lx, ly = 195, 22
    parts.append(
        f'  <rect x="{lx}" y="{ly}" width="14" height="10" fill="#1e293b" stroke="#0f172a" stroke-width="0.8"/>'
    )
    parts.append(
        f'  <text x="{lx + 20}" y="{ly + 9}" font-family="{SERIF}" font-size="11.5" fill="#1e293b">'
        f'¿Qué te pareció el curso en general?</text>'
    )
    parts.append(
        f'  <rect x="{lx}" y="{ly + 19}" width="14" height="10" fill="#cbd5e1" stroke="#334155" stroke-width="0.8"/>'
    )
    parts.append(
        f'  <text x="{lx + 20}" y="{ly + 28}" font-family="{SERIF}" font-size="11.5" fill="#1e293b">'
        f'¿Qué opinás del apunte provisto por la cátedra?</text>'
    )

    save(OUT_DIR / "prologo_encuestas.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 3. Caja negra de función (Unidades 1 y 3)
# ---------------------------------------------------------------------------
def gen_funcion():
    w, h = 480, 110
    parts = [
        # Three input arrows
        '  <line x1="25" y1="33" x2="173" y2="33" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>',
        '  <line x1="25" y1="55" x2="173" y2="55" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>',
        '  <line x1="25" y1="77" x2="173" y2="77" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>',
        f'  <text x="98" y="24" text-anchor="middle" font-family="{SERIF}" font-size="13.5" fill="#1e293b">parámetros</text>',
        # Box
        '  <rect x="175" y="20" width="135" height="70" rx="4" fill="#f8fafc" stroke="#1e293b" stroke-width="1.6"/>',
        f'  <text x="242.5" y="60" text-anchor="middle" font-family="{SERIF}" font-size="15" font-weight="600" fill="#0f172a">función</text>',
        # Output arrow
        '  <line x1="310" y1="55" x2="452" y2="55" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>',
        f'  <text x="382" y="45" text-anchor="middle" font-family="{SERIF}" font-size="13.5" fill="#1e293b">resultado</text>',
    ]
    save(OUT_DIR / "funcion.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 4. Diagramas de flujo (Unidades 4 y 5)
# ---------------------------------------------------------------------------
def diamond(cx, cy, rx, ry, label):
    pts = f"{cx},{cy - ry} {cx + rx},{cy} {cx},{cy + ry} {cx - rx},{cy}"
    return (
        f'  <polygon points="{pts}" fill="#f8fafc" stroke="#1e293b" stroke-width="1.5"/>\n'
        f'  <text x="{cx}" y="{cy + 4.5}" text-anchor="middle" font-family="{MONO}" '
        f'font-size="12.5" fill="#0f172a">{escape(label)}</text>'
    )


def box(x, y, w, h, label):
    return (
        f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="#f8fafc" stroke="#1e293b" stroke-width="1.5"/>\n'
        f'  <text x="{x + w / 2}" y="{y + h / 2 + 4.5}" text-anchor="middle" font-family="{MONO}" '
        f'font-size="12.5" fill="#0f172a">{escape(label)}</text>'
    )


def gen_flujo_if():
    w, h = 520, 145
    parts = [
        # Start circle
        '  <circle cx="30" cy="48" r="9" fill="#ffffff" stroke="#1e293b" stroke-width="1.6"/>',
        # Arrow start -> diamond
        '  <line x1="39" y1="48" x2="82" y2="48" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        diamond(155, 48, 70, 32, "<expresión>"),
        # True arrow
        '  <line x1="225" y1="48" x2="306" y2="48" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="262" y="40" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#15803d">True</text>',
        box(308, 30, 108, 36, "<cuerpo>"),
        # Body -> End
        '  <line x1="416" y1="48" x2="473" y2="48" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        # False path
        '  <polyline points="155,80 155,120 484,120 484,59" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="164" y="106" font-family="{MONO}" font-size="12" fill="#b91c1c">False</text>',
        # End circle
        '  <circle cx="484" cy="48" r="9" fill="#1e293b" stroke="#1e293b" stroke-width="1.6"/>',
    ]
    save(OUT_DIR / "flujo_if.svg", svg_wrap(w, h, "\n".join(parts)))


def gen_flujo_if_else():
    w, h = 520, 165
    parts = [
        '  <circle cx="30" cy="48" r="9" fill="#ffffff" stroke="#1e293b" stroke-width="1.6"/>',
        '  <line x1="39" y1="48" x2="82" y2="48" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        diamond(155, 48, 70, 32, "<expresión>"),
        # True -> cuerpo1
        '  <line x1="225" y1="48" x2="304" y2="48" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="262" y="40" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#15803d">True</text>',
        box(306, 30, 112, 36, "<cuerpo1>"),
        '  <line x1="418" y1="48" x2="473" y2="48" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        # False -> cuerpo2
        '  <polyline points="155,80 155,124 304,124" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="164" y="108" font-family="{MONO}" font-size="12" fill="#b91c1c">False</text>',
        box(306, 106, 112, 36, "<cuerpo2>"),
        '  <polyline points="418,124 484,124 484,59" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        # End circle
        '  <circle cx="484" cy="48" r="9" fill="#1e293b" stroke="#1e293b" stroke-width="1.6"/>',
    ]
    save(OUT_DIR / "flujo_if_else.svg", svg_wrap(w, h, "\n".join(parts)))


def gen_flujo_if_elif_else():
    w, h = 540, 235
    parts = [
        '  <circle cx="30" cy="46" r="9" fill="#ffffff" stroke="#1e293b" stroke-width="1.6"/>',
        '  <line x1="39" y1="46" x2="86" y2="46" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        diamond(142, 46, 54, 28, "x > 0"),
        # True 1
        '  <line x1="196" y1="46" x2="278" y2="46" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="234" y="38" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#15803d">True</text>',
        box(280, 28, 152, 36, "Número positivo"),
        '  <line x1="432" y1="46" x2="493" y2="46" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        # False 1 -> exp2
        '  <line x1="142" y1="74" x2="142" y2="104" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="150" y="94" font-family="{MONO}" font-size="12" fill="#b91c1c">False</text>',
        diamond(142, 134, 54, 28, "x == 0"),
        # True 2
        '  <line x1="196" y1="134" x2="278" y2="134" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="234" y="126" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#15803d">True</text>',
        box(280, 116, 152, 36, "Igual a 0"),
        '  <polyline points="432,134 504,134 504,57" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        # False 2 -> else
        '  <polyline points="142,162 142,198 278,198" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="150" y="185" font-family="{MONO}" font-size="12" fill="#b91c1c">False</text>',
        box(280, 180, 152, 36, "Número negativo"),
        '  <polyline points="432,198 504,198 504,57" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        # End circle
        '  <circle cx="504" cy="46" r="9" fill="#1e293b" stroke="#1e293b" stroke-width="1.6"/>',
    ]
    save(OUT_DIR / "flujo_if_elif_else.svg", svg_wrap(w, h, "\n".join(parts)))


def gen_flujo_while():
    w, h = 420, 175
    parts = [
        '  <circle cx="32" cy="52" r="9" fill="#ffffff" stroke="#1e293b" stroke-width="1.6"/>',
        '  <line x1="41" y1="52" x2="122" y2="52" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        diamond(195, 52, 70, 32, "<expresión>"),
        # False -> end
        '  <line x1="265" y1="52" x2="358" y2="52" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="310" y="44" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#b91c1c">False</text>',
        '  <circle cx="370" cy="52" r="9" fill="#1e293b" stroke="#1e293b" stroke-width="1.6"/>',
        # True -> cuerpo
        '  <line x1="195" y1="84" x2="195" y2="118" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
        f'  <text x="204" y="106" font-family="{MONO}" font-size="12" fill="#15803d">True</text>',
        box(141, 120, 108, 36, "<cuerpo>"),
        # Loop back arrow to before diamond
        '  <polyline points="141,138 78,138 78,52" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>',
    ]
    save(OUT_DIR / "flujo_while.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 5. Control de flujo break / continue / return (Unidad 5 - reemplazo tikzmark)
# ---------------------------------------------------------------------------
def gen_control_flow_code(filename, lines, bold_idx, arrow_from_line, arrow_to_line, arrow_x_from, arrow_x_to, curve_dx=58):
    lh = 22
    pad_y = 18
    w = 340
    h = pad_y * 2 + len(lines) * lh + 6
    parts = [
        f'  <rect x="6" y="6" width="{w - 12}" height="{h - 12}" rx="6" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>'
    ]
    for i, line in enumerate(lines):
        y = pad_y + i * lh + 15
        weight = "700" if i == bold_idx else "400"
        fill = "#1d4ed8" if i == bold_idx else "#1e293b"
        # Preserve leading spaces with xml:space="preserve"
        parts.append(
            f'  <text x="22" y="{y}" xml:space="preserve" font-family="{MONO}" '
            f'font-size="13" font-weight="{weight}" fill="{fill}">{escape(line)}</text>'
        )
    y1 = pad_y + arrow_from_line * lh + 10
    y2 = pad_y + arrow_to_line * lh + 10
    cx = max(arrow_x_from, arrow_x_to) + curve_dx
    parts.append(
        f'  <path d="M {arrow_x_from} {y1} C {cx} {y1}, {cx} {y2}, {arrow_x_to} {y2}" '
        f'fill="none" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arrow-accent)"/>'
    )
    save(OUT_DIR / filename, svg_wrap(w, h, "\n".join(parts)))


def gen_control_flow_diagrams():
    gen_control_flow_code(
        "flujo_break.svg",
        [
            "def f():",
            "    ...",
            "    while ...:",
            "        ...",
            "        if ...:",
            "            break",
            "        ...",
            "    ...",
        ],
        bold_idx=5,
        arrow_from_line=5,
        arrow_to_line=7,
        arrow_x_from=168,
        arrow_x_to=92,
        curve_dx=45,
    )
    gen_control_flow_code(
        "flujo_continue.svg",
        [
            "def f():",
            "    ...",
            "    while ...:",
            "        ...",
            "        if ...:",
            "            continue",
            "        ...",
            "    ...",
        ],
        bold_idx=5,
        arrow_from_line=5,
        arrow_to_line=2,
        arrow_x_from=190,
        arrow_x_to=148,
        curve_dx=48,
    )
    gen_control_flow_code(
        "flujo_return.svg",
        [
            "def f():",
            "    ...",
            "    while ...:",
            "        ...",
            "        if ...:",
            "            return",
            "        ...",
            "    ...",
            "",
            "f()",
            "# continúa aquí",
        ],
        bold_idx=5,
        arrow_from_line=5,
        arrow_to_line=10,
        arrow_x_from=176,
        arrow_x_to=158,
        curve_dx=60,
    )


# ---------------------------------------------------------------------------
# 6. Recorrido de matrices (Unidad 7)
# ---------------------------------------------------------------------------
def gen_orden_matriz():
    w, h = 500, 175
    parts = []
    # Left matrix (row-major) and right matrix (col-major)
    configs = [
        (45, "orden principal de fila", True),
        (295, "orden principal de columna", False),
    ]
    dx, dy = 52, 38
    y0 = 58
    for x0, title, is_row in configs:
        cx_title = x0 + dx
        parts.append(
            f'  <text x="{cx_title}" y="26" text-anchor="middle" font-family="{SERIF}" '
            f'font-size="14" fill="#1e293b">{title}</text>'
        )
        # Path underneath
        if is_row:
            pts = [
                (x0, y0), (x0 + 2 * dx, y0),
                (x0, y0 + dy), (x0 + 2 * dx, y0 + dy),
                (x0, y0 + 2 * dy), (x0 + 2 * dx, y0 + 2 * dy),
            ]
        else:
            pts = [
                (x0, y0), (x0, y0 + 2 * dy),
                (x0 + dx, y0), (x0 + dx, y0 + 2 * dy),
                (x0 + 2 * dx, y0), (x0 + 2 * dx, y0 + 2 * dy),
            ]
        pstr = " ".join(f"{px},{py}" for px, py in pts)
        parts.append(
            f'  <polyline points="{pstr}" fill="none" stroke="#2563eb" stroke-opacity="0.32" '
            f'stroke-width="6" stroke-linejoin="round" stroke-linecap="round" marker-end="url(#arrow-accent)"/>'
        )
        # Nodes a_{ij}
        for r in range(3):
            for c in range(3):
                px = x0 + c * dx
                py = y0 + r * dy
                parts.append(
                    f'  <text x="{px}" y="{py + 5}" text-anchor="middle" font-family="{SERIF}" '
                    f'font-size="16" font-style="italic" fill="#0f172a">a'
                    f'<tspan dy="4" font-size="11" font-style="normal">{r + 1}{c + 1}</tspan></text>'
                )
    save(OUT_DIR / "orden_matriz.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 7. Búsqueda binaria (Unidad 8)
# ---------------------------------------------------------------------------
def gen_busqueda_binaria():
    elements = [1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23]
    steps = [
        ("El arreglo inicial:", 0, 24, [(0, "izq = 0", 0), (5, "medio = 5", 0), (11, "der = 11", 0)]),
        ("Paso 2 (lista[5] < 18):", 12, 24, [(6, "izq = 6", 0), (8, "medio = 8", 22), (11, "der = 11", 0)]),
        ("Paso 3 (lista[8] < 18):", 18, 24, [(9, "izq = 9", 0), (10, "medio = 10", 22), (11, "der = 11", 0)]),
        ("Paso 4 (lista[9] >= 18):", 18, 20, [(9, "izq = der = medio = 9", 0)]),
    ]
    w = 640
    row_h = 104
    h = 20 + len(steps) * row_h
    cell_w = 34
    cell_h = 26
    x_arr = 205
    parts = []
    for s_idx, (label, lo, hi, marks) in enumerate(steps):
        y = 20 + s_idx * row_h
        parts.append(
            f'  <text x="{x_arr - 14}" y="{y + 18}" text-anchor="end" font-family="{SERIF}" '
            f'font-size="13" fill="#1e293b">{escape(label)}</text>'
        )
        for i, val in enumerate(elements):
            cx = x_arr + i * cell_w
            active = (val > lo and val < hi)
            fill = "#ffffff" if active else "#cbd5e1"
            tfill = "#0f172a" if active else "#475569"
            parts.append(
                f'  <rect x="{cx}" y="{y}" width="{cell_w}" height="{cell_h}" '
                f'fill="{fill}" stroke="#334155" stroke-width="1"/>'
            )
            parts.append(
                f'  <text x="{cx + cell_w / 2}" y="{y + 17.5}" text-anchor="middle" '
                f'font-family="{MONO}" font-size="12" fill="{tfill}">{val}</text>'
            )
        for idx, mlabel, extra_y in marks:
            mx = x_arr + idx * cell_w + cell_w / 2
            y_tip = y + cell_h + 2
            y_tail = y + cell_h + 22 + extra_y
            parts.append(
                f'  <line x1="{mx}" y1="{y_tail}" x2="{mx}" y2="{y_tip}" '
                f'stroke="#1e293b" stroke-width="1.2" marker-end="url(#arrow)"/>'
            )
            parts.append(
                f'  <text x="{mx}" y="{y_tail + 13}" text-anchor="middle" '
                f'font-family="{MONO}" font-size="11.5" fill="#0f172a">{escape(mlabel)}</text>'
            )
    save(OUT_DIR / "busqueda_binaria.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 8. Diccionario clave -> valor (Unidad 9)
# ---------------------------------------------------------------------------
def gen_diccionario():
    w, h = 290, 145
    pairs = [('"ar"', '"Argentina"'), ('"es"', '"España"'), ('"tv"', '"Tuvalu"')]
    parts = [
        '  <rect x="18" y="14" width="254" height="118" rx="4" fill="#f8fafc" stroke="#1e293b" stroke-width="1.4"/>',
        f'  <text x="64" y="36" text-anchor="middle" font-family="{SERIF}" font-size="13.5" font-style="italic" fill="#334155">claves</text>',
        f'  <text x="200" y="36" text-anchor="middle" font-family="{SERIF}" font-size="13.5" font-style="italic" fill="#334155">valores</text>',
        '  <line x1="28" y1="43" x2="262" y2="43" stroke="#cbd5e1" stroke-width="1"/>',
    ]
    for i, (k, v) in enumerate(pairs):
        y = 67 + i * 26
        parts.append(
            f'  <text x="64" y="{y}" text-anchor="middle" font-family="{MONO}" font-size="13" fill="#0f172a">{escape(k)}</text>'
        )
        parts.append(
            f'  <line x1="92" y1="{y - 4}" x2="138" y2="{y - 4}" stroke="#1e293b" stroke-width="1.3" marker-end="url(#arrow)"/>'
        )
        parts.append(
            f'  <text x="148" y="{y}" text-anchor="start" font-family="{MONO}" font-size="13" fill="#0f172a">{escape(v)}</text>'
        )
    save(OUT_DIR / "diccionario.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 9. Diagramas UML (Unidades 14 y 16)
# ---------------------------------------------------------------------------
def uml_box(x, y, w, title, attrs):
    header_h = 26
    row_h = 21
    body_h = max(len(attrs), 1) * row_h + 10
    total_h = header_h + body_h
    parts = [
        f'  <rect x="{x}" y="{y}" width="{w}" height="{total_h}" rx="3" fill="#ffffff" stroke="#1e293b" stroke-width="1.4"/>',
        f'  <rect x="{x}" y="{y}" width="{w}" height="{header_h}" rx="3" fill="#f1f5f9" stroke="#1e293b" stroke-width="1.4"/>',
        f'  <line x1="{x}" y1="{y + header_h}" x2="{x + w}" y2="{y + header_h}" stroke="#1e293b" stroke-width="1.4"/>',
        f'  <text x="{x + w / 2}" y="{y + 18}" text-anchor="middle" font-family="{MONO}" font-size="13" font-weight="700" fill="#0f172a">{escape(title)}</text>',
    ]
    attr_centers = []
    for i, a in enumerate(attrs):
        ay = y + header_h + 18 + i * row_h
        if a:
            parts.append(
                f'  <text x="{x + 10}" y="{ay}" font-family="{MONO}" font-size="12.5" fill="#1e293b">{escape(a)}</text>'
            )
        attr_centers.append(ay - 4)
    return "\n".join(parts), total_h, attr_centers


def gen_uml_diagrams():
    # 1. Punto class + 2 instances
    parts = []
    s, _, _ = uml_box(20, 18, 128, "Punto", ["x: <número>", "y: <número>"])
    parts.append(s)
    s, _, _ = uml_box(225, 18, 96, "Punto", ["x: 5", "y: 7"])
    parts.append(s)
    s, _, _ = uml_box(350, 18, 108, "Punto", ["x: -3.6", "y: 0"])
    parts.append(s)
    save(OUT_DIR / "uml_punto_clases.svg", svg_wrap(480, 114, "\n".join(parts)))

    # 2. p -> Punto(5, 7)
    parts = [
        f'  <text x="38" y="61" text-anchor="middle" font-family="{MONO}" font-size="14" font-weight="600" fill="#0f172a">p</text>',
        '  <line x1="52" y1="57" x2="108" y2="57" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>',
    ]
    s, _, _ = uml_box(110, 18, 96, "Punto", ["x: 5", "y: 7"])
    parts.append(s)
    save(OUT_DIR / "uml_punto_ref.svg", svg_wrap(230, 114, "\n".join(parts)))

    # 3. Three Rectangulo designs
    parts = []
    s, _, _ = uml_box(16, 16, 146, "Rectangulo", ["x1: <número>", "y1: <número>", "x2: <número>", "y2: <número>"])
    parts.append(s)
    s, _, _ = uml_box(184, 16, 174, "Rectangulo", ["noroeste: <Punto>", "sudeste: <Punto>", "", ""])
    parts.append(s)
    s, _, _ = uml_box(380, 16, 174, "Rectangulo", ["noroeste: <Punto>", "ancho: <número>", "alto: <número>", ""])
    parts.append(s)
    save(OUT_DIR / "uml_rectangulo_disenos.svg", svg_wrap(572, 152, "\n".join(parts)))

    # 4. Rectangulo composed of two Punto instances
    parts = [
        f'  <text x="26" y="79" text-anchor="middle" font-family="{MONO}" font-size="14" font-weight="600" fill="#0f172a">r</text>',
        '  <line x1="38" y1="75" x2="78" y2="75" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>',
    ]
    s_rect, _, centers = uml_box(80, 26, 132, "Rectangulo", ["noroeste:", "sudeste:"])
    parts.append(s_rect)
    s_p1, h_p1, _ = uml_box(275, 16, 92, "Punto", ["x: 3", "y: 4"])
    parts.append(s_p1)
    s_p2, h_p2, _ = uml_box(275, 116, 92, "Punto", ["x: 6", "y: 5"])
    parts.append(s_p2)
    # Arrows from rect attributes to p1, p2
    parts.append(
        f'  <line x1="168" y1="{centers[0]}" x2="273" y2="{16 + h_p1 / 2}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    parts.append(
        f'  <line x1="162" y1="{centers[1]}" x2="273" y2="{116 + h_p2 / 2}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    # p and q references from right
    parts.append(
        f'  <text x="424" y="{16 + h_p1 / 2 + 4}" text-anchor="middle" font-family="{MONO}" font-size="14" font-weight="600" fill="#0f172a">p</text>'
    )
    parts.append(
        f'  <line x1="412" y1="{16 + h_p1 / 2}" x2="369" y2="{16 + h_p1 / 2}" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>'
    )
    parts.append(
        f'  <text x="424" y="{116 + h_p2 / 2 + 4}" text-anchor="middle" font-family="{MONO}" font-size="14" font-weight="600" fill="#0f172a">q</text>'
    )
    parts.append(
        f'  <line x1="412" y1="{116 + h_p2 / 2}" x2="369" y2="{116 + h_p2 / 2}" stroke="#1e293b" stroke-width="1.5" marker-end="url(#arrow)"/>'
    )
    save(OUT_DIR / "uml_rectangulo_comp.svg", svg_wrap(450, 210, "\n".join(parts)))

    # 5. Linked nodes n1 -> n2 -> n3 -> None (Unidad 16)
    parts = []
    y_box = 56
    s1, _, c1 = uml_box(18, y_box, 162, "Nodo", ['dato: "Manzanas"', "prox:"])
    s2, _, c2 = uml_box(222, y_box, 144, "Nodo", ['dato: "Peras"', "prox:"])
    s3, _, c3 = uml_box(408, y_box, 156, "Nodo", ['dato: "Bananas"', "prox:"])
    parts.extend([s1, s2, s3])
    # Top labels n1, n2, n3
    for label, cx in [("n1", 99), ("n2", 294), ("n3", 486)]:
        parts.append(
            f'  <text x="{cx}" y="22" text-anchor="middle" font-family="{MONO}" font-size="13.5" font-weight="600" fill="#0f172a">{label}</text>'
        )
        parts.append(
            f'  <line x1="{cx}" y1="27" x2="{cx}" y2="{y_box - 2}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
        )
    # Links
    parts.append(
        f'  <line x1="72" y1="{c1[1]}" x2="220" y2="{c1[1]}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    parts.append(
        f'  <line x1="276" y1="{c2[1]}" x2="406" y2="{c2[1]}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    # Ground / None symbol
    gx = 594
    gy = y_box + 78
    parts.append(
        f'  <polyline points="462,{c3[1]} {gx},{c3[1]} {gx},{gy - 3}" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    parts.append(
        f'  <line x1="{gx - 12}" y1="{gy}" x2="{gx + 12}" y2="{gy}" stroke="#1e293b" stroke-width="2.5"/>'
    )
    parts.append(
        f'  <text x="{gx}" y="{gy + 15}" text-anchor="middle" font-family="{MONO}" font-size="11" fill="#475569">None</text>'
    )
    save(OUT_DIR / "uml_nodos.svg", svg_wrap(624, 162, "\n".join(parts)))

    # 6. ListaEnlazada -> Peras -> Bananas -> None (Unidad 16)
    parts = []
    y_box = 22
    s1, _, c1 = uml_box(18, y_box, 140, "ListaEnlazada", ["len: 2", "prim:"])
    s2, _, c2 = uml_box(204, y_box, 144, "Nodo", ['dato: "Peras"', "prox:"])
    s3, _, c3 = uml_box(392, y_box, 156, "Nodo", ['dato: "Bananas"', "prox:"])
    parts.extend([s1, s2, s3])
    parts.append(
        f'  <line x1="72" y1="{c1[1]}" x2="202" y2="{c1[1]}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    parts.append(
        f'  <line x1="258" y1="{c2[1]}" x2="390" y2="{c2[1]}" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    gx = 578
    gy = y_box + 78
    parts.append(
        f'  <polyline points="446,{c3[1]} {gx},{c3[1]} {gx},{gy - 3}" fill="none" stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
    )
    parts.append(
        f'  <line x1="{gx - 12}" y1="{gy}" x2="{gx + 12}" y2="{gy}" stroke="#1e293b" stroke-width="2.5"/>'
    )
    parts.append(
        f'  <text x="{gx}" y="{gy + 15}" text-anchor="middle" font-family="{MONO}" font-size="11" fill="#475569">None</text>'
    )
    save(OUT_DIR / "uml_lista_enlazada.svg", svg_wrap(608, 128, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 10. Diagramas de pila + referencias a listas (Unidad 18 - reemplazo tikzmark)
# ---------------------------------------------------------------------------
def gen_pila_ref_diagram(filename, stmt, top_fn, top_var, bot_fn, bot_var, heap_items, arrows):
    """
    heap_items: list of (y_center, text)
    arrows: list of (row_idx: 0 or 1, heap_idx: int)
    """
    w, h = 500, 88
    parts = [
        # Statement on left
        f'  <text x="16" y="48" font-family="{MONO}" font-size="13" fill="#0f172a">{escape(stmt)}</text>',
    ]
    # Table (stack frames + heap)
    tx, ty = 152, 14
    col1_w, col2_w, col3_w = 112, 82, 138
    row_h = 30
    # Outer box
    parts.append(
        f'  <rect x="{tx}" y="{ty}" width="{col1_w + col2_w + col3_w}" height="{row_h * 2}" '
        f'fill="#ffffff" stroke="#1e293b" stroke-width="1.3"/>'
    )
    # Column dividers (single between col1/col2, double between col2/col3)
    x_c1 = tx + col1_w
    x_c2 = tx + col1_w + col2_w
    parts.append(f'  <line x1="{x_c1}" y1="{ty}" x2="{x_c1}" y2="{ty + row_h * 2}" stroke="#1e293b" stroke-width="1.1"/>')
    parts.append(f'  <line x1="{x_c2 - 2}" y1="{ty}" x2="{x_c2 - 2}" y2="{ty + row_h * 2}" stroke="#1e293b" stroke-width="1.1"/>')
    parts.append(f'  <line x1="{x_c2 + 2}" y1="{ty}" x2="{x_c2 + 2}" y2="{ty + row_h * 2}" stroke="#1e293b" stroke-width="1.1"/>')
    # Row divider between stack frames (cols 1-2 only, double line)
    ym = ty + row_h
    parts.append(f'  <line x1="{tx}" y1="{ym - 1.5}" x2="{x_c2 - 2}" y2="{ym - 1.5}" stroke="#1e293b" stroke-width="1"/>')
    parts.append(f'  <line x1="{tx}" y1="{ym + 1.5}" x2="{x_c2 - 2}" y2="{ym + 1.5}" stroke="#1e293b" stroke-width="1"/>')

    # Stack frame labels
    parts.append(
        f'  <text x="{x_c1 - 8}" y="{ty + 20}" text-anchor="end" font-family="{MONO}" font-size="12.5" font-weight="600" fill="#0f172a">▸ {escape(top_fn)}</text>'
    )
    parts.append(
        f'  <text x="{x_c1 - 8}" y="{ty + row_h + 20}" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="#334155">{escape(bot_fn)}</text>'
    )
    # Var names
    parts.append(
        f'  <text x="{x_c1 + 10}" y="{ty + 20}" font-family="{MONO}" font-size="12.5" fill="#0f172a">{escape(top_var)}</text>'
    )
    parts.append(
        f'  <text x="{x_c1 + 10}" y="{ty + row_h + 20}" font-family="{MONO}" font-size="12.5" fill="#0f172a">{escape(bot_var)}</text>'
    )

    # Heap items
    heap_x = x_c2 + 28
    for hy, htext in heap_items:
        parts.append(
            f'  <text x="{heap_x}" y="{hy + 4.5}" font-family="{MONO}" font-size="12.5" fill="#1d4ed8">{escape(htext)}</text>'
        )

    # Reference arrows
    var_x_end = [x_c1 + 10 + len(top_var) * 8 + 4, x_c1 + 10 + len(bot_var) * 8 + 4]
    row_y = [ty + 15, ty + row_h + 15]
    for r_idx, h_idx in arrows:
        hy = heap_items[h_idx][0]
        parts.append(
            f'  <line x1="{var_x_end[r_idx]}" y1="{row_y[r_idx]}" x2="{heap_x - 5}" y2="{hy}" '
            f'stroke="#1e293b" stroke-width="1.4" marker-end="url(#arrow)"/>'
        )

    save(OUT_DIR / filename, svg_wrap(w, h, "\n".join(parts)))


def gen_pila_diagrams():
    gen_pila_ref_diagram(
        "pila_modif_1.svg", "modif(ls)", "modif", "lista", "main", "ls",
        [(44, "[1, 2, 3, 4]")], [(0, 0), (1, 0)]
    )
    gen_pila_ref_diagram(
        "pila_modif_2.svg", "lista[0] = 5", "modif", "lista", "main", "ls",
        [(44, "[5, 2, 3, 4]")], [(0, 0), (1, 0)]
    )
    gen_pila_ref_diagram(
        "pila_cambia_ref_1.svg", "cambia_ref(ls)", "cambia_ref", "lista", "main", "ls",
        [(44, "[1, 2, 3, 4]")], [(0, 0), (1, 0)]
    )
    gen_pila_ref_diagram(
        "pila_cambia_ref_2.svg", "lista = [...]", "cambia_ref", "lista", "main", "ls",
        [(29, "[5, 2, 3, 4]"), (59, "[1, 2, 3, 4]")], [(0, 0), (1, 1)]
    )


# ---------------------------------------------------------------------------
# 11. Árbol de llamadas recursivas de fib(5) (Unidad 18)
# ---------------------------------------------------------------------------
def gen_fibonacci_arbol():
    w, h = 620, 260
    # Coordinates for 15 nodes (level distance 48px)
    nodes = {
        "5":      (350, 26, "fib(5)"),
        "4":      (215, 78, "fib(4)"),
        "3r":     (485, 78, "fib(3)"),
        "3l":     (130, 130, "fib(3)"),
        "2m":     (300, 130, "fib(2)"),
        "2r":     (445, 130, "fib(2)"),
        "1rr":    (545, 130, "fib(1)"),
        "2ll":    (85,  182, "fib(2)"),
        "1lm":    (185, 182, "fib(1)"),
        "1ml":    (265, 182, "fib(1)"),
        "0mr":    (335, 182, "fib(0)"),
        "1rl":    (410, 182, "fib(1)"),
        "0rr":    (480, 182, "fib(0)"),
        "1lll":   (50,  234, "fib(1)"),
        "0llr":   (120, 234, "fib(0)"),
    }
    edges = [
        ("5", "4"), ("5", "3r"),
        ("4", "3l"), ("4", "2m"),
        ("3r", "2r"), ("3r", "1rr"),
        ("3l", "2ll"), ("3l", "1lm"),
        ("2m", "1ml"), ("2m", "0mr"),
        ("2r", "1rl"), ("2r", "0rr"),
        ("2ll", "1lll"), ("2ll", "0llr"),
    ]
    parts = []
    for u, v in edges:
        x1, y1, _ = nodes[u]
        x2, y2, _ = nodes[v]
        parts.append(
            f'  <line x1="{x1}" y1="{y1 + 11}" x2="{x2}" y2="{y2 - 12}" '
            f'stroke="#475569" stroke-width="1.3" marker-end="url(#arrow-muted)"/>'
        )
    for key, (x, y, label) in nodes.items():
        bw, bh = 54, 22
        is_base = label in ("fib(0)", "fib(1)")
        fill = "#eff6ff" if not is_base else "#f0fdf4"
        stroke = "#93c5fd" if not is_base else "#86efac"
        parts.append(
            f'  <rect x="{x - bw / 2}" y="{y - bh / 2}" width="{bw}" height="{bh}" rx="4" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        )
        parts.append(
            f'  <text x="{x}" y="{y + 4.5}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="11.5" fill="#0f172a">{label}</text>'
        )
    save(OUT_DIR / "fibonacci_arbol.svg", svg_wrap(w, h, "\n".join(parts)))


# ---------------------------------------------------------------------------
# 12. Pasos de ordenamiento por selección e inserción (Unidad 19)
# ---------------------------------------------------------------------------
def gen_sort_step(filename, values, mark=None, swaps=None, done=None):
    swaps = swaps or []
    done = done or []
    cell_w = 38
    cell_h = 30
    pad_x = 18
    top_space = 38 if (mark is not None or swaps) else 14
    bot_space = 26 if done else 12
    w = pad_x * 2 + len(values) * cell_w
    h = top_space + cell_h + bot_space
    parts = []

    def cx(i):
        return pad_x + i * cell_w + cell_w / 2

    # Cells
    for i, val in enumerate(values):
        x = pad_x + i * cell_w
        fill = "#f0fdf4" if i in done else "#ffffff"
        parts.append(
            f'  <rect x="{x}" y="{top_space}" width="{cell_w}" height="{cell_h}" '
            f'fill="{fill}" stroke="#1e293b" stroke-width="1.2"/>'
        )
        parts.append(
            f'  <text x="{cx(i)}" y="{top_space + 20}" text-anchor="middle" '
            f'font-family="{MONO}" font-size="13.5" fill="#0f172a">{val}</text>'
        )

    # Mark arrow pointing down to cell
    if mark is not None:
        mx = cx(mark)
        parts.append(
            f'  <line x1="{mx}" y1="8" x2="{mx}" y2="{top_space - 3}" '
            f'stroke="#1d4ed8" stroke-width="1.8" marker-end="url(#arrow-accent)"/>'
        )

    # Swap double-headed curved arrows
    for a, b in swaps:
        xa, xb = cx(a), cx(b)
        y_base = top_space - 3
        ctrl_y = max(6, y_base - 18 - abs(b - a) * 3.5)
        parts.append(
            f'  <path d="M {xa} {y_base} Q {(xa + xb) / 2} {ctrl_y} {xb} {y_base}" '
            f'fill="none" stroke="#1d4ed8" stroke-width="1.6" '
            f'marker-start="url(#arrow-accent)" marker-end="url(#arrow-accent)"/>'
        )

    # Checkmarks below done cells
    for idx in done:
        mx = cx(idx)
        my = top_space + cell_h + 15
        parts.append(
            f'  <path d="M {mx - 6} {my - 2} L {mx - 1.5} {my + 3} L {mx + 7} {my - 6}" '
            f'fill="none" stroke="#15803d" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    save(OUT_DIR / filename, svg_wrap(w, h, "\n".join(parts)))


def gen_sorting_diagrams():
    # Selección
    gen_sort_step("seleccion_1_1.svg", [3, 2, -1, 5, 0, 2], mark=3)
    gen_sort_step("seleccion_1_2.svg", [3, 2, -1, 2, 0, 5], swaps=[(3, 5)], done=[5])
    gen_sort_step("seleccion_2_1.svg", [3, 2, -1, 2, 0, 5], mark=0, done=[5])
    gen_sort_step("seleccion_2_2.svg", [0, 2, -1, 2, 3, 5], swaps=[(0, 4)], done=[4, 5])
    gen_sort_step("seleccion_n.svg",   [-1, 0, 2, 2, 3, 5], done=[0, 1, 2, 3, 4, 5])

    # Inserción
    gen_sort_step("insercion_0.svg",   [3, 2, -1, 5, 0, 2], done=[0])
    gen_sort_step("insercion_1.svg",   [2, 3, -1, 5, 0, 2], swaps=[(0, 1)], done=[0, 1])
    gen_sort_step("insercion_2.svg",   [-1, 2, 3, 5, 0, 2], swaps=[(0, 1), (1, 2)], done=[0, 1, 2])
    gen_sort_step("insercion_3.svg",   [-1, 2, 3, 5, 0, 2], done=[0, 1, 2, 3])
    gen_sort_step("insercion_n_1.svg", [-1, 0, 2, 3, 5, 2], done=[0, 1, 2, 3, 4])
    gen_sort_step("insercion_n.svg",   [-1, 0, 2, 2, 3, 5], swaps=[(3, 4), (4, 5)], done=[0, 1, 2, 3, 4, 5])


def main():
    print("Generando diagramas SVG...")
    gen_bmp()
    gen_prologo_encuestas()
    gen_funcion()
    gen_flujo_if()
    gen_flujo_if_else()
    gen_flujo_if_elif_else()
    gen_flujo_while()
    gen_control_flow_diagrams()
    gen_orden_matriz()
    gen_busqueda_binaria()
    gen_diccionario()
    gen_uml_diagrams()
    gen_pila_diagrams()
    gen_fibonacci_arbol()
    gen_sorting_diagrams()
    print("Listo.")


if __name__ == "__main__":
    main()
