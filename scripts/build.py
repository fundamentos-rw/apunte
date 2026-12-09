#!/usr/bin/env python3
"""Build system for Algoritmos y Programación I (3ra edición): LaTeX -> PDF & Interactive HTML.

Usage:
  python3 scripts/build.py html [--out dist/html] [--tikz-engine auto|native|xelatex|docker]
  python3 scripts/build.py pdf [--docker]
  python3 scripts/build.py all [--docker]
  python3 scripts/build.py serve [--port 8000]
  python3 scripts/build.py clean
"""

from __future__ import annotations

import argparse
import html
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.assets import convert_all_graphics
from scripts.latex_parser import BookData, ChapterDoc, parse_book


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _build_sidebar_toc(book: BookData, active_slug: str | None) -> str:
    items: list[str] = ['<ul class="toc-list">']
    for ch in book.chapters:
        is_active = ch.slug == active_slug
        cls = "toc-chap active" if is_active else "toc-chap"
        num_span = f'<span class="toc-num">{ch.number}.</span>' if ch.number is not None else '<span class="toc-num">•</span>'
        items.append(
            f'<li class="{cls}"><a href="{ch.filename}">{num_span}<span>{_esc(ch.title)}</span></a>'
        )
        if is_active and ch.sections:
            items.append('<ul class="toc-sublist">')
            for sec in ch.sections:
                li_cls = "toc-l3" if sec.level == 3 else "toc-l2"
                label = f"{sec.number} {sec.title}".strip()
                items.append(f'<li class="{li_cls}"><a href="#{sec.anchor}">{_esc(label)}</a></li>')
            items.append("</ul>")
        items.append("</li>")
    items.append("</ul>")
    return "\n".join(items)


def _build_chapter_main(ch: ChapterDoc, prev_ch: ChapterDoc | None, next_ch: ChapterDoc | None) -> str:
    kicker = f'<div class="chapter-kicker">Unidad {ch.number}</div>' if ch.number is not None else ""
    header = (
        f'<header class="chapter-header">{kicker}'
        f'<h1 class="chapter-title">{_esc(ch.title)}</h1></header>'
    )

    footnotes_html = ""
    if ch.footnotes:
        fn_items = []
        for num, body in ch.footnotes:
            fn_items.append(
                f'<li id="fn-{num}">{body} '
                f'<a href="#fnref-{num}" aria-label="Volver al texto">↩</a></li>'
            )
        footnotes_html = (
            '<section class="footnotes-section">'
            '<h4>Notas al pie</h4>'
            '<ol>' + "".join(fn_items) + "</ol>"
            "</section>"
        )

    nav_parts = []
    if prev_ch:
        nav_parts.append(
            f'<a class="nav-prev" href="{prev_ch.filename}">'
            f'<span class="nav-dir">← Anterior</span>'
            f'<span class="nav-title">{_esc(prev_ch.display_title)}</span></a>'
        )
    if next_ch:
        nav_parts.append(
            f'<a class="nav-next" href="{next_ch.filename}">'
            f'<span class="nav-dir">Siguiente →</span>'
            f'<span class="nav-title">{_esc(next_ch.display_title)}</span></a>'
        )
    nav_html = f'<nav class="chapter-nav" aria-label="Navegación entre unidades">{"".join(nav_parts)}</nav>'

    return f"{header}\n{ch.html_body}\n{footnotes_html}\n{nav_html}"


