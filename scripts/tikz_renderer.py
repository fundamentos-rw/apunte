"""Render TikZ diagrams and tikzmark overlays to crisp, responsive SVGs.

Supports:
  1. Native parsing and SVG generation for all TikZ diagram families used in the book:
     - pgfplots grouped bar charts (0_prologo.tex)
     - Flowcharts with start/end/decision/bloque nodes (4_decisiones.tex, 5_ciclos.tex)
     - Function black-box diagram (graficos/funcion.tex)
     - Matrix traversal diagrams (7_tuplas_y_listas.tex)
     - Binary search arrayrow/arraymark diagrams (8_busqueda.tex)
     - Dictionary key-value mapping box (9_diccionarios.tex)
     - UML object diagrams with Punto / Rectangulo / Nodo / ListaEnlazada (14_objetos, 15, 16)
     - Recursive call trees with child { node ... } (18_Modelo_de_ejecucion.tex)
     - Sorting trace array diagrams (19_ordenamiento.tex)
     - Stack/heap memory diagrams (18_Modelo_de_ejecucion.tex)
  2. Optional XeLaTeX + dvisvgm / Docker compilation for arbitrary new TikZ pictures
     when TeX Live or Docker is available (`tikz_engine='xelatex'|'docker'|'auto'`).
"""

from __future__ import annotations

import hashlib
import html
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


SVG_DEFS = """<defs>
  <marker id="tikz-arrow" viewBox="0 0 10 8" refX="9" refY="4"
          markerWidth="8" markerHeight="6.5" orient="auto-start-reverse">
    <path d="M 0 0.8 L 10 4 L 0 7.2 L 2.2 4 Z" fill="currentColor"/>
  </marker>
  <marker id="tikz-arrow-muted" viewBox="0 0 10 8" refX="9" refY="4"
          markerWidth="7" markerHeight="5.5" orient="auto-start-reverse">
    <path d="M 0 0.8 L 10 4 L 0 7.2 L 2.2 4 Z" fill="currentColor"/>
  </marker>
</defs>"""


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _clean_tex_text(s: str) -> str:
    """Clean simple LaTeX inline markup inside TikZ labels."""
    s = s.strip()
    s = re.sub(r"\\texttt\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\emph\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\textbf\{([^}]*)\}", r"\1", s)
    s = s.replace(r"\,", " ")
    s = s.replace("~", " ")
    s = s.replace("$", "")
    return s


def _wrap_svg(width: float, height: float, body: str, cls: str = "tikz-svg", viewbox: str | None = None) -> str:
    vb = viewbox or f"0 0 {width:.1f} {height:.1f}"
    return (
        f'<svg class="{cls}" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{vb}" style="max-width:{width:.0f}px;width:100%;height:auto;" '
        f'role="img">\n{SVG_DEFS}\n{body}\n</svg>'
    )


# ---------------------------------------------------------------------------
# 1. pgfplots bar chart (0_prologo.tex)
# ---------------------------------------------------------------------------
def _render_pgfplots_bar(tikz: str) -> str:
    coords_m = re.search(r"symbolic x coords=\{([^}]*)\}", tikz)
    categories = [c.strip() for c in coords_m.group(1).split(",")] if coords_m else []

    ylabel_m = re.search(r"ylabel=\{([^}]*)\}", tikz)
    ylabel = ylabel_m.group(1).strip() if ylabel_m else ""

    legend_m = re.search(r"\\legend\{([^}]*)\}", tikz)
    legends = [l.strip() for l in legend_m.group(1).split(",")] if legend_m else []

    series: list[dict[str, float]] = []
    for m in re.finditer(r"\\addplot\[([^\]]*)\]\s*coordinates\s*\{([^}]*)\}", tikz, re.S):
        vals: dict[str, float] = {}
        for cm in re.finditer(r"\(([^,]+),\s*([0-9.]+)\)", m.group(2)):
            vals[cm.group(1).strip()] = float(cm.group(2))
        series.append(vals)

    if not categories or not series:
        return ""

    max_val = max((max(s.values(), default=0) for s in series), default=100)
    y_max = int(math.ceil(max_val / 50.0) * 50)
    if y_max < max_val * 1.1:
        y_max += 50

    w, h = 540.0, 290.0
    ml, mr, mt, mb = 64.0, 24.0, 24.0, 68.0
    pw = w - ml - mr
    ph = h - mt - mb

    parts: list[str] = []
    # Grid lines & Y ticks
    step = 50 if y_max <= 350 else 100
    for yv in range(0, y_max + 1, step):
        y = mt + ph - (yv / y_max) * ph
        if yv > 0:
            parts.append(
                f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" '
                f'stroke="currentColor" stroke-opacity="0.12" stroke-dasharray="3,3"/>'
            )
        parts.append(
            f'<line x1="{ml-4}" y1="{y:.1f}" x2="{ml}" y2="{y:.1f}" stroke="currentColor" stroke-opacity="0.5"/>'
        )
        parts.append(
            f'<text x="{ml-8}" y="{y+4:.1f}" text-anchor="end" font-size="11" fill="currentColor" opacity="0.8">{yv}</text>'
        )

    # Axes
    parts.append(f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt+ph}" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>')
    parts.append(f'<line x1="{ml}" y1="{mt+ph}" x2="{ml+pw}" y2="{mt+ph}" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>')

    # Y label
    if ylabel:
        parts.append(
            f'<text x="18" y="{mt + ph/2:.1f}" text-anchor="middle" font-size="11.5" '
            f'fill="currentColor" transform="rotate(-90 18 {mt + ph/2:.1f})">{_esc(ylabel)}</text>'
        )

    # Bars
    n_cat = len(categories)
    n_ser = len(series)
    group_w = pw / n_cat
    bar_w = min(22.0, (group_w * 0.62) / max(n_ser, 1))
    gap = 4.0
    fills = ["var(--tikz-bar-1, #1e293b)", "var(--tikz-bar-2, #cbd5e1)", "var(--tikz-bar-3, #64748b)"]

    for ci, cat in enumerate(categories):
        cx = ml + group_w * (ci + 0.5)
        total_bw = n_ser * bar_w + (n_ser - 1) * gap
        start_x = cx - total_bw / 2.0
        for si, sdata in enumerate(series):
            val = sdata.get(cat, 0.0)
            bh = (val / y_max) * ph
            bx = start_x + si * (bar_w + gap)
            by = mt + ph - bh
            fill = fills[si % len(fills)]
            parts.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{max(bh, 0.5):.1f}" '
                f'fill="{fill}" stroke="currentColor" stroke-width="1" rx="1">'
                f'<title>{_esc(cat)}: {int(val)}</title></rect>'
            )
            if val > 0:
                parts.append(
                    f'<text x="{bx + bar_w/2:.1f}" y="{by - 4:.1f}" text-anchor="middle" '
                    f'font-size="9.5" fill="currentColor" opacity="0.75">{int(val)}</text>'
                )
        # X tick & rotated label
        parts.append(f'<line x1="{cx:.1f}" y1="{mt+ph}" x2="{cx:.1f}" y2="{mt+ph+4}" stroke="currentColor" stroke-opacity="0.5"/>')
        parts.append(
            f'<text x="{cx:.1f}" y="{mt+ph+14:.1f}" text-anchor="end" font-size="11" '
            f'fill="currentColor" transform="rotate(-28 {cx:.1f} {mt+ph+14:.1f})">{_esc(cat)}</text>'
        )

    # Legend
    lx, ly = ml + 130.0, mt + 14.0
    for si, leg in enumerate(legends):
        y = ly + si * 20.0
        fill = fills[si % len(fills)]
        parts.append(f'<rect x="{lx:.1f}" y="{y-9:.1f}" width="14" height="10" fill="{fill}" stroke="currentColor" stroke-width="1" rx="1"/>')
        parts.append(f'<text x="{lx+20:.1f}" y="{y:.1f}" font-size="11" fill="currentColor">{_esc(leg)}</text>')

    return _wrap_svg(w, h, "\n".join(parts))


