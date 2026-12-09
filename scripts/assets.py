"""Convert PDF graphics in graficos/ to crisp web assets (SVG for vector, PNG for raster)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _convert_with_pymupdf(pdf_path: Path, out_base: Path) -> Path:
    import pymupdf  # type: ignore

    doc = pymupdf.open(str(pdf_path))
    page = doc[0]
    imgs = page.get_images(full=True)
    drawings = page.get_drawings()

    # Pure vector PDF -> SVG
    if len(imgs) == 0:
        svg_text = page.get_svg_image(text_as_path=True)
        out_path = out_base.with_suffix(".svg")
        out_path.write_text(svg_text, encoding="utf-8")
        doc.close()
        return out_path

    # Pure raster embedded image -> extract original crisp image or render high-DPI PNG
    if len(imgs) == 1 and len(drawings) == 0:
        xref = imgs[0][0]
        base_img = doc.extract_image(xref)
        if base_img and base_img.get("image"):
            ext = base_img.get("ext", "png").lower()
            if ext in ("png", "jpg", "jpeg", "webp"):
                out_path = out_base.with_suffix(f".{ext}")
                out_path.write_bytes(base_img["image"])
                doc.close()
                return out_path

    # Fallback: render crisp 2x PNG (ensure reasonable minimum size for tiny rects like 1x1)
    rect = page.rect
    scale = 2.0
    if max(rect.width, rect.height) < 50:
        scale = 200.0 / max(rect.width, rect.height, 1.0)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
    out_path = out_base.with_suffix(".png")
    pix.save(str(out_path))
    doc.close()
    return out_path


def _convert_with_cli(pdf_path: Path, out_base: Path) -> Path:
    """Fallback conversion using pdf2svg or pdftocairo if pymupdf is unavailable."""
    if shutil.which("pdf2svg"):
        out_path = out_base.with_suffix(".svg")
        subprocess.run(["pdf2svg", str(pdf_path), str(out_path)], check=True)
        return out_path
    if shutil.which("pdftocairo"):
        out_path = out_base.with_suffix(".svg")
        subprocess.run(["pdftocairo", "-svg", str(pdf_path), str(out_path)], check=True)
        return out_path
    if shutil.which("sips"):
        out_path = out_base.with_suffix(".png")
        subprocess.run(
            ["sips", "-s", "format", "png", str(pdf_path), "--out", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out_path
    raise RuntimeError(
        "No PDF-to-image converter available. Install pymupdf (`uv run --with pymupdf`), "
        "pdf2svg, or poppler (`pdftocairo`)."
    )


def convert_all_graphics(repo_root: Path, out_dir: Path) -> dict[str, str]:
    """Convert all PDFs under graficos/ into out_dir/assets/graficos/.

    Returns a mapping from LaTeX graphic key (e.g. 'graficos/turtle' and 'graficos/turtle.pdf')
    to the relative web asset path (e.g. 'assets/graficos/turtle.png').
    """
    src_root = repo_root / "graficos"
    dst_root = out_dir / "assets" / "graficos"
    dst_root.mkdir(parents=True, exist_ok=True)

    manifest_path = dst_root / ".manifest.json"
    manifest: dict[str, dict[str, str]] = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}

    has_pymupdf = False
    try:
        import pymupdf  # noqa: F401

        has_pymupdf = True
    except ImportError:
        has_pymupdf = False

    mapping: dict[str, str] = {}
    new_manifest: dict[str, dict[str, str]] = {}

    for pdf_path in sorted(src_root.rglob("*.pdf")):
        rel_pdf = pdf_path.relative_to(repo_root).as_posix()
        rel_no_ext = rel_pdf[:-4]
        rel_sub = pdf_path.relative_to(src_root)
        out_base = dst_root / rel_sub.with_suffix("")
        out_base.parent.mkdir(parents=True, exist_ok=True)

        sha = _file_sha256(pdf_path)
        cached = manifest.get(rel_pdf)
        if cached and cached.get("sha") == sha:
            cached_rel = cached["out"]
            if (out_dir / cached_rel).exists():
                mapping[rel_pdf] = cached_rel
                mapping[rel_no_ext] = cached_rel
                new_manifest[rel_pdf] = cached
                continue

        if has_pymupdf:
            out_path = _convert_with_pymupdf(pdf_path, out_base)
        else:
            out_path = _convert_with_cli(pdf_path, out_base)

        rel_out = out_path.relative_to(out_dir).as_posix()
        mapping[rel_pdf] = rel_out
        mapping[rel_no_ext] = rel_out
        new_manifest[rel_pdf] = {"sha": sha, "out": rel_out}

    manifest_path.write_text(json.dumps(new_manifest, indent=2), encoding="utf-8")
    return mapping