def _build_vfs_bundle(repo_root: Path) -> dict[str, str]:
    """Bundle src/ Python modules & sample CSV/text data files for Pyodide virtual filesystem."""
    vfs: dict[str, str] = {}
    src_dir = repo_root / "src"
    if not src_dir.exists():
        return vfs
    for path in sorted(src_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in (".py", ".csv", ".txt", ".dat"):
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        rel = path.relative_to(repo_root).as_posix()
        vfs[rel] = content
    return vfs


def build_html(out_dir: Path, tikz_engine: str = "auto") -> BookData:
    out_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    tikz_cache = REPO_ROOT / ".tikz_cache"

    print("1/4 Convirtiendo gráficos PDF a SVG/PNG...")
    graphics_map = convert_all_graphics(REPO_ROOT, out_dir)
    print(f"    {len(graphics_map) // 2} gráficos listos.")

    print("2/4 Compilando capítulos LaTeX y diagramas TikZ...")
    book = parse_book(
        REPO_ROOT,
        graphics_map=graphics_map,
        tikz_engine=tikz_engine,
        tikz_cache=tikz_cache,
    )
    print(f"    {len(book.chapters)} páginas compiladas, {len(book.labels)} referencias resueltas.")

    print("3/4 Generando páginas HTML, índice de búsqueda y VFS Python...")
    templates_dir = REPO_ROOT / "templates"
    base_tpl = (templates_dir / "base.html").read_text(encoding="utf-8")
    index_tpl = (templates_dir / "index.html").read_text(encoding="utf-8")

    # Copy static CSS/JS
    shutil.copy2(templates_dir / "styles.css", assets_dir / "styles.css")
    shutil.copy2(templates_dir / "app.js", assets_dir / "app.js")

    # Copy PDF into dist/html if already built
    pdf_link_html = ""
    apunte_pdf = REPO_ROOT / "apunte.pdf"
    if apunte_pdf.exists():
        shutil.copy2(apunte_pdf, out_dir / "apunte.pdf")
        pdf_link_html = '<a class="btn-secondary" href="apunte.pdf" download>📄 Descargar PDF</a>'

    def render_page(page_title: str, active_slug: str | None, main_content: str) -> str:
        return (
            base_tpl
            .replace("{{PAGE_TITLE}}", _esc(page_title))
            .replace("{{BOOK_TITLE}}", _esc(book.title))
            .replace("{{BOOK_EDITION}}", _esc(book.edition))
            .replace("{{SIDEBAR_TOC}}", _build_sidebar_toc(book, active_slug))
            .replace("{{MAIN_CONTENT}}", main_content)
        )

    # Render each chapter
    all_search: list[dict] = []
    for idx, ch in enumerate(book.chapters):
        prev_ch = book.chapters[idx - 1] if idx > 0 else None
        next_ch = book.chapters[idx + 1] if idx + 1 < len(book.chapters) else None
        main_html = _build_chapter_main(ch, prev_ch, next_ch)
        page_html = render_page(ch.display_title, ch.slug, main_html)
        (out_dir / ch.filename).write_text(page_html, encoding="utf-8")
        all_search.extend(ch.search_entries)

    # Render cover / index.html
    cards: list[str] = []
    for ch in book.chapters:
        kicker = f"Unidad {ch.number}" if ch.number is not None else "Sección"
        n_exec = ch.html_body.count("code-executable")
        meta = f"{n_exec} ejemplos ejecutables" if n_exec > 0 else f"{len(ch.sections)} secciones" if ch.sections else "Información"
        cards.append(
            f'<a class="unit-card" href="{ch.filename}">'
            f'<div class="unit-card-num">{_esc(kicker)}</div>'
            f'<div class="unit-card-title">{_esc(ch.title)}</div>'
            f'<div class="unit-card-meta">{_esc(meta)}</div>'
            f"</a>"
        )

    first_url = book.chapters[0].filename if book.chapters else "#"
    index_main = (
        index_tpl
        .replace("{{BOOK_EDITION}}", _esc(book.edition))
        .replace("{{BOOK_TITLE}}", _esc(book.title))
        .replace("{{BOOK_SUBTITLE}}", _esc(book.subtitle))
        .replace("{{FIRST_CHAPTER_URL}}", _esc(first_url))
        .replace("{{PDF_DOWNLOAD_LINK}}", pdf_link_html)
        .replace("{{CHAPTER_CARDS}}", "\n".join(cards))
    )
    (out_dir / "index.html").write_text(render_page("Inicio", None, index_main), encoding="utf-8")

    # Write search index and Pyodide VFS bundle
    (assets_dir / "search-index.json").write_text(
        json.dumps(all_search, ensure_ascii=False), encoding="utf-8"
    )
    vfs = _build_vfs_bundle(REPO_ROOT)
    (assets_dir / "vfs.json").write_text(
        json.dumps(vfs, ensure_ascii=False), encoding="utf-8"
    )

    print(f"4/4 ¡Versión HTML lista en {out_dir}! ({len(all_search)} secciones indexadas, {len(vfs)} archivos en VFS)")
    return book


def build_pdf(use_docker: bool = False) -> None:
    if not use_docker and shutil.which("xelatex"):
        print("Compilando PDF con XeLaTeX local (make pdf)...")
        subprocess.run(["make", "apunte.pdf", "ejercicios.pdf"], cwd=REPO_ROOT, check=True)
        return

    if shutil.which("docker"):
        check = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if check.returncode == 0:
            print("Compilando PDF con Docker (texlive/texlive:latest)...")
            subprocess.run(
                [
                    "docker", "run", "--rm",
                    "-v", f"{REPO_ROOT}:/work",
                    "-w", "/work",
                    "texlive/texlive:latest",
                    "make", "apunte.pdf", "ejercicios.pdf",
                ],
                check=True,
            )
            return

    raise RuntimeError(
        "No se encontró `xelatex` en el PATH ni un daemon de Docker en ejecución.\n"
        "Opciones para generar el PDF:\n"
        "  1) Instalar TeX Live / MacTeX (con xelatex, polyglossia, pgfplots, mdframed, extract, menukeys) y correr `make pdf`\n"
        "  2) Iniciar Docker Desktop y correr `make pdf-docker` (usa la imagen oficial `texlive/texlive:latest`)."
    )


def serve_html(out_dir: Path, port: int = 8000) -> None:
    if not (out_dir / "index.html").exists():
        build_html(out_dir)

    os.chdir(out_dir)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), QuietHandler) as httpd:
        print(f"Servidor local corriendo en http://127.0.0.1:{port}/  (Ctrl+C para detener)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor detenido.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compilador de Apunte Algo I (LaTeX -> PDF y HTML interactivo)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_html = sub.add_parser("html", help="Generar la versión HTML interactiva")
    p_html.add_argument("--out", default="dist/html", help="Directorio de salida (default: dist/html)")
    p_html.add_argument(
        "--tikz-engine",
        choices=["auto", "native", "xelatex", "docker"],
        default="auto",
        help="Motor para diagramas TikZ (default: auto)",
    )

    p_pdf = sub.add_parser("pdf", help="Generar apunte.pdf y ejercicios.pdf")
    p_pdf.add_argument("--docker", action="store_true", help="Usar contenedor Docker texlive/texlive")

    p_all = sub.add_parser("all", help="Generar versión PDF y versión HTML interactiva")
    p_all.add_argument("--out", default="dist/html", help="Directorio de salida HTML")
    p_all.add_argument("--docker", action="store_true", help="Usar Docker para PDF")
    p_all.add_argument("--tikz-engine", choices=["auto", "native", "xelatex", "docker"], default="auto")

    p_serve = sub.add_parser("serve", help="Levantar servidor HTTP local para probar el HTML")
    p_serve.add_argument("--out", default="dist/html", help="Directorio HTML a servir")
    p_serve.add_argument("--port", type=int, default=8000, help="Puerto HTTP (default: 8000)")

    sub.add_parser("clean", help="Limpiar archivos generados de HTML")

    args = parser.parse_args()

    if args.cmd == "html":
        build_html(REPO_ROOT / args.out, tikz_engine=args.tikz_engine)
    elif args.cmd == "pdf":
        build_pdf(use_docker=args.docker)
    elif args.cmd == "all":
        build_pdf(use_docker=args.docker)
        build_html(REPO_ROOT / args.out, tikz_engine=args.tikz_engine)
    elif args.cmd == "serve":
        serve_html(REPO_ROOT / args.out, port=args.port)
    elif args.cmd == "clean":
        dist_dir = REPO_ROOT / "dist"
        if dist_dir.exists():
            shutil.rmtree(dist_dir)
            print("Eliminado dist/")


if __name__ == "__main__":
    main()