# ---------------------------------------------------------------------------
# 2. Function black-box diagram (graficos/funcion.tex)
# ---------------------------------------------------------------------------
def _render_function_box(tikz: str) -> str:
    w, h = 480.0, 108.0
    bx, by, bw, bh = 165.0, 18.0, 140.0, 70.0
    parts = [
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="var(--tikz-box-fill, #ffffff)" '
        f'stroke="currentColor" stroke-width="1.4" rx="4"/>',
        f'<text x="{bx + bw/2}" y="{by + bh/2 + 5}" text-anchor="middle" font-size="15" '
        f'font-family="var(--font-serif)" fill="currentColor">función</text>',
        f'<text x="{bx/2}" y="{by + 6}" text-anchor="middle" font-size="13" '
        f'font-family="var(--font-serif)" fill="currentColor">parámetros</text>',
    ]
    for dy in (18, 35, 52):
        y = by + dy
        parts.append(
            f'<line x1="28" y1="{y}" x2="{bx - 2}" y2="{y}" stroke="currentColor" '
            f'stroke-width="1.3" marker-end="url(#tikz-arrow)"/>'
        )
    ry = by + bh / 2
    parts.append(
        f'<line x1="{bx + bw}" y1="{ry}" x2="{w - 28}" y2="{ry}" stroke="currentColor" '
        f'stroke-width="1.3" marker-end="url(#tikz-arrow)"/>'
    )
    parts.append(
        f'<text x="{bx + bw + (w - 28 - bx - bw)/2}" y="{ry - 10}" text-anchor="middle" '
        f'font-size="13" font-family="var(--font-serif)" fill="currentColor">resultado</text>'
    )
    return _wrap_svg(w, h, "\n".join(parts))


# ---------------------------------------------------------------------------
# 3. Flowcharts (4_decisiones.tex & 5_ciclos.tex)
# ---------------------------------------------------------------------------
def _draw_diamond(cx: float, cy: float, rx: float, ry: float, label: str) -> str:
    pts = f"{cx:.1f},{cy-ry:.1f} {cx+rx:.1f},{cy:.1f} {cx:.1f},{cy+ry:.1f} {cx-rx:.1f},{cy:.1f}"
    return (
        f'<polygon points="{pts}" fill="var(--tikz-box-fill, #ffffff)" stroke="currentColor" stroke-width="1.3"/>\n'
        f'<text x="{cx:.1f}" y="{cy+4:.1f}" text-anchor="middle" font-size="12.5" '
        f'font-family="var(--font-mono)" fill="currentColor">{_esc(label)}</text>'
    )


def _draw_block(cx: float, cy: float, w: float, h: float, label: str) -> str:
    return (
        f'<rect x="{cx-w/2:.1f}" y="{cy-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'fill="var(--tikz-box-fill, #ffffff)" stroke="currentColor" stroke-width="1.3" rx="2"/>\n'
        f'<text x="{cx:.1f}" y="{cy+4:.1f}" text-anchor="middle" font-size="12.5" '
        f'font-family="var(--font-mono)" fill="currentColor">{_esc(label)}</text>'
    )


def _render_flowchart(tikz: str) -> str:
    # Extract labeled nodes: \node [opts] (id) {label};
    nodes: dict[str, tuple[str, str]] = {}
    for m in re.finditer(r"\\node\s*\[([^\]]*)\]\s*\(([^)]+)\)\s*\{([^}]*)\}", tikz):
        opts, nid, lbl = m.group(1), m.group(2).strip(), _clean_tex_text(m.group(3))
        nodes[nid] = (opts, lbl)

    # Case A: while loop (cuerpo is below exp)
    if "cuerpo" in nodes and "below=of exp" in nodes["cuerpo"][0]:
        exp_lbl = nodes["exp"][1]
        cuerpo_lbl = nodes["cuerpo"][1]
        w, h = 440.0, 190.0
        init_x, init_y = 48.0, 56.0
        exp_x, exp_y, erx, ery = 180.0, 56.0, 68.0, 32.0
        c_x, c_y, cw, ch = 180.0, 148.0, 108.0, 34.0
        end_x, end_y = 376.0, 56.0
        parts = [
            f'<circle cx="{init_x}" cy="{init_y}" r="7" fill="var(--tikz-box-fill, #fff)" stroke="currentColor" stroke-width="1.4"/>',
            _draw_diamond(exp_x, exp_y, erx, ery, exp_lbl),
            _draw_block(c_x, c_y, cw, ch, cuerpo_lbl),
            f'<circle cx="{end_x}" cy="{end_y}" r="7" fill="currentColor" stroke="currentColor" stroke-width="1.4"/>',
            # init -> exp
            f'<line x1="{init_x+7}" y1="{init_y}" x2="{exp_x-erx-2}" y2="{exp_y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            # exp -> cuerpo (True)
            f'<line x1="{exp_x}" y1="{exp_y+ery}" x2="{c_x}" y2="{c_y-ch/2-2}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{exp_x+10}" y="{exp_y+ery+22}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">True</text>',
            # cuerpo -> back to init->exp line
            f'<path d="M {c_x-cw/2} {c_y} L 84 {c_y} L 84 {init_y+2}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            # exp -> end (False)
            f'<line x1="{exp_x+erx}" y1="{exp_y}" x2="{end_x-9}" y2="{end_y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{exp_x+erx+22}" y="{exp_y-8}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">False</text>',
        ]
        return _wrap_svg(w, h, "\n".join(parts))

    # Case B: if-elif-else (has exp1 and exp2)
    if "exp1" in nodes and "exp2" in nodes:
        w, h = 540.0, 265.0
        init_x, init_y = 26.0, 48.0
        e1x, e1y, erx, ery = 135.0, 48.0, 52.0, 28.0
        e2x, e2y = 135.0, 140.0
        bx, bw, bh = 345.0, 154.0, 34.0
        c1y, c2y, c3y = 48.0, 140.0, 220.0
        end_x, end_y = 504.0, 48.0
        parts = [
            f'<circle cx="{init_x}" cy="{init_y}" r="7" fill="var(--tikz-box-fill, #fff)" stroke="currentColor" stroke-width="1.4"/>',
            _draw_diamond(e1x, e1y, erx, ery, nodes["exp1"][1]),
            _draw_diamond(e2x, e2y, erx, ery, nodes["exp2"][1]),
            _draw_block(bx, c1y, bw, bh, nodes["cuerpo1"][1]),
            _draw_block(bx, c2y, bw, bh, nodes["cuerpo2"][1]),
            _draw_block(bx, c3y, bw, bh, nodes["else"][1]),
            f'<circle cx="{end_x}" cy="{end_y}" r="7" fill="currentColor" stroke="currentColor" stroke-width="1.4"/>',
            # init -> exp1
            f'<line x1="{init_x+7}" y1="{init_y}" x2="{e1x-erx-2}" y2="{e1y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            # exp1 -> cuerpo1 (True)
            f'<line x1="{e1x+erx}" y1="{e1y}" x2="{bx-bw/2-2}" y2="{c1y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{e1x+erx+12}" y="{e1y-8}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">True</text>',
            # cuerpo1 -> end
            f'<line x1="{bx+bw/2}" y1="{c1y}" x2="{end_x-9}" y2="{end_y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            # exp1 -> exp2 (False)
            f'<line x1="{e1x}" y1="{e1y+ery}" x2="{e2x}" y2="{e2y-ery-2}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{e1x+8}" y="{e1y+ery+22}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">False</text>',
            # exp2 -> cuerpo2 (True)
            f'<line x1="{e2x+erx}" y1="{e2y}" x2="{bx-bw/2-2}" y2="{c2y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{e2x+erx+12}" y="{e2y-8}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">True</text>',
            # cuerpo2 -> end
            f'<path d="M {bx+bw/2} {c2y} L {end_x} {c2y} L {end_x} {end_y+9}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            # exp2 -> else (False)
            f'<path d="M {e2x} {e2y+ery} L {e2x} {c3y} L {bx-bw/2-2} {c3y}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{e2x+8}" y="{e2y+ery+24}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">False</text>',
            # else -> end
            f'<path d="M {bx+bw/2} {c3y} L {end_x} {c3y} L {end_x} {end_y+9}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
        ]
        return _wrap_svg(w, h, "\n".join(parts))

    # Case C: if-else (cuerpo1 and cuerpo2)
    if "cuerpo1" in nodes and "cuerpo2" in nodes:
        w, h = 540.0, 175.0
        init_x, init_y = 26.0, 50.0
        ex, ey, erx, ery = 150.0, 50.0, 68.0, 30.0
        bx, bw, bh = 355.0, 114.0, 34.0
        c1y, c2y = 50.0, 134.0
        end_x, end_y = 500.0, 50.0
        parts = [
            f'<circle cx="{init_x}" cy="{init_y}" r="7" fill="var(--tikz-box-fill, #fff)" stroke="currentColor" stroke-width="1.4"/>',
            _draw_diamond(ex, ey, erx, ery, nodes["exp"][1]),
            _draw_block(bx, c1y, bw, bh, nodes["cuerpo1"][1]),
            _draw_block(bx, c2y, bw, bh, nodes["cuerpo2"][1]),
            f'<circle cx="{end_x}" cy="{end_y}" r="7" fill="currentColor" stroke="currentColor" stroke-width="1.4"/>',
            f'<line x1="{init_x+7}" y1="{init_y}" x2="{ex-erx-2}" y2="{ey}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<line x1="{ex+erx}" y1="{ey}" x2="{bx-bw/2-2}" y2="{c1y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{ex+erx+16}" y="{ey-8}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">True</text>',
            f'<path d="M {ex} {ey+ery} L {ex} {c2y} L {bx-bw/2-2} {c2y}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{ex+8}" y="{ey+ery+24}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">False</text>',
            f'<line x1="{bx+bw/2}" y1="{c1y}" x2="{end_x-9}" y2="{end_y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<path d="M {bx+bw/2} {c2y} L {end_x} {c2y} L {end_x} {end_y+9}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
        ]
        return _wrap_svg(w, h, "\n".join(parts))

    # Case D: simple if (exp + cuerpo)
    if "exp" in nodes and "cuerpo" in nodes:
        w, h = 540.0, 148.0
        init_x, init_y = 26.0, 48.0
        ex, ey, erx, ery = 150.0, 48.0, 68.0, 30.0
        bx, bw, bh = 355.0, 110.0, 34.0
        end_x, end_y = 500.0, 48.0
        false_y = 122.0
        parts = [
            f'<circle cx="{init_x}" cy="{init_y}" r="7" fill="var(--tikz-box-fill, #fff)" stroke="currentColor" stroke-width="1.4"/>',
            _draw_diamond(ex, ey, erx, ery, nodes["exp"][1]),
            _draw_block(bx, init_y, bw, bh, nodes["cuerpo"][1]),
            f'<circle cx="{end_x}" cy="{end_y}" r="7" fill="currentColor" stroke="currentColor" stroke-width="1.4"/>',
            f'<line x1="{init_x+7}" y1="{init_y}" x2="{ex-erx-2}" y2="{ey}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<line x1="{ex+erx}" y1="{ey}" x2="{bx-bw/2-2}" y2="{init_y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{ex+erx+16}" y="{ey-8}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">True</text>',
            f'<path d="M {ex} {ey+ery} L {ex} {false_y} L {end_x} {false_y} L {end_x} {end_y+9}" fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<text x="{ex+8}" y="{ey+ery+22}" font-size="11.5" font-family="var(--font-mono)" fill="currentColor">False</text>',
            f'<line x1="{bx+bw/2}" y1="{init_y}" x2="{end_x-9}" y2="{end_y}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
        ]
        return _wrap_svg(w, h, "\n".join(parts))

    return ""


# ---------------------------------------------------------------------------
# 4. Matrix row-major / col-major traversal (7_tuplas_y_listas.tex)
# ---------------------------------------------------------------------------
def _render_matrix_order(tikz: str) -> str:
    w, h = 480.0, 175.0
    parts: list[str] = []

    def draw_mat(ox: float, oy: float, title: str, row_major: bool) -> None:
        dx, dy = 42.0, 36.0
        parts.append(
            f'<text x="{ox + dx:.1f}" y="{oy - 22:.1f}" text-anchor="middle" font-size="13.5" '
            f'font-family="var(--font-serif)" fill="currentColor">{_esc(title)}</text>'
        )
        # Translucent traversal path
        if row_major:
            pts = [
                (ox, oy), (ox + 2 * dx, oy),
                (ox, oy + dy), (ox + 2 * dx, oy + dy),
                (ox, oy + 2 * dy), (ox + 2 * dx, oy + 2 * dy),
            ]
        else:
            pts = [
                (ox, oy), (ox, oy + 2 * dy),
                (ox + dx, oy), (ox + dx, oy + 2 * dy),
                (ox + 2 * dx, oy), (ox + 2 * dx, oy + 2 * dy),
            ]
        d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in pts)
        parts.append(
            f'<path d="{d}" fill="none" stroke="currentColor" stroke-opacity="0.28" '
            f'stroke-width="4.5" stroke-linejoin="round" stroke-linecap="round" '
            f'marker-end="url(#tikz-arrow-muted)"/>'
        )
        for r in range(3):
            for c in range(3):
                x = ox + c * dx
                y = oy + r * dy
                parts.append(
                    f'<text x="{x:.1f}" y="{y+5:.1f}" text-anchor="middle" font-size="15" '
                    f'font-family="var(--font-serif)" font-style="italic" fill="currentColor">'
                    f'a<tspan dy="4" font-size="10.5" font-style="normal">{r+1}{c+1}</tspan></text>'
                )

    draw_mat(72.0, 56.0, "orden principal de fila", True)
    draw_mat(322.0, 56.0, "orden principal de columna", False)
    return _wrap_svg(w, h, "\n".join(parts))


# ---------------------------------------------------------------------------
# 5. Binary search trace (8_busqueda.tex)
# ---------------------------------------------------------------------------
def _render_binary_search(tikz: str) -> str:
    elements = [1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23]
    # Parse rows and marks in order
    steps: list[dict] = []
    for line in tikz.splitlines():
        line = line.strip()
        rm = re.search(r"arrayrow=\{((?:[^{}]|\{[^}]*\})*)\}\{([^}]*)\}\{([^}]*)\}", line)
        if rm:
            steps.append({
                "label": _clean_tex_text(rm.group(1)),
                "lo": int(rm.group(2)),
                "hi": int(rm.group(3)),
                "marks": [],
            })
            continue
        mm = re.search(r"arraymark=\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}", line)
        if mm and steps:
            val = int(mm.group(1))
            txt = _clean_tex_text(mm.group(2))
            dist = mm.group(3).strip()
            steps[-1]["marks"].append((val, txt, dist))

    if not steps:
        return ""

    cell_w, cell_h = 34.0, 26.0
    label_x = 200.0
    arr_x = 215.0
    row_h = 92.0
    w = arr_x + len(elements) * cell_w + 36.0
    h = len(steps) * row_h + 24.0

    parts: list[str] = []
    for si, st in enumerate(steps):
        y = 22.0 + si * row_h
        parts.append(
            f'<text x="{label_x}" y="{y + cell_h/2 + 4:.1f}" text-anchor="end" '
            f'font-size="12.5" font-family="var(--font-serif)" fill="currentColor">{_esc(st["label"])}</text>'
        )
        pos_map: dict[int, float] = {}
        for idx, val in enumerate(elements):
            cx = arr_x + idx * cell_w
            pos_map[val] = cx + cell_w / 2.0
            active = st["lo"] < val < st["hi"]
            fill = "var(--tikz-box-fill, #ffffff)" if active else "var(--tikz-muted-fill, #cccccc)"
            parts.append(
                f'<rect x="{cx:.1f}" y="{y:.1f}" width="{cell_w:.1f}" height="{cell_h:.1f}" '
                f'fill="{fill}" stroke="currentColor" stroke-width="1.1"/>'
            )
            parts.append(
                f'<text x="{cx + cell_w/2:.1f}" y="{y + cell_h/2 + 4.5:.1f}" text-anchor="middle" '
                f'font-size="12.5" font-family="var(--font-mono)" fill="currentColor">{val}</text>'
            )
        for val, txt, dist in st["marks"]:
            if val not in pos_map:
                continue
            mx = pos_map[val]
            # 0.75cm marks sit lower so labels don't collide
            drop = 42.0 if "0.75" in dist else 22.0
            ly = y + cell_h + drop
            parts.append(
                f'<line x1="{mx:.1f}" y1="{ly - 13:.1f}" x2="{mx:.1f}" y2="{y + cell_h + 2:.1f}" '
                f'stroke="currentColor" stroke-width="1.2" marker-end="url(#tikz-arrow)"/>'
            )
            parts.append(
                f'<text x="{mx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="11.5" '
                f'font-family="var(--font-mono)" fill="currentColor">{_esc(txt)}</text>'
            )

    return _wrap_svg(w, h, "\n".join(parts))


# ---------------------------------------------------------------------------
# 6. Dictionary diagram (9_diccionarios.tex)
# ---------------------------------------------------------------------------
def _render_dictionary(tikz: str) -> str:
    keys: list[str] = []
    vals: list[str] = []
    for m in re.finditer(r"\\node\s*\[[^\]]*\]\s*\((k\d+|v\d+)\)\s*\{([^}]*)\}", tikz):
        nid, txt = m.group(1), _clean_tex_text(m.group(2))
        if nid.startswith("k"):
            keys.append(txt)
        else:
            vals.append(txt)

    rows = max(len(keys), len(vals), 1)
    w, h = 300.0, 62.0 + rows * 32.0
    parts = [
        f'<rect x="14" y="12" width="{w-28:.1f}" height="{h-24:.1f}" '
        f'fill="var(--tikz-box-fill, #ffffff)" stroke="currentColor" stroke-width="1.3" rx="3"/>',
        '<text x="68" y="34" text-anchor="middle" font-size="13.5" font-style="italic" font-family="var(--font-serif)" fill="currentColor">claves</text>',
        '<text x="215" y="34" text-anchor="middle" font-size="13.5" font-style="italic" font-family="var(--font-serif)" fill="currentColor">valores</text>',
    ]
    for i in range(rows):
        y = 64.0 + i * 32.0
        k = keys[i] if i < len(keys) else ""
        v = vals[i] if i < len(vals) else ""
        parts.append(f'<text x="68" y="{y}" text-anchor="middle" font-size="13" font-family="var(--font-mono)" fill="currentColor">{_esc(k)}</text>')
        parts.append(f'<line x1="100" y1="{y-4}" x2="154" y2="{y-4}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>')
        parts.append(f'<text x="215" y="{y}" text-anchor="middle" font-size="13" font-family="var(--font-mono)" fill="currentColor">{_esc(v)}</text>')

    return _wrap_svg(w, h, "\n".join(parts))


# ---------------------------------------------------------------------------
# 7. UML Object Diagrams (14_objetos, 15_herencia_polimorf, 16_Listas)
# ---------------------------------------------------------------------------
def _draw_uml_box(x: float, y: float, title: str, attrs: list[str], min_w: float = 110.0) -> tuple[str, float, float, list[float]]:
    """Draw a UML object box. Returns (svg, w, h, attr_center_ys)."""
    clean_attrs = [a for a in attrs if a != ""]
    if not clean_attrs:
        clean_attrs = [""]
    char_w = 8.0
    max_chars = max([len(title) + 2] + [len(a) + 2 for a in clean_attrs])
    bw = max(min_w, max_chars * char_w + 18.0)
    title_h = 26.0
    row_h = 21.0
    bh = title_h + len(clean_attrs) * row_h + 8.0
    parts = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
        f'fill="var(--tikz-box-fill, #ffffff)" stroke="currentColor" stroke-width="1.3" rx="2"/>',
        f'<text x="{x + bw/2:.1f}" y="{y + 18:.1f}" text-anchor="middle" font-size="13" '
        f'font-weight="600" font-family="var(--font-mono)" fill="currentColor">{_esc(title)}</text>',
        f'<line x1="{x:.1f}" y1="{y + title_h:.1f}" x2="{x + bw:.1f}" y2="{y + title_h:.1f}" '
        f'stroke="currentColor" stroke-width="1.1"/>',
    ]
    ys: list[float] = []
    for i, attr in enumerate(clean_attrs):
        ay = y + title_h + 16.0 + i * row_h
        ys.append(ay - 4.0)
        parts.append(
            f'<text x="{x + 10:.1f}" y="{ay:.1f}" font-size="12.5" '
            f'font-family="var(--font-mono)" fill="currentColor">{_esc(attr)}</text>'
        )
    return "\n".join(parts), bw, bh, ys


def _render_uml_diagram(tikz: str) -> str:
    # A. 14_objetos: \pic {Punto=...} or \pic {Rectangulo=...}
    if "Punto={" in tikz or "Rectangulo={" in tikz:
        puntos = re.findall(r"Punto=\{([^}]*)\}\{([^}]*)\}", tikz)
        rects = re.findall(r"Rectangulo=\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}", tikz)

        # Case A1: Rectangulo + 2 Puntos with arrows (r -> rect -> p1, p2 <- p, q)
        if rects and puntos:
            r_attrs = [a.strip() for a in rects[0] if a.strip()]
            rx, ry = 76.0, 34.0
            r_svg, rw, rh, rys = _draw_uml_box(rx, ry, "Rectangulo", r_attrs, min_w=125.0)
            px = rx + rw + 64.0
            p1_svg, p1w, p1h, _ = _draw_uml_box(px, 14.0, "Punto", [f"x: {puntos[0][0]}", f"y: {puntos[0][1]}"], min_w=92.0)
            p2_svg, p2w, p2h, _ = _draw_uml_box(px, 108.0, "Punto", [f"x: {puntos[1][0]}", f"y: {puntos[1][1]}"], min_w=92.0)
            w = px + max(p1w, p2w) + 74.0
            h = 108.0 + p2h + 18.0
            parts = [
                r_svg, p1_svg, p2_svg,
                # r -> rect
                f'<text x="24" y="{ry + rh/2 + 4:.1f}" text-anchor="middle" font-size="13.5" font-family="var(--font-mono)" fill="currentColor">r</text>',
                f'<line x1="34" y1="{ry + rh/2:.1f}" x2="{rx - 2:.1f}" y2="{ry + rh/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
                # noroeste -> p1
                f'<line x1="{rx + rw - 10:.1f}" y1="{rys[0]:.1f}" x2="{px - 2:.1f}" y2="{14.0 + p1h/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
                # sudeste -> p2
                f'<line x1="{rx + rw - 10:.1f}" y1="{rys[1]:.1f}" x2="{px - 2:.1f}" y2="{108.0 + p2h/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
                # p -> p1
                f'<text x="{px + p1w + 52:.1f}" y="{14.0 + p1h/2 + 4:.1f}" text-anchor="middle" font-size="13.5" font-family="var(--font-mono)" fill="currentColor">p</text>',
                f'<line x1="{px + p1w + 40:.1f}" y1="{14.0 + p1h/2:.1f}" x2="{px + p1w + 2:.1f}" y2="{14.0 + p1h/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
                # q -> p2
                f'<text x="{px + p2w + 52:.1f}" y="{108.0 + p2h/2 + 4:.1f}" text-anchor="middle" font-size="13.5" font-family="var(--font-mono)" fill="currentColor">q</text>',
                f'<line x1="{px + p2w + 40:.1f}" y1="{108.0 + p2h/2:.1f}" x2="{px + p2w + 2:.1f}" y2="{108.0 + p2h/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            ]
            return _wrap_svg(w, h, "\n".join(parts))

        # Case A2: 3 Rectangulo options side by side
        if rects:
            parts = []
            x = 16.0
            max_h = 0.0
            for r in rects:
                attrs = [a.strip() for a in r if a.strip()]
                svg, bw, bh, _ = _draw_uml_box(x, 16.0, "Rectangulo", attrs, min_w=135.0)
                parts.append(svg)
                x += bw + 26.0
                max_h = max(max_h, bh)
            return _wrap_svg(x - 10.0, max_h + 32.0, "\n".join(parts))

        # Case A3: Single Punto with variable p -> Punto
        if len(puntos) == 1 and "(p)" in tikz:
            bx, by = 78.0, 16.0
            svg, bw, bh, _ = _draw_uml_box(bx, by, "Punto", [f"x: {puntos[0][0]}", f"y: {puntos[0][1]}"], min_w=95.0)
            parts = [
                svg,
                f'<text x="24" y="{by + bh/2 + 4:.1f}" text-anchor="middle" font-size="13.5" font-family="var(--font-mono)" fill="currentColor">p</text>',
                f'<line x1="34" y1="{by + bh/2:.1f}" x2="{bx - 2:.1f}" y2="{by + bh/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            ]
            return _wrap_svg(bx + bw + 24.0, bh + 32.0, "\n".join(parts))

        # Case A4: Multiple Puntos side by side (class template + instances)
        if puntos:
            parts = []
            x = 16.0
            max_h = 0.0
            for idx, (vx, vy) in enumerate(puntos):
                svg, bw, bh, _ = _draw_uml_box(x, 16.0, "Punto", [f"x: {vx}", f"y: {vy}"], min_w=96.0)
                parts.append(svg)
                x += bw + (64.0 if idx == 0 else 28.0)
                max_h = max(max_h, bh)
            return _wrap_svg(x - 12.0, max_h + 32.0, "\n".join(parts))

    # B. 16_Listas: Linked list Nodo / ListaEnlazada chain
    if "ListaEnlazada" in tikz or "{Nodo}" in tikz:
        # Extract each box's attributes and title in order
        boxes: list[tuple[str, list[str], str | None]] = []
        # Split around umlclass definitions
        chunks = re.split(r"\\node\[umlclass[^\n]*\n", tikz)
        var_labels = re.findall(r"\\node\[umlattr,above=[^\]]*\]\s*\([^)]+\)\s*\{([^}]*)\}", tikz)
        for ci, chunk in enumerate(chunks[:-1]):
            title_m = re.search(r"\\node\[umltitle[^\]]*\]\s*\([^)]+\)\s*\{([^}]*)\}", chunk)
            attrs = re.findall(r"\\node\[umlattr,(?!above=)[^\]]*\]\s*\([^)]+\)\s*\{([^}]*)\}", chunk)
            if title_m:
                vlbl = var_labels[ci] if ci < len(var_labels) else None
                boxes.append((title_m.group(1).strip(), [a.strip() for a in attrs], vlbl))

        if boxes:
            has_top_vars = any(b[2] for b in boxes)
            top_y = 54.0 if has_top_vars else 18.0
            x = 16.0
            parts = []
            box_geoms: list[tuple[float, float, float, float, list[float]]] = []
            for title, attrs, vlbl in boxes:
                svg, bw, bh, ys = _draw_uml_box(x, top_y, title, attrs, min_w=132.0)
                parts.append(svg)
                if vlbl:
                    vx = x + bw / 2.0
                    parts.append(f'<text x="{vx:.1f}" y="20" text-anchor="middle" font-size="13" font-family="var(--font-mono)" fill="currentColor">{_esc(vlbl)}</text>')
                    parts.append(f'<line x1="{vx:.1f}" y1="26" x2="{vx:.1f}" y2="{top_y - 2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>')
                box_geoms.append((x, top_y, bw, bh, ys))
                x += bw + 44.0

            # Arrows between consecutive boxes from last attribute (prox / prim)
            for i in range(len(box_geoms) - 1):
                bx1, by1, bw1, _, ys1 = box_geoms[i]
                bx2, _, _, _, _ = box_geoms[i + 1]
                ay = ys1[-1]
                parts.append(
                    f'<line x1="{bx1 + 60:.1f}" y1="{ay:.1f}" x2="{bx2 - 2:.1f}" y2="{ay:.1f}" '
                    f'stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>'
                )

            # Ground / None symbol at end of last box
            lx, ly, lw, lh, lys = box_geoms[-1]
            gy = ly + lh + 10.0
            gx = lx + lw + 26.0
            parts.append(
                f'<path d="M {lx + 60:.1f} {lys[-1]:.1f} L {gx:.1f} {lys[-1]:.1f} L {gx:.1f} {gy - 2:.1f}" '
                f'fill="none" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>'
            )
            parts.append(
                f'<line x1="{gx - 12:.1f}" y1="{gy + 1:.1f}" x2="{gx + 12:.1f}" y2="{gy + 1:.1f}" '
                f'stroke="currentColor" stroke-width="2.4"/>'
            )
            return _wrap_svg(gx + 26.0, gy + 18.0, "\n".join(parts))

    # C. 15_herencia_polimorf (if ever enabled): Rectangulo -> Punto
    if "{Rectangulo}" in tikz and "{Punto}" in tikz:
        has_q = "(q)" in tikz
        px_val = "7" if has_q else "1"
        rx, ry = 76.0, 18.0
        r_svg, rw, rh, rys = _draw_uml_box(rx, ry, "Rectangulo", ["base: 2", "altura: 3", "origen:"], min_w=118.0)
        px = rx + rw + 56.0
        p_svg, pw, ph, _ = _draw_uml_box(px, ry + 12.0, "Punto", [f"x: {px_val}", "y: 2"], min_w=92.0)
        parts = [
            r_svg, p_svg,
            f'<text x="24" y="{ry + rh/2 + 4:.1f}" text-anchor="middle" font-size="13.5" font-family="var(--font-mono)" fill="currentColor">r</text>',
            f'<line x1="34" y1="{ry + rh/2:.1f}" x2="{rx - 2:.1f}" y2="{ry + rh/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
            f'<line x1="{rx + 74:.1f}" y1="{rys[2]:.1f}" x2="{px - 2:.1f}" y2="{rys[2]:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>',
        ]
        w = px + pw + (72.0 if has_q else 24.0)
        if has_q:
            parts.append(f'<text x="{px + pw + 50:.1f}" y="{ry + 12.0 + ph/2 + 4:.1f}" text-anchor="middle" font-size="13.5" font-family="var(--font-mono)" fill="currentColor">q</text>')
            parts.append(f'<line x1="{px + pw + 38:.1f}" y1="{ry + 12.0 + ph/2:.1f}" x2="{px + pw + 2:.1f}" y2="{ry + 12.0 + ph/2:.1f}" stroke="currentColor" stroke-width="1.3" marker-end="url(#tikz-arrow)"/>')
        return _wrap_svg(w, max(rh, ph + 12.0) + 34.0, "\n".join(parts))

    return ""


# ---------------------------------------------------------------------------
# 8. Recursive call tree (18_Modelo_de_ejecucion.tex)
# ---------------------------------------------------------------------------
def _parse_tikz_tree(text: str) -> dict | None:
    """Parse TikZ `\\node {label} child { node {l} ... } child { ... };` recursively."""
    m = re.search(r"(?:\\node|node)\s*\{([^}]*)\}", text)
    if not m:
        return None
    root_label = m.group(1).strip()
    rest = text[m.end():]
    children: list[dict] = []
    i = 0
    while i < len(rest):
        cm = re.search(r"child\s*\{", rest[i:])
        if not cm:
            break
        brace_start = i + cm.end() - 1
        depth = 0
        j = brace_start
        while j < len(rest):
            if rest[j] == "{":
                depth += 1
            elif rest[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        inner = rest[brace_start + 1 : j]
        child_node = _parse_tikz_tree(inner)
        if child_node:
            children.append(child_node)
        i = j + 1
    return {"label": root_label, "children": children}


def _render_tree(tikz: str) -> str:
    tree = _parse_tikz_tree(tikz)
    if not tree:
        return ""

    # Compute leaf-based horizontal layout
    leaf_x = 0
    x_step = 66.0
    y_step = 58.0
    max_depth = 0

    def assign(node: dict, depth: int) -> float:
        nonlocal leaf_x, max_depth
        max_depth = max(max_depth, depth)
        node["y"] = 30.0 + depth * y_step
        if not node["children"]:
            node["x"] = 44.0 + leaf_x * x_step
            leaf_x += 1
            return node["x"]
        xs = [assign(c, depth + 1) for c in node["children"]]
        node["x"] = (xs[0] + xs[-1]) / 2.0
        return node["x"]

    assign(tree, 0)
    w = 44.0 + max(leaf_x - 1, 1) * x_step + 44.0
    h = 30.0 + max_depth * y_step + 32.0
    parts: list[str] = []

    def emit(node: dict) -> None:
        nx, ny = node["x"], node["y"]
        for c in node["children"]:
            cx, cy = c["x"], c["y"]
            parts.append(
                f'<line x1="{nx:.1f}" y1="{ny + 12:.1f}" x2="{cx:.1f}" y2="{cy - 14:.1f}" '
                f'stroke="currentColor" stroke-width="1.2" marker-end="url(#tikz-arrow)"/>'
            )
            emit(c)
        parts.append(
            f'<text x="{nx:.1f}" y="{ny + 4:.1f}" text-anchor="middle" font-size="12.5" '
            f'font-family="var(--font-mono)" fill="currentColor">{_esc(node["label"])}</text>'
        )

    emit(tree)
    return _wrap_svg(w, h, "\n".join(parts))


# ---------------------------------------------------------------------------
# 9. Sorting step diagram (19_ordenamiento.tex)
# ---------------------------------------------------------------------------
def render_sorting_step_svg(
    values: list[str],
    marks: list[int],
    swaps: list[tuple[int, int]],
    done: list[int],
) -> str:
    """Render a sorting step array with optional mark arrow, swap arcs, and checkmarks."""
    cell_w, cell_h = 34.0, 28.0
    top_pad = 36.0 if (marks or swaps) else 10.0
    bot_pad = 24.0 if done else 10.0
    ox = 12.0
    oy = top_pad
    w = ox * 2 + len(values) * cell_w
    h = top_pad + cell_h + bot_pad

    parts: list[str] = []
    # Array cells
    for i, val in enumerate(values):
        x = ox + i * cell_w
        is_done = i in done
        fill = "var(--tikz-done-fill, #ecfdf5)" if is_done else "var(--tikz-box-fill, #ffffff)"
        parts.append(
            f'<rect x="{x:.1f}" y="{oy:.1f}" width="{cell_w:.1f}" height="{cell_h:.1f}" '
            f'fill="{fill}" stroke="currentColor" stroke-width="1.2"/>'
        )
        parts.append(
            f'<text x="{x + cell_w/2:.1f}" y="{oy + cell_h/2 + 4.5:.1f}" text-anchor="middle" '
            f'font-size="13" font-family="var(--font-mono)" fill="currentColor">{_esc(val)}</text>'
        )

    # Mark arrow(s) pointing down to cell
    for idx in marks:
        cx = ox + idx * cell_w + cell_w / 2.0
        parts.append(
            f'<line x1="{cx:.1f}" y1="{oy - 24:.1f}" x2="{cx:.1f}" y2="{oy - 3:.1f}" '
            f'stroke="currentColor" stroke-width="1.6" marker-end="url(#tikz-arrow)"/>'
        )

    # Swap curved double-headed arc(s)
    for i1, i2 in swaps:
        x1 = ox + i1 * cell_w + cell_w / 2.0
        x2 = ox + i2 * cell_w + cell_w / 2.0
        mid = (x1 + x2) / 2.0
        arc_h = min(28.0, 14.0 + abs(i2 - i1) * 4.5)
        parts.append(
            f'<path d="M {x1:.1f} {oy - 4:.1f} Q {mid:.1f} {oy - 4 - arc_h:.1f} {x2:.1f} {oy - 4:.1f}" '
            f'fill="none" stroke="currentColor" stroke-width="1.5" '
            f'marker-start="url(#tikz-arrow)" marker-end="url(#tikz-arrow)"/>'
        )

    # Done checkmarks under cells
    for idx in done:
        cx = ox + idx * cell_w + cell_w / 2.0
        cy = oy + cell_h + 13.0
        parts.append(
            f'<path d="M {cx-5:.1f} {cy:.1f} L {cx-1.5:.1f} {cy+4:.1f} L {cx+6:.1f} {cy-4.5:.1f}" '
            f'fill="none" stroke="var(--tikz-check-color, #15803d)" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    return _wrap_svg(w, h, "\n".join(parts), cls="tikz-svg tikz-sort-svg")


# ---------------------------------------------------------------------------
# 10. Stack + Heap diagram (18_Modelo_de_ejecucion.tex)
# ---------------------------------------------------------------------------
def render_stack_heap_svg(
    stmt: str,
    frames: list[tuple[bool, str, str]],
    heap_vals: list[str],
    shared_heap: bool,
) -> str:
    """Render stack-frame + heap pointer diagram from 18_Modelo_de_ejecucion.tex."""
    w = 500.0
    row_h = 30.0
    top_y = 12.0
    table_h = len(frames) * row_h
    h = table_h + 24.0

    stmt_w = 126.0
    col1_x = stmt_w + 18.0
    col1_w = 104.0
    col2_x = col1_x + col1_w
    col2_w = 72.0
    sep_x = col2_x + col2_w
    col3_x = sep_x + 4.0
    col3_w = 158.0

    parts = [
        f'<text x="8" y="{top_y + table_h/2 + 4:.1f}" font-size="13" font-family="var(--font-mono)" fill="currentColor">{_esc(stmt)}</text>',
        # Outer border + double vertical bar between stack and heap
        f'<rect x="{col1_x}" y="{top_y}" width="{col1_w + col2_w}" height="{table_h}" fill="var(--tikz-box-fill, #ffffff)" stroke="currentColor" stroke-width="1.2"/>',
        f'<rect x="{col3_x}" y="{top_y}" width="{col3_w}" height="{table_h}" fill="var(--tikz-box-fill, #ffffff)" stroke="currentColor" stroke-width="1.2"/>',
        f'<line x1="{col2_x}" y1="{top_y}" x2="{col2_x}" y2="{top_y + table_h}" stroke="currentColor" stroke-width="1.1"/>',
    ]

    # Double horizontal line between frames
    for i in range(1, len(frames)):
        ry = top_y + i * row_h
        parts.append(f'<line x1="{col1_x}" y1="{ry - 1.5}" x2="{sep_x}" y2="{ry - 1.5}" stroke="currentColor" stroke-width="1"/>')
        parts.append(f'<line x1="{col1_x}" y1="{ry + 1.5}" x2="{sep_x}" y2="{ry + 1.5}" stroke="currentColor" stroke-width="1"/>')

    # Frame rows
    var_ends: list[tuple[float, float]] = []
    for i, (is_curr, fname, vname) in enumerate(frames):
        cy = top_y + i * row_h + row_h / 2.0 + 4.0
        prefix = "▸ " if is_curr else ""
        parts.append(
            f'<text x="{col2_x - 8}" y="{cy:.1f}" text-anchor="end" font-size="12.5" '
            f'font-family="var(--font-mono)" fill="currentColor">{_esc(prefix + fname)}</text>'
        )
        parts.append(
            f'<text x="{col2_x + 8}" y="{cy:.1f}" font-size="12.5" '
            f'font-family="var(--font-mono)" fill="currentColor">{_esc(vname)}</text>'
        )
        var_ends.append((col2_x + 12 + len(vname) * 7.6, cy - 4.0))

    # Heap values & arrows
    if shared_heap and heap_vals:
        hy = top_y + table_h / 2.0 + 4.0
        hx = col3_x + 26.0
        parts.append(
            f'<text x="{hx}" y="{hy:.1f}" font-size="12.5" font-family="var(--font-mono)" fill="currentColor">{_esc(heap_vals[0])}</text>'
        )
        for i, (vx, vy) in enumerate(var_ends):
            target_y = hy - 7.0 if i == 0 else hy - 1.0
            parts.append(
                f'<line x1="{vx:.1f}" y1="{vy:.1f}" x2="{hx - 4:.1f}" y2="{target_y:.1f}" '
                f'stroke="currentColor" stroke-width="1.35" marker-end="url(#tikz-arrow)"/>'
            )
    else:
        for i, hv in enumerate(heap_vals):
            hy = top_y + i * row_h + row_h / 2.0 + 4.0
            hx = col3_x + 26.0
            parts.append(
                f'<text x="{hx}" y="{hy:.1f}" font-size="12.5" font-family="var(--font-mono)" fill="currentColor">{_esc(hv)}</text>'
            )
            if i < len(var_ends):
                vx, vy = var_ends[i]
                parts.append(
                    f'<line x1="{vx:.1f}" y1="{vy:.1f}" x2="{hx - 4:.1f}" y2="{hy - 4.0:.1f}" '
                    f'stroke="currentColor" stroke-width="1.35" marker-end="url(#tikz-arrow)"/>'
                )

    return _wrap_svg(w, h, "\n".join(parts), cls="tikz-svg tikz-stack-svg")


# ---------------------------------------------------------------------------
# Optional XeLaTeX + dvisvgm / Docker fallback for arbitrary TikZ
# ---------------------------------------------------------------------------
STANDALONE_TEX_TEMPLATE = r"""\documentclass[tikz,border=4pt]{standalone}
\usepackage{polyglossia}
\setmainlanguage{spanish}
\usepackage{amsmath,amssymb}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\usepackage{xcolor}
\definecolor{med-gray}{gray}{0.8}
\usetikzlibrary{calc,shapes,arrows,babel,trees,fit,positioning}
\tikzset{
    umlattr/.style={right,node font=\ttfamily,draw=none,fill=none,node distance=0pt},
    umltitle/.style={node font=\ttfamily,draw=none,fill=none,node distance=0pt},
    umlattrs/.style={draw=none,fill=none,inner sep=0pt},
    umlclass/.style={draw,fill=none,inner sep=0pt},
    flecha/.style={draw,->,>=latex},
    decision/.style={diamond,draw,aspect=2},
    bloque/.style={rectangle,draw},
    start/.style={circle,draw},
    end/.style={circle,draw,fill},
}
\begin{document}
%%EXTRA_DEFS%%
%%TIKZ_CODE%%
\end{document}
"""


def _compile_tikz_with_xelatex(
    tikz_code: str,
    cache_dir: Path,
    extra_defs: str = "",
    use_docker: bool = False,
) -> str | None:
    """Compile arbitrary tikzpicture via xelatex + dvisvgm (local or Docker), cached by SHA-256."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256((extra_defs + "\n" + tikz_code).encode("utf-8")).hexdigest()[:16]
    svg_cache = cache_dir / f"tikz_{digest}.svg"
    if svg_cache.exists():
        return svg_cache.read_text(encoding="utf-8")

    tex_src = (
        STANDALONE_TEX_TEMPLATE
        .replace("%%EXTRA_DEFS%%", extra_defs)
        .replace("%%TIKZ_CODE%%", tikz_code)
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        tex_file = tmp_path / "diag.tex"
        tex_file.write_text(tex_src, encoding="utf-8")

        if not use_docker and shutil.which("xelatex") and shutil.which("dvisvgm"):
            r1 = subprocess.run(
                ["xelatex", "-no-pdf", "-interaction=nonstopmode", "diag.tex"],
                cwd=tmp,
                capture_output=True,
            )
            if r1.returncode != 0:
                return None
            r2 = subprocess.run(
                ["dvisvgm", "--no-fonts", "-o", "diag.svg", "diag.xdv"],
                cwd=tmp,
                capture_output=True,
            )
            if r2.returncode != 0:
                return None
        elif use_docker and shutil.which("docker"):
            r = subprocess.run(
                [
                    "docker", "run", "--rm",
                    "-v", f"{tmp_path}:/work",
                    "-w", "/work",
                    "texlive/texlive:latest",
                    "sh", "-c",
                    "xelatex -no-pdf -interaction=nonstopmode diag.tex && dvisvgm --no-fonts -o diag.svg diag.xdv",
                ],
                capture_output=True,
            )
            if r.returncode != 0:
                return None
        else:
            return None

        out_svg = tmp_path / "diag.svg"
        if out_svg.exists():
            svg = out_svg.read_text(encoding="utf-8")
            svg_cache.write_text(svg, encoding="utf-8")
            return svg
    return None


# ---------------------------------------------------------------------------
# Main dispatcher
# ---------------------------------------------------------------------------
def render_tikzpicture(
    tikz_code: str,
    engine: str = "auto",
    cache_dir: Path | None = None,
    extra_defs: str = "",
) -> str:
    """Render a \\begin{tikzpicture}...\\end{tikzpicture} block into an inline SVG."""
    if engine in ("xelatex", "docker") and cache_dir is not None:
        compiled = _compile_tikz_with_xelatex(
            tikz_code, cache_dir, extra_defs=extra_defs, use_docker=(engine == "docker")
        )
        if compiled:
            return f'<div class="tikz-diagram">{compiled}</div>'

    svg = ""
    if r"\begin{axis}" in tikz_code:
        svg = _render_pgfplots_bar(tikz_code)
    elif "{función}" in tikz_code and "{parámetros}" in tikz_code:
        svg = _render_function_box(tikz_code)
    elif "decision" in tikz_code and "start" in tikz_code:
        svg = _render_flowchart(tikz_code)
    elif r"\matrix" in tikz_code and "orden principal de fila" in tikz_code:
        svg = _render_matrix_order(tikz_code)
    elif "arrayrow=" in tikz_code:
        svg = _render_binary_search(tikz_code)
    elif "(claves)" in tikz_code and "(valores)" in tikz_code:
        svg = _render_dictionary(tikz_code)
    elif any(k in tikz_code for k in ("Punto={", "Rectangulo={", "umlclass", "ListaEnlazada", "{Nodo}")):
        svg = _render_uml_diagram(tikz_code)
    elif "child" in tikz_code and "sibling distance" in tikz_code:
        svg = _render_tree(tikz_code)

    if svg:
        return f'<div class="tikz-diagram">{svg}</div>'

    # Auto fallback to xelatex if installed
    if engine == "auto" and cache_dir is not None:
        compiled = _compile_tikz_with_xelatex(tikz_code, cache_dir, extra_defs=extra_defs, use_docker=False)
        if compiled:
            return f'<div class="tikz-diagram">{compiled}</div>'

    return (
        '<div class="tikz-fallback">'
        '<p><em>Diagrama TikZ (requiere compilación XeLaTeX para vistas personalizadas)</em></p>'
        f'<pre><code>{_esc(tikz_code)}</code></pre></div>'
    )
