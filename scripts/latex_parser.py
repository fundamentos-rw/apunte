"""LaTeX-to-HTML compiler tailored for the FIUBA Algoritmos y Programación I book.

Reads apunte.tex and its included chapter .tex files without requiring edits to
chapter LaTeX content, and produces semantic HTML, TOC metadata, cross-reference
maps, interactive Python code blocks, and a client-side search index.
"""

from __future__ import annotations

import base64
import html
import json
import keyword
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from scripts.tikz_renderer import (
    render_sorting_step_svg,
    render_stack_heap_svg,
    render_tikzpicture,
)


PYTHON_KEYWORDS = set(keyword.kwlist) | {"None", "True", "False"}
PYTHON_BUILTINS = {
    "abs", "all", "any", "bool", "chr", "dict", "dir", "divmod", "enumerate",
    "filter", "float", "format", "help", "id", "input", "int", "isinstance",
    "issubclass", "iter", "len", "list", "map", "max", "min", "next", "object",
    "open", "ord", "pow", "print", "range", "repr", "reversed", "round", "set",
    "slice", "sorted", "str", "sum", "super", "tuple", "type", "zip",
    "Exception", "ValueError", "TypeError", "IndexError", "KeyError",
    "ZeroDivisionError", "FileNotFoundError", "IOError", "StopIteration",
    "AttributeError", "RuntimeError", "AssertionError", "NameError",
}


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return text or "seccion"


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _strip_comments(tex: str) -> str:
    """Remove LaTeX % comments while preserving verbatim/code environments and \\%."""
    code_envs = (
        "codigo-python", "codigo-python-sn", "codigo-python-sn-small",
        "codigo-nohl", "codigo-nohl-sn", "lstlisting", "verbatim",
    )
    env_pat = re.compile(
        r"(\\begin\{(?:" + "|".join(re.escape(e) for e in code_envs) + r")\}(?:\[[^\]]*\])?.*?\\end\{(?:"
        + "|".join(re.escape(e) for e in code_envs) + r")\})",
        re.S,
    )
    out: list[str] = []
    pos = 0
    for m in env_pat.finditer(tex):
        out.append(_strip_comments_plain(tex[pos : m.start()]))
        out.append(m.group(1))
        pos = m.end()
    out.append(_strip_comments_plain(tex[pos:]))
    return "".join(out)


def _strip_comments_plain(text: str) -> str:
    lines: list[str] = []
    for line in text.splitlines(keepends=True):
        # Walk line avoiding \verb|...| and \lstinline|...| and \%
        i = 0
        n = len(line)
        cut = n
        while i < n:
            ch = line[i]
            if ch == "\\" and i + 1 < n:
                if line.startswith(r"\verb", i):
                    j = i + 5
                    if j < n and line[j] == "*":
                        j += 1
                    if j < n:
                        delim = line[j]
                        end = line.find(delim, j + 1)
                        i = end + 1 if end != -1 else n
                        continue
                if line.startswith(r"\lstinline", i):
                    j = i + 10
                    if j < n and line[j] == "[":
                        end_b = line.find("]", j)
                        j = end_b + 1 if end_b != -1 else j
                    if j < n:
                        delim = line[j]
                        if delim == "{":
                            end = line.find("}", j + 1)
                        else:
                            end = line.find(delim, j + 1)
                        i = end + 1 if end != -1 else n
                        continue
                i += 2
                continue
            if ch == "%":
                cut = i
                break
            i += 1
        if cut < n:
            # Keep newline unless comment is right at end of line without leading whitespace-only
            prefix = line[:cut]
            if prefix.strip() == "":
                # Pure comment line: drop completely so we don't accidentally split paragraphs
                continue
            lines.append(prefix.rstrip() + "\n")
        else:
            lines.append(line)
    return "".join(lines)


def _read_balanced(text: str, pos: int, open_ch: str = "{", close_ch: str = "}") -> tuple[str, int]:
    """Read balanced {...} starting at pos (where text[pos] == open_ch). Returns (inner, next_pos)."""
    if pos >= len(text) or text[pos] != open_ch:
        return "", pos
    depth = 0
    i = pos
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[pos + 1 : i], i + 1
        i += 1
    return text[pos + 1 :], len(text)


def _find_matching_end(text: str, start: int, env_name: str) -> tuple[int, int]:
    """Find matching \\end{env_name} handling nested \\begin{env_name}. Returns (end_start, end_after)."""
    begin_pat = re.compile(r"\\(begin|end)\{" + re.escape(env_name) + r"\}")
    depth = 1
    for m in begin_pat.finditer(text, start):
        if m.group(1) == "begin":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return m.start(), m.end()
    return len(text), len(text)


# ---------------------------------------------------------------------------
# Python syntax highlighter (matching apunte.tex listings palette)
# ---------------------------------------------------------------------------
_PY_TOKEN_RE = re.compile(
    r'(?P<comment>#[^\n]*)'
    r'|(?P<tstring>"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\')'
    r'|(?P<string>[furbFURB]{0,2}(?:"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'))'
    r'|(?P<number>\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b)'
    r'|(?P<ident>\b[A-Za-z_]\w*\b)'
)


def _highlight_python_plain(code: str) -> str:
    """Highlight plain Python text (no LaTeX listing escapes)."""
    out: list[str] = []
    pos = 0
    for m in _PY_TOKEN_RE.finditer(code):
        if m.start() > pos:
            out.append(_esc(code[pos : m.start()]))
        kind = m.lastgroup
        val = m.group(0)
        if kind == "comment":
            out.append(f'<span class="tok-cm">{_esc(val)}</span>')
        elif kind in ("string", "tstring"):
            out.append(f'<span class="tok-str">{_esc(val)}</span>')
        elif kind == "number":
            out.append(f'<span class="tok-num">{_esc(val)}</span>')
        elif kind == "ident":
            if val in PYTHON_KEYWORDS:
                out.append(f'<span class="tok-kw">{_esc(val)}</span>')
            elif val in PYTHON_BUILTINS:
                out.append(f'<span class="tok-bi">{_esc(val)}</span>')
            else:
                out.append(_esc(val))
        pos = m.end()
    if pos < len(code):
        out.append(_esc(code[pos:]))
    return "".join(out)


def _render_listing_escape(inner: str) -> str:
    """Render (~...~) escape inside a listing block."""
    inner = inner.strip()
    m = re.fullmatch(r"\\circled\{([^}]*)\}", inner)
    if m:
        return f'<span class="circled-badge">{_esc(m.group(1))}</span>'
    m = re.fullmatch(r"\\tikzmark\{([^}]*)\}", inner)
    if m:
        return f'<span class="tikzmark-anchor" data-tikzmark="{_esc(m.group(1))}"></span>'
    if inner in (r"\$", "$"):
        return '<span class="tok-prompt">$</span>'
    if r"\leftarrow" in inner:
        return "←"
    if r"\rightarrow" in inner or r"\ra" in inner:
        return "→"
    # Fallback: strip math dollars
    return _esc(inner.replace("$", ""))


def _highlight_python_line(line: str, is_repl: bool, highlight: bool = True) -> str:
    """Highlight one line of a listing block with (@...@), (^...^), (~...~) support."""
    # Check if line is an error block marker or starts with >>> / ...
    prefix_html = ""
    rest = line
    if is_repl:
        if rest.startswith(">>> "):
            prefix_html = '<span class="tok-prompt">&gt;&gt;&gt; </span>'
            rest = rest[4:]
        elif rest == ">>>":
            return '<span class="tok-prompt">&gt;&gt;&gt;</span>'
        elif rest.startswith("... "):
            prefix_html = '<span class="tok-prompt">... </span>'
            rest = rest[4:]
        elif rest == "...":
            return '<span class="tok-prompt">...</span>'
        else:
            # Output line inside a REPL block (may still contain (^...^), (@...@), (~...~))
            return _render_marked_segment(rest, highlight=False)

    return prefix_html + _render_marked_segment(rest, highlight=highlight)


def _render_marked_segment(text: str, highlight: bool = True) -> str:
    pat = re.compile(r"\(@(.*?)@\)|\(\^(.*?)\^\)|\(~(.*?)~\)", re.S)
    out: list[str] = []
    pos = 0
    for m in pat.finditer(text):
        if m.start() > pos:
            chunk = text[pos : m.start()]
            out.append(_highlight_python_plain(chunk) if highlight else _esc(chunk))
        if m.group(1) is not None:
            inner = _highlight_python_plain(m.group(1)) if highlight else _esc(m.group(1))
            out.append(f'<strong class="code-hl">{inner}</strong>')
        elif m.group(2) is not None:
            out.append(f'<span class="code-err">{_esc(m.group(2))}</span>')
        elif m.group(3) is not None:
            out.append(_render_listing_escape(m.group(3)))
        pos = m.end()
    if pos < len(text):
        tail = text[pos:]
        out.append(_highlight_python_plain(tail) if highlight else _esc(tail))
    return "".join(out)


def _format_code_display(raw_code: str, highlight: bool = True, numbered: bool = False) -> tuple[str, bool]:
    """Render listing code to HTML lines. Returns (html_inner, is_repl)."""
    # First handle multi-line (^...^) error spans by wrapping each line inside them
    def _split_multiline_err(m: re.Match) -> str:
        inner = m.group(1)
        if "\n" not in inner:
            return m.group(0)
        return "\n".join(f"(^{l}^)" for l in inner.split("\n"))

    code = re.sub(r"\(\^(.*?)\^\)", _split_multiline_err, raw_code, flags=re.S)
    # Also handle multi-line (@...@)
    def _split_multiline_hl(m: re.Match) -> str:
        inner = m.group(1)
        if "\n" not in inner:
            return m.group(0)
        return "\n".join(f"(@{l}@)" for l in inner.split("\n"))

    code = re.sub(r"\(@(.*?)@\)", _split_multiline_hl, code, flags=re.S)

    lines = code.splitlines()
    # Trim leading/trailing empty lines
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()

    is_repl = highlight and any(l.startswith(">>>") for l in lines)

    rendered_lines: list[str] = []
    for idx, line in enumerate(lines, 1):
        hl_line = _highlight_python_line(line, is_repl=is_repl, highlight=highlight)
        if numbered:
            rendered_lines.append(
                f'<span class="code-line"><span class="line-no">{idx}</span>'
                f'<span class="line-text">{hl_line}</span></span>'
            )
        else:
            rendered_lines.append(f'<span class="code-line"><span class="line-text">{hl_line}</span></span>')

    return "".join(rendered_lines), is_repl


def _extract_runnable_code(raw_code: str, is_repl: bool) -> str:
    """Clean listing markup and extract executable Python statements."""
    # Remove (~...~) escapes (like (~ \circled{1} ~) or (~ $\leftarrow$ ~))
    clean = re.sub(r"\s*\(~.*?~\)", "", raw_code, flags=re.S)
    # Unwrap (@...@) and (^...^)
    clean = re.sub(r"\(@(.*?)@\)", r"\1", clean, flags=re.S)
    clean = re.sub(r"\(\^(.*?)\^\)", r"\1", clean, flags=re.S)

    lines = clean.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()

    if not is_repl:
        # Dedent common leading spaces (some inline snippets in soluciones are indented 4 spaces)
        non_empty = [l for l in lines if l.strip()]
        if non_empty:
            min_indent = min(len(l) - len(l.lstrip(" ")) for l in non_empty)
            if min_indent > 0:
                lines = [l[min_indent:] if len(l) >= min_indent else l for l in lines]
        return "\n".join(lines)

    # REPL mode: keep >>> and ... lines (and indented continuation lines right after >>> ...:)
    stmts: list[str] = []
    in_block = False
    for l in lines:
        if l.startswith(">>> "):
            s = l[4:]
            stmts.append(s)
            in_block = s.rstrip().endswith(":")
        elif l == ">>>":
            stmts.append("")
            in_block = False
        elif l.startswith("... "):
            stmts.append(l[4:])
            in_block = True
        elif l == "...":
            stmts.append("")
            in_block = False
        elif in_block and (l.startswith("\t") or l.startswith("    ")):
            stmts.append(l.replace("\t", "    "))
        else:
            in_block = False
    return "\n".join(stmts).strip()


def _is_executable_python(raw_code: str, runnable: str, is_repl: bool, in_ref_python: bool) -> bool:
    """Decide whether a Python code block should get interactive Run/Edit buttons."""
    if in_ref_python:
        return False
    if r"\tikzmark" in raw_code:
        return False
    if not runnable.strip():
        return False
    # Placeholder angle-bracket syntax like <expresión>, <cuerpo>, <condición>, <archivo>
    if re.search(r"<[a-záéíóúñA-Z0-9 _-]+>", runnable):
        return False
    # Explicit pseudo-code ellipsis lines like `    ...` or `while ...:`
    if re.search(r"(?:^|\s)\.\.\.(?::|\s|$)", runnable, re.M):
        return False
    # Infinite loop examples in sabias_que ("while True: print(...)") shouldn't freeze the browser tab!
    if re.search(r"\bwhile\s+(?:True|1)\s*:", runnable) and "break" not in runnable and "return" not in runnable:
        return False
    # Ensure the extracted code is syntactically valid Python 3 (excludes incomplete comment-only skeletons)
    try:
        compile(runnable, "<apunte>", "exec")
    except SyntaxError:
        return False
    return True


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------
@dataclass
class SectionItem:
    level: int  # 2 = section, 3 = subsection
    number: str
    title: str
    anchor: str


@dataclass
class ChapterDoc:
    filename: str
    slug: str
    number: int | None  # None for Prólogo, Licencia y Copyright
    title: str
    display_title: str
    html_body: str = ""
    sections: list[SectionItem] = field(default_factory=list)
    footnotes: list[tuple[int, str]] = field(default_factory=list)
    search_entries: list[dict] = field(default_factory=list)


@dataclass
class BookData:
    title: str
    subtitle: str
    edition: str
    chapters: list[ChapterDoc]
    labels: dict[str, tuple[str, str, str]]  # label -> (slug, anchor, display_num)
    graphics_map: dict[str, str]


# ---------------------------------------------------------------------------
# Parser state per chapter
# ---------------------------------------------------------------------------
class ChapterCompiler:
    def __init__(
        self,
        repo_root: Path,
        chapter_slug: str,
        chapter_num: int | None,
        graphics_map: dict[str, str],
        labels: dict[str, tuple[str, str, str]],
        tikz_engine: str = "auto",
        tikz_cache: Path | None = None,
    ):
        self.repo_root = repo_root
        self.slug = chapter_slug
        self.chap_num = chapter_num
        self.graphics_map = graphics_map
        self.labels = labels
        self.tikz_engine = tikz_engine
        self.tikz_cache = tikz_cache

        self.sec_num = 0
        self.subsec_num = 0
        self.in_subappendix = False
        self.appendix_idx = 0

        self.counters: dict[str, int] = {
            "definicion": 0,
            "ejemplo": 0,
            "problema": 0,
            "ejercicio": 0,
            "ejerciciof": 0,
            "problemac": 0,
            "ejercicioc": 0,
            "figure": 0,
            "codigo": 0,
            "equation": 0,
        }
        self.current_ref_num = str(chapter_num or "")
        self.current_ref_anchor = "top"
        self.sections: list[SectionItem] = []
        self.footnotes: list[tuple[int, str]] = []
        self.used_anchors: set[str] = set()
        self.code_block_idx = 0
        self.in_ref_python = False
        self.macros: dict[str, str] = {}
        self.tikz_defs: list[str] = []
        self.chapter_title = ""
        self.chapter_starred = False

    def _unique_anchor(self, base: str) -> str:
        s = slugify(base)
        if s not in self.used_anchors:
            self.used_anchors.add(s)
            return s
        i = 2
        while f"{s}-{i}" in self.used_anchors:
            i += 1
        ans = f"{s}-{i}"
        self.used_anchors.add(ans)
        return ans

    def _sec_prefix(self) -> str:
        c = str(self.chap_num) if self.chap_num is not None else ""
        if self.in_subappendix:
            letter = chr(ord("A") + max(self.appendix_idx - 1, 0))
            return f"{c}.{letter}" if c else letter
        return f"{c}.{self.sec_num}" if c else str(self.sec_num)

    def _register_label(self, label: str, anchor: str | None = None, num: str | None = None) -> None:
        self.labels[label] = (
            self.slug,
            anchor or self.current_ref_anchor,
            num or self.current_ref_num,
        )

    # ------------------------------------------------------------------
    # Preprocessing: inputs, local macros, tikzmark overlays
    # ------------------------------------------------------------------
    def _preprocess(self, tex: str) -> str:
        tex = _strip_comments(tex)

        # Expand \input{...}
        def _repl_input(m: re.Match) -> str:
            target = m.group(1).strip()
            p = self.repo_root / (target if target.endswith(".tex") else f"{target}.tex")
            if p.exists():
                return _strip_comments(p.read_text(encoding="utf-8"))
            return ""

        tex = re.sub(r"\\input\{([^}]+)\}", _repl_input, tex)

        # Capture & strip zero-arg \newcommand{\foo}{...}
        out = []
        pos = 0
        while True:
            m = re.search(r"\\(?:re)?newcommand\{\\([a-zA-Z]+)\}(?:\[\d+\])?\{", tex[pos:])
            if not m:
                out.append(tex[pos:])
                break
            out.append(tex[pos : pos + m.start()])
            name = m.group(1)
            brace_pos = pos + m.end() - 1
            body, next_pos = _read_balanced(tex, brace_pos)
            if "[" not in m.group(0):
                self.macros[name] = body
            pos = next_pos
        tex = "".join(out)

        # Expand captured local macros (e.g. \tablaComparacion, \tablaOperadoresLogicos, \currentframe)
        for name, body in self.macros.items():
            if name == "currentframe":
                # Keep marker for stack/heap rendering and tables
                tex = re.sub(r"\\currentframe\b\s*", "CURRENTFRAME_MARK ", tex)
            else:
                tex = re.sub(r"\\" + re.escape(name) + r"\b", lambda _: body, tex)

        # Capture & strip \tikzset{...} and \def\elements{...}
        out = []
        pos = 0
        while True:
            m = re.search(r"\\tikzset\{", tex[pos:])
            if not m:
                out.append(tex[pos:])
                break
            out.append(tex[pos : pos + m.start()])
            brace_pos = pos + m.end() - 1
            inner, next_pos = _read_balanced(tex, brace_pos)
            self.tikz_defs.append(r"\tikzset{" + inner + "}")
            pos = next_pos
        tex = "".join(out)

        tex = re.sub(r"\\def\\elements\{[^}]*\}", "", tex)
        tex = re.sub(r"\\edef\\myindent\{\\the\\parindent\}", "", tex)
        tex = re.sub(r"\\setlength\{\\parindent\}\{\\myindent\}", "", tex)
        tex = re.sub(r"\\extractionlabel\{[^}]*\}", "", tex)
        tex = re.sub(r"\\addcontentsline\{[^}]*\}\{[^}]*\}\{[^}]*\}", "", tex)
        tex = re.sub(r"\\(newpage|clearpage|leavevmode|centering)\b", "", tex)

        # Pre-convert the 3 tikzmark overlay patterns into clean placeholders
        self._placeholders: dict[str, str] = {}
        tex = self._extract_sorting_overlays(tex)
        tex = self._extract_stack_heap_overlays(tex)
        tex = self._extract_flow_arrow_overlays(tex)
        return tex

    def _put_placeholder(self, html_str: str) -> str:
        key = f"@@PH{len(self._placeholders)}@@"
        self._placeholders[key] = html_str
        return f"\n\n{key}\n\n"

    def _extract_sorting_overlays(self, tex: str) -> str:
        """Convert 19_ordenamiento.tex array tabular + description + overlay tikzpicture."""
        pat = re.compile(
            r"(?:\\hspace\{[^}]*\}\s*)?"
            r"\\begin\{tabular\}\[c\]\{\|c(?:\|c)+\|\}(.*?)\\end\{tabular\}"
            r"(?:\s*\\hspace\{[^}]*\}\s*\\begin\{tabular\}\{p\{[^}]*\}\}(.*?)\\end\{tabular\})?"
            r"(?:\s*\\\\)?"
            r"\s*\\begin\{tikzpicture\}\[overlay,remember picture\](.*?)\\end\{tikzpicture\}",
            re.S,
        )

        def _repl(m: re.Match) -> str:
            arr_body, desc_body, tikz_body = m.group(1), m.group(2) or "", m.group(3)
            # Extract cell values like `3\tikzmark{0}`
            cleaned = arr_body.replace(r"\hline", "").replace("\\\\", "").strip()
            cells = [re.sub(r"\\tikzmark\{[^}]*\}", "", c).strip() for c in cleaned.split("&")]
            cells = [c for c in cells if c != ""]

            marks = [int(x) for x in re.findall(r"arraymark=\{(\d+)\}", tikz_body)]
            swaps = [(int(a), int(b)) for a, b in re.findall(r"arrayswap=\{(\d+)\}\{(\d+)\}", tikz_body)]
            done = [int(x) for x in re.findall(r"arraydone=\{(\d+)\}", tikz_body)]

            svg = render_sorting_step_svg(cells, marks, swaps, done)
            desc_html = ""
            if desc_body.strip():
                desc_html = f'<div class="sort-step-desc">{self._render_inline(desc_body.strip())}</div>'
            block = f'<div class="sort-step"><div class="sort-step-array">{svg}</div>{desc_html}</div>'
            return self._put_placeholder(block)

        return pat.sub(_repl, tex)

    def _extract_stack_heap_overlays(self, tex: str) -> str:
        """Convert 18_Modelo_de_ejecucion.tex stack-frame + heap tikzmark diagrams."""
        pat = re.compile(
            r"\\verb\|([^|]*)\|\s*\\hspace\{[^}]*\}\s*"
            r"\\begin\{tabular\}\{r\|l\|\|l\|\}(.*?)\\end\{tabular\}"
            r"((?:\s*\\tikz\[overlay,remember picture\][^\n]*)+)",
            re.S,
        )

        def _repl(m: re.Match) -> str:
            stmt = m.group(1).strip()
            tab_body = m.group(2)
            rows = [r.strip() for r in tab_body.split(r"\\") if "&" in r]
            frames: list[tuple[bool, str, str]] = []
            heap_vals: list[str] = []
            shared = r"\multirow" in tab_body

            for row in rows:
                cols = row.split("&")
                if len(cols) < 3:
                    continue
                is_curr = "CURRENTFRAME_MARK" in cols[0]
                fname_m = re.search(r"\\verb\|([^|]*)\|", cols[0])
                vname_m = re.search(r"\\verb\|([^|]*)\|", cols[1])
                fname = fname_m.group(1).strip() if fname_m else cols[0].strip()
                vname = vname_m.group(1).strip() if vname_m else cols[1].strip()
                frames.append((is_curr, fname, vname))
                # Extract heap value from 3rd column (last \verb|...|)
                h_matches = re.findall(r"\\verb\|([^|]*)\|", cols[2])
                h_text = "".join(h_matches).strip()
                if h_text:
                    heap_vals.append(h_text)

            svg = render_stack_heap_svg(stmt, frames, heap_vals, shared_heap=shared)
            return self._put_placeholder(f'<div class="tikz-diagram stack-diagram">{svg}</div>')

        return pat.sub(_repl, tex)

    def _extract_flow_arrow_overlays(self, tex: str) -> str:
        """Attach 5_ciclos.tex tikzmark curved arrows onto the preceding code block."""
        pat = re.compile(
            r"\\begin\{codigo-python-sn\}((?:(?!\\end\{codigo-python-sn\}).)*?)\\end\{codigo-python-sn\}\s*"
            r"\\tikz\[overlay,remember picture\]\s*\\draw[^\n]*\n?"
            r"\s*\(\$\(([^.)]+)[^)]*\)\$\)\s*to\[[^\]]*\]\s*\(\$\(([^.)]+)[^)]*\)\$\);",
            re.S,
        )

        def _repl(m: re.Match) -> str:
            code_raw, src_id, dst_id = m.group(1), m.group(2).strip(), m.group(3).strip()
            block_html = self._render_code_block(
                code_raw,
                highlight=True,
                numbered=False,
                arrows=[(src_id, dst_id)],
            )
            return self._put_placeholder(block_html)

        return pat.sub(_repl, tex)

    # ------------------------------------------------------------------
    # Main compilation entry point
    # ------------------------------------------------------------------
    def compile(self, raw_tex: str) -> ChapterDoc:
        tex = self._preprocess(raw_tex)

        # Extract \chapter, \chapter*, or \chapter[short]{long}
        cm = re.search(r"\\chapter(\*?)(?:\[[^\]]*\])?\{", tex)
        if cm:
            self.chapter_starred = cm.group(1) == "*"
            title_raw, end_pos = _read_balanced(tex, cm.end() - 1)
            self.chapter_title = self._render_plain_text(title_raw)
            tex = tex[: cm.start()] + tex[end_pos:]
            # Check for immediate \label after \chapter
            lm = re.match(r"\s*\\label\{([^}]+)\}", tex)
            if lm:
                self._register_label(lm.group(1), "top", str(self.chap_num or ""))
                tex = tex[lm.end() :]

        html_body = self._render_blocks(tex)

        # Substitute placeholders
        for key, val in self._placeholders.items():
            html_body = html_body.replace(f"<p>{key}</p>", val).replace(key, val)

        display_title = (
            f"Unidad {self.chap_num}: {self.chapter_title}"
            if self.chap_num is not None
            else self.chapter_title
        )

        # Build search index entries for this chapter
        search_entries = self._build_search_entries(html_body, display_title)

        return ChapterDoc(
            filename=f"{self.slug}.html",
            slug=self.slug,
            number=self.chap_num,
            title=self.chapter_title,
            display_title=display_title,
            html_body=html_body,
            sections=self.sections,
            footnotes=self.footnotes,
            search_entries=search_entries,
        )

    def _build_search_entries(self, html_body: str, display_title: str) -> list[dict]:
        """Split chapter HTML by section headings into compact search index entries."""
        entries: list[dict] = []
        # Split on <h2 ... id="...">
        parts = re.split(r'(<h2\s+id="([^"]+)"[^>]*>.*?</h2>)', html_body, flags=re.S)
        # Intro before first h2
        intro_text = self._html_to_plain(parts[0])[:600]
        if intro_text:
            entries.append({
                "title": display_title,
                "chapter": display_title,
                "url": f"{self.slug}.html",
                "text": intro_text,
            })
        i = 1
        while i + 2 < len(parts):
            h_html = parts[i]
            anchor = parts[i + 1]
            body = parts[i + 2]
            sec_title = self._html_to_plain(h_html)
            sec_text = self._html_to_plain(body)[:900]
            entries.append({
                "title": sec_title,
                "chapter": display_title,
                "url": f"{self.slug}.html#{anchor}",
                "text": sec_text,
            })
            i += 3
        return entries

    @staticmethod
    def _html_to_plain(s: str) -> str:
        s = re.sub(r"<svg[\s\S]*?</svg>", " ", s)
        s = re.sub(r'<a class="heading-link"[^>]*>.*?</a>', "", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = html.unescape(s)
        s = re.sub(r"\s+", " ", s).strip()
        return s

    # ------------------------------------------------------------------
    # Block-level parser
    # ------------------------------------------------------------------
    _BLOCK_CMD_RE = re.compile(
        r"\\(section|subsection)\*?(?:\[[^\]]*\])?\{|"
        r"\\begin\{([^}]+)\}|"
        r"\\(problemac|ejercicioc)\{|"
        r"\\lstinputlisting(?:\[[^\]]*\])?\{|"
        r"\\tituloCodigo\{|"
        r"\\label\{|"
        r"\\\["
    )

    def _render_blocks(self, text: str) -> str:
        out: list[str] = []
        pos = 0
        n = len(text)
        pending_text: list[str] = []

        def flush_paragraphs() -> None:
            nonlocal pending_text
            chunk = "".join(pending_text)
            pending_text = []
            if not chunk.strip():
                return
            for para in re.split(r"\n\s*\n", chunk):
                p = para.strip()
                if not p:
                    continue
                if re.fullmatch(r"@@PH\d+@@", p):
                    out.append(p)
                    continue
                # Standalone \includegraphics or \centerline
                rendered = self._render_inline(p)
                if rendered.strip():
                    # Don't wrap pure block elements in <p>
                    if re.fullmatch(r"\s*<(?:div|figure|table|hr|h[2-5]|ul|ol|blockquote)[\s\S]*</(?:div|figure|table|h[2-5]|ul|ol|blockquote)>\s*", rendered):
                        out.append(rendered)
                    else:
                        out.append(f"<p>{rendered}</p>")

        while pos < n:
            m = self._BLOCK_CMD_RE.search(text, pos)
            if not m:
                pending_text.append(text[pos:])
                break

            if m.start() > pos:
                pending_text.append(text[pos : m.start()])

            tok = m.group(0)

            # Display math \[ ... \]
            if tok == r"\[":
                flush_paragraphs()
                end = text.find(r"\]", m.end())
                if end == -1:
                    end = n
                math_src = text[m.end() : end].strip()
                out.append(self._render_display_math(math_src))
                pos = end + 2
                continue

            # Standalone \label{...}
            if tok == r"\label{":
                lbl, next_pos = _read_balanced(text, m.end() - 1)
                self._register_label(lbl.strip())
                pos = next_pos
                continue

            # \section / \subsection
            if m.group(1) in ("section", "subsection"):
                flush_paragraphs()
                kind = m.group(1)
                starred = tok.startswith(f"\\{kind}*")
                raw_title, next_pos = _read_balanced(text, m.end() - 1)
                # Check optional immediate \label{...}
                lm = re.match(r"\s*\\label\{([^}]+)\}", text[next_pos:])
                label_name = None
                if lm:
                    label_name = lm.group(1).strip()
                    next_pos += lm.end()

                title_html = self._render_inline(raw_title)
                title_plain = self._html_to_plain(title_html)

                if kind == "section":
                    if not starred:
                        if self.in_subappendix:
                            self.appendix_idx += 1
                        else:
                            self.sec_num += 1
                        self.subsec_num = 0
                        for k in ("definicion", "ejemplo", "problema", "ejercicio", "ejerciciof"):
                            self.counters[k] = 0
                        num = self._sec_prefix()
                        prefix = f"Apéndice {num}" if self.in_subappendix else num
                        anchor = self._unique_anchor(f"{num}-{title_plain}")
                        self.current_ref_num = num
                        self.current_ref_anchor = anchor
                        self.sections.append(SectionItem(2, prefix, title_plain, anchor))
                        out.append(
                            f'<h2 id="{anchor}" class="sec-heading">'
                            f'<span class="sec-num">{_esc(prefix)}</span> {title_html}'
                            f'<a class="heading-link" href="#{anchor}" aria-label="Enlace permanente">#</a></h2>'
                        )
                    else:
                        anchor = self._unique_anchor(title_plain)
                        self.current_ref_anchor = anchor
                        self.sections.append(SectionItem(2, "", title_plain, anchor))
                        out.append(
                            f'<h2 id="{anchor}" class="sec-heading">{title_html}'
                            f'<a class="heading-link" href="#{anchor}" aria-label="Enlace permanente">#</a></h2>'
                        )
                else:
                    if not starred:
                        self.subsec_num += 1
                        num = f"{self._sec_prefix()}.{self.subsec_num}"
                        anchor = self._unique_anchor(f"{num}-{title_plain}")
                        self.current_ref_num = num
                        self.current_ref_anchor = anchor
                        self.sections.append(SectionItem(3, num, title_plain, anchor))
                        out.append(
                            f'<h3 id="{anchor}" class="subsec-heading">'
                            f'<span class="sec-num">{_esc(num)}</span> {title_html}'
                            f'<a class="heading-link" href="#{anchor}" aria-label="Enlace permanente">#</a></h3>'
                        )
                    else:
                        anchor = self._unique_anchor(title_plain)
                        self.current_ref_anchor = anchor
                        self.sections.append(SectionItem(3, "", title_plain, anchor))
                        out.append(
                            f'<h3 id="{anchor}" class="subsec-heading">{title_html}'
                            f'<a class="heading-link" href="#{anchor}" aria-label="Enlace permanente">#</a></h3>'
                        )
                if label_name:
                    self._register_label(label_name, anchor, self.current_ref_num)
                pos = next_pos
                continue

            # \problemac{...} or \ejercicioc{...} (command form)
            if m.group(3) in ("problemac", "ejercicioc"):
                flush_paragraphs()
                env = m.group(3)
                body, next_pos = _read_balanced(text, m.end() - 1)
                out.append(self._render_theorem_env(env, body))
                pos = next_pos
                continue

            # \lstinputlisting[...]{path}
            if tok.startswith(r"\lstinputlisting"):
                flush_paragraphs()
                fpath_raw, next_pos = _read_balanced(text, m.end() - 1)
                fpath = self.repo_root / fpath_raw.strip()
                if fpath.exists():
                    raw_code = fpath.read_text(encoding="utf-8", errors="replace")
                else:
                    raw_code = f"# Archivo no encontrado: {fpath_raw}"
                out.append(
                    self._render_code_block(
                        raw_code,
                        highlight=True,
                        numbered=True,
                        filename=fpath.name,
                    )
                )
                pos = next_pos
                continue

            # \tituloCodigo{...}
            if tok == r"\tituloCodigo{":
                flush_paragraphs()
                inner, next_pos = _read_balanced(text, m.end() - 1)
                out.append(f'<div class="codigo-banner">{self._render_inline(inner)}</div>')
                pos = next_pos
                continue

            # \begin{env}...\end{env}
            env_name = m.group(2)
            env_start = m.end()
            end_start, end_after = _find_matching_end(text, env_start, env_name)
            env_body = text[env_start:end_start]

            # Handle consecutive minipages as a flex row
            if env_name == "minipage":
                flush_paragraphs()
                minis = [env_body]
                scan = end_after
                while True:
                    nm = re.match(r"(?:\s|\\hfill|\\hspace\{[^}]*\})*\\begin\{minipage\}", text[scan:])
                    if not nm:
                        break
                    m_start = scan + nm.end()
                    m_end_s, m_end_a = _find_matching_end(text, m_start, "minipage")
                    minis.append(text[m_start:m_end_s])
                    scan = m_end_a
                cols_html = []
                for mb in minis:
                    # Strip optional [t]{width} or {width}
                    mb = re.sub(r"^\s*(?:\[[^\]]*\])?\{[^}]*\}", "", mb, count=1)
                    mb = re.sub(r"^\s*\\raggedright\b", "", mb)
                    cols_html.append(f'<div class="minipage-col">{self._render_blocks(mb)}</div>')
                cls = "minipage-row" if len(minis) > 1 else "minipage-single"
                out.append(f'<div class="{cls}">' + "".join(cols_html) + "</div>")
                pos = scan
                continue

            flush_paragraphs()
            out.append(self._render_environment(env_name, env_body))
            pos = end_after

        flush_paragraphs()
        return "\n".join(out)

    # ------------------------------------------------------------------
    # Environments
    # ------------------------------------------------------------------
    def _render_environment(self, env: str, body: str) -> str:
        # Code environments
        if env in ("codigo-python", "codigo-python-sn", "codigo-python-sn-small"):
            if body.startswith("["):
                _, next_i = _read_balanced(body, 0, "[", "]")
                body = body[next_i:]
            numbered = env == "codigo-python"
            small = env == "codigo-python-sn-small"
            return self._render_code_block(body, highlight=True, numbered=numbered, small=small)

        if env in ("codigo-nohl", "codigo-nohl-sn", "verbatim"):
            if env != "verbatim" and body.startswith("["):
                _, next_i = _read_balanced(body, 0, "[", "]")
                body = body[next_i:]
            numbered = env == "codigo-nohl"
            return self._render_code_block(body, highlight=False, numbered=numbered)

        if env == "lstlisting":
            opts = ""
            if body.startswith("["):
                opts, next_i = _read_balanced(body, 0, "[", "]")
                body = body[next_i:]
            numbered = "numbers=none" not in opts
            return self._render_code_block(body, highlight=True, numbered=numbered)

        # Callout boxes (exact apunte.tex visual environments)
        if env == "observacion":
            return f'<aside class="box box-observacion">{self._render_blocks(body)}</aside>'

        if env == "sabias_que":
            icon = self.graphics_map.get("graficos/lamparita", "assets/graficos/lamparita.svg")
            return (
                '<aside class="box box-sabias-que">'
                f'<div class="box-header"><img class="box-icon" src="{icon}" alt="" aria-hidden="true">'
                '<span>Sabías que…</span></div>'
                f'<div class="box-body">{self._render_blocks(body)}</div>'
                '</aside>'
            )

        if env == "atencion":
            icon = self.graphics_map.get("graficos/atencion", "assets/graficos/atencion.svg")
            return (
                '<aside class="box box-atencion">'
                f'<div class="box-header"><img class="box-icon" src="{icon}" alt="" aria-hidden="true">'
                '<span>Atención</span></div>'
                f'<div class="box-body">{self._render_blocks(body)}</div>'
                '</aside>'
            )

        if env == "referencia_python":
            icon = self.graphics_map.get("graficos/logo-python", "assets/graficos/logo-python.svg")
            prev = self.in_ref_python
            self.in_ref_python = True
            inner = self._render_blocks(body)
            self.in_ref_python = prev
            return (
                '<aside class="box box-referencia">'
                '<div class="box-header box-header-split">'
                '<span>Referencia Python</span>'
                f'<img class="box-icon-py" src="{icon}" alt="Python"></div>'
                f'<div class="box-body">{inner}</div>'
                '</aside>'
            )

        if env == "sintaxis":
            title_raw, next_i = _read_balanced(body, 0)
            rest = body[next_i:]
            return (
                '<div class="sintaxis-block">'
                f'<div class="sintaxis-title">{self._render_inline(title_raw)}</div>'
                f'<div class="sintaxis-body">{self._render_blocks(rest)}</div>'
                '</div>'
            )

        # Code float: \begin{codigo}{archivo.py}{Descripción}
        if env == "codigo":
            fname_raw, i1 = _read_balanced(body, 0)
            desc_raw, i2 = _read_balanced(body, i1)
            rest = body[i2:]
            self.counters["codigo"] += 1
            num = f"{self.chap_num}.{self.counters['codigo']}" if self.chap_num is not None else str(self.counters["codigo"])
            anchor = self._unique_anchor(f"codigo-{num}")
            self.current_ref_num = num
            self.current_ref_anchor = anchor
            # Extract any \label{...} inside
            for lm in re.finditer(r"\\label\{([^}]+)\}", rest):
                self._register_label(lm.group(1).strip(), anchor, num)
            rest = re.sub(r"\\label\{[^}]+\}", "", rest)
            fname_clean = self._render_plain_text(fname_raw)
            desc_html = self._render_inline(desc_raw)
            return (
                f'<figure id="{anchor}" class="codigo-float">'
                f'<figcaption class="codigo-caption">'
                f'<strong>Código {_esc(num)}:</strong> '
                f'<code class="codigo-filename">{_esc(fname_clean)}</code><strong>:</strong> {desc_html}'
                f'</figcaption>'
                f'<div class="codigo-float-body">{self._render_blocks(rest)}</div>'
                f'</figure>'
            )

        # Theorem-like environments
        if env in ("definicion", "ejemplo", "problema", "ejercicio", "ejerciciof", "problemac", "ejercicioc"):
            return self._render_theorem_env(env, body)

        if env == "solucion":
            opt = "Solución"
            if body.startswith("["):
                opt_raw, next_i = _read_balanced(body, 0, "[", "]")
                opt = self._render_plain_text(opt_raw)
                body = body[next_i:]
            body = re.sub(r"^\s*\\hfill\\break\b", "", body)
            inner = self._render_blocks(body)
            return f'<div class="env-solucion"><div class="solucion-label">{_esc(opt)}.</div>{inner}</div>'

        if env == "nota":
            return f'<div class="env-nota"><span class="nota-label">Nota.</span> {self._render_blocks(body)}</div>'

        # Subappendices
        if env == "subappendices":
            prev = self.in_subappendix
            self.in_subappendix = True
            inner = self._render_blocks(body)
            self.in_subappendix = prev
            return f'<section class="subappendices">{inner}</section>'

        # Figures
        if env in ("figure", "figure*"):
            # Strip placement option [htb], [h!t], etc.
            if body.startswith("["):
                _, next_i = _read_balanced(body, 0, "[", "]")
                body = body[next_i:]
            cap_html = ""
            cm = re.search(r"\\caption\{", body)
            lbls = re.findall(r"\\label\{([^}]+)\}", body)
            body = re.sub(r"\\label\{[^}]+\}", "", body)

            anchor = None
            num = ""
            if cm:
                cap_raw, cap_end = _read_balanced(body, cm.end() - 1)
                body = body[: cm.start()] + body[cap_end:]
                self.counters["figure"] += 1
                num = f"{self.chap_num}.{self.counters['figure']}" if self.chap_num is not None else str(self.counters["figure"])
                anchor = self._unique_anchor(f"figura-{num}")
                self.current_ref_num = num
                self.current_ref_anchor = anchor
                cap_html = f'<figcaption><strong>Figura {_esc(num)}:</strong> {self._render_inline(cap_raw)}</figcaption>'

            for lbl in lbls:
                self._register_label(lbl.strip(), anchor or self.current_ref_anchor, num or self.current_ref_num)

            id_attr = f' id="{anchor}"' if anchor else ""
            return f'<figure{id_attr} class="book-figure">{self._render_blocks(body)}{cap_html}</figure>'

        # TikZ diagrams
        if env == "tikzpicture":
            full_tikz = f"\\begin{{tikzpicture}}{body}\\end{{tikzpicture}}"
            return render_tikzpicture(
                full_tikz,
                engine=self.tikz_engine,
                cache_dir=self.tikz_cache,
                extra_defs="\n".join(self.tikz_defs),
            )

        # Lists
        if env in ("itemize", "enumerate", "partes", "description"):
            return self._render_list(env, body)

        # Tables
        if env in ("tabular", "longtable"):
            return self._render_table(env, body)

        # Math display environments
        if env in ("align*", "equation", "displaymath"):
            lbls = re.findall(r"\\label\{([^}]+)\}", body)
            clean_math = re.sub(r"\\label\{[^}]+\}", "", body).strip()
            eq_num = None
            anchor = None
            if env == "equation":
                self.counters["equation"] += 1
                eq_num = f"{self.chap_num}.{self.counters['equation']}" if self.chap_num else str(self.counters["equation"])
                anchor = self._unique_anchor(f"eq-{eq_num}")
                for lbl in lbls:
                    self._register_label(lbl.strip(), anchor, eq_num)
            if env == "align*":
                clean_math = f"\\begin{{aligned}}\n{clean_math}\n\\end{{aligned}}"
            return self._render_display_math(clean_math, eq_num=eq_num, anchor=anchor)

        if env == "center":
            return f'<div class="center-block">{self._render_blocks(body)}</div>'

        if env == "quote":
            return f'<blockquote class="book-quote">{self._render_blocks(body)}</blockquote>'

        # Generic fallback
        return f'<div class="env-{_esc(env)}">{self._render_blocks(body)}</div>'

    def _render_theorem_env(self, env: str, body: str) -> str:
        # Optional title [Title]
        opt_title = ""
        if body.startswith("["):
            opt_raw, next_i = _read_balanced(body, 0, "[", "]")
            opt_title = self._render_inline(opt_raw)
            body = body[next_i:]

        self.counters[env] += 1
        if env in ("problemac", "ejercicioc"):
            num = f"{self.chap_num}.{self.counters[env]}" if self.chap_num is not None else str(self.counters[env])
        else:
            num = f"{self._sec_prefix()}.{self.counters[env]}"

        labels_map = {
            "definicion": "Definición",
            "ejemplo": "Ejemplo",
            "problema": "Problema",
            "problemac": "Problema",
            "ejercicio": "Ejercicio",
            "ejercicioc": "Ejercicio",
            "ejerciciof": "",
        }
        kind_label = labels_map[env]
        anchor = self._unique_anchor(f"{env}-{num}")
        self.current_ref_num = num
        self.current_ref_anchor = anchor

        # Check immediate \label
        for lm in re.finditer(r"\\label\{([^}]+)\}", body):
            self._register_label(lm.group(1).strip(), anchor, num)
        body = re.sub(r"\\label\{[^}]+\}", "", body)

        # Check if marked \dificil right at start
        is_hard = False
        if re.match(r"^\s*\$?\\dificil\$?", body):
            is_hard = True
            body = re.sub(r"^\s*\$?\\dificil\$?\s*", "", body, count=1)

        head_parts = []
        if kind_label:
            head_parts.append(f"{kind_label} {num}")
        else:
            head_parts.append(num)
        if opt_title:
            head_parts.append(f"({opt_title})")
        hard_badge = ' <span class="dificil-star" title="Ejercicio difícil (opcional)">★</span>' if is_hard else ""

        css_kind = env.rstrip("cf") if env in ("problemac", "ejercicioc", "ejerciciof") else env
        return (
            f'<div id="{anchor}" class="thm-box thm-{css_kind}">'
            f'<div class="thm-head"><strong>{" ".join(head_parts)}.</strong>{hard_badge}</div>'
            f'<div class="thm-body">{self._render_blocks(body)}</div>'
            f'</div>'
        )

    def _render_code_block(
        self,
        raw_code: str,
        highlight: bool = True,
        numbered: bool = False,
        small: bool = False,
        filename: str = "",
        arrows: list[tuple[str, str]] | None = None,
    ) -> str:
        self.code_block_idx += 1
        block_id = f"{self.slug}-code-{self.code_block_idx}"
        code_html, is_repl = _format_code_display(raw_code, highlight=highlight, numbered=numbered)
        runnable = _extract_runnable_code(raw_code, is_repl=is_repl) if highlight else ""
        executable = highlight and _is_executable_python(raw_code, runnable, is_repl, self.in_ref_python)

        classes = ["code-block"]
        if numbered:
            classes.append("code-numbered")
        if small:
            classes.append("code-small")
        if not highlight:
            classes.append("code-nohl")
        if executable:
            classes.append("code-executable")
        if arrows:
            classes.append("code-has-arrows")

        arrows_attr = ""
        if arrows:
            arrows_attr = f" data-tikz-arrows='{_esc(json.dumps(arrows))}'"

        if executable:
            b64 = base64.b64encode(runnable.encode("utf-8")).decode("ascii")
            mode = "repl" if is_repl else "script"
            mode_label = "Python (interactivo)" if is_repl else (filename or "Python")
            toolbar = (
                '<div class="code-toolbar">'
                f'<span class="code-lang">{_esc(mode_label)}</span>'
                '<div class="code-actions">'
                '<button type="button" class="btn-code btn-run" title="Ejecutar en Python (Ctrl+Enter)">▶ Ejecutar</button>'
                '<button type="button" class="btn-code btn-edit" title="Editar código">✎ Editar</button>'
                '<button type="button" class="btn-code btn-copy" title="Copiar código">Copiar</button>'
                '</div></div>'
            )
            data_attrs = f' data-code-b64="{b64}" data-mode="{mode}" data-filename="{_esc(filename)}"'
            output_area = '<div class="code-output" hidden></div>'
        else:
            copy_text = runnable if highlight else re.sub(r"\(~.*?~\)|\(@|@\)|\(\^|\^\)", "", raw_code).strip()
            b64 = base64.b64encode(copy_text.encode("utf-8")).decode("ascii")
            toolbar = (
                '<div class="code-toolbar code-toolbar-subtle">'
                f'<span class="code-lang">{_esc(filename) if filename else ""}</span>'
                '<div class="code-actions">'
                '<button type="button" class="btn-code btn-copy" title="Copiar">Copiar</button>'
                '</div></div>'
                if (not self.in_ref_python and not arrows and len(copy_text) > 12)
                else ""
            )
            data_attrs = f' data-code-b64="{b64}"'
            output_area = ""

        return (
            f'<div id="{block_id}" class="{" ".join(classes)}"{data_attrs}{arrows_attr}>'
            f'{toolbar}'
            f'<div class="code-pre-wrap"><pre><code>{code_html}</code></pre></div>'
            f'{output_area}'
            f'</div>'
        )

    def _render_list(self, env: str, body: str) -> str:
        # Strip optional [noitemsep] / [label=...]
        if body.startswith("["):
            _, next_i = _read_balanced(body, 0, "[", "]")
            body = body[next_i:]

        # Split top-level \item respecting nested \begin{...}...\end{...}
        items: list[tuple[str | None, str]] = []
        depth = 0
        pos = 0
        cur_start: int | None = None
        cur_opt: str | None = None
        token_re = re.compile(r"\\begin\{[^}]+\}|\\end\{[^}]+\}|\\item(?:\[[^\]]*\])?")
        for m in token_re.finditer(body):
            tok = m.group(0)
            if tok.startswith(r"\begin{"):
                depth += 1
            elif tok.startswith(r"\end{"):
                depth = max(0, depth - 1)
            elif tok.startswith(r"\item") and depth == 0:
                if cur_start is not None:
                    items.append((cur_opt, body[cur_start : m.start()]))
                cur_opt = tok[6:-1] if tok.startswith(r"\item[") else None
                cur_start = m.end()
        if cur_start is not None:
            items.append((cur_opt, body[cur_start:]))

        if env == "description":
            rows = []
            for opt, content in items:
                dt = f"<dt>{self._render_inline(opt or '')}</dt>"
                dd = f"<dd>{self._render_blocks(content)}</dd>"
                rows.append(dt + dd)
            return f'<dl class="book-dl">{"".join(rows)}</dl>'

        tag = "ol" if env in ("enumerate", "partes") else "ul"
        cls = "list-partes" if env == "partes" else f"book-{tag}"
        lis = []
        for opt, content in items:
            inner = self._render_blocks(content)
            # Unwrap single <p>...</p> for cleaner list items
            single_p = re.fullmatch(r"<p>([\s\S]*)</p>", inner.strip())
            if single_p and "<p>" not in single_p.group(1):
                inner = single_p.group(1)
            if opt is not None:
                lis.append(f'<li><strong>{self._render_inline(opt)}</strong> {inner}</li>')
            else:
                lis.append(f"<li>{inner}</li>")
        return f'<{tag} class="{cls}">' + "".join(lis) + f"</{tag}>"

    def _render_table(self, env: str, body: str) -> str:
        # Optional [c]/[t]/[b] placement
        if body.startswith("["):
            _, next_i = _read_balanced(body, 0, "[", "]")
            body = body[next_i:]
        col_spec, next_i = _read_balanced(body, 0)
        rest = body[next_i:]

        # Parse column alignments from col_spec
        aligns: list[str] = []
        has_vlines = "|" in col_spec
        i = 0
        while i < len(col_spec):
            ch = col_spec[i]
            if ch in ("l", "c", "r"):
                aligns.append({"l": "left", "c": "center", "r": "right"}[ch])
                i += 1
            elif ch in ("p", "m", "b") and i + 1 < len(col_spec) and col_spec[i + 1] == "{":
                _, i = _read_balanced(col_spec, i + 1)
                aligns.append("left")
            elif ch == "@" and i + 1 < len(col_spec) and col_spec[i + 1] == "{":
                _, i = _read_balanced(col_spec, i + 1)
            else:
                i += 1

        # Clean longtable header directives
        rest = re.sub(r"\\(?:endhead|endfirsthead|endfoot|endlastfoot)\b", "", rest)

        # Split rows on \\ (not inside nested braces/code)
        raw_rows = re.split(r"\\\\(?:\[[^\]]*\])?", rest)
        html_rows: list[str] = []
        row_idx = 0
        for r in raw_rows:
            has_top_hline = r"\hline" in r or r"\cline" in r
            r_clean = re.sub(r"\\hline\b|\\cline\{[^}]*\}", "", r).strip()
            if not r_clean:
                continue
            # Split cells on unescaped &
            cells = self._split_table_cells(r_clean)
            tds: list[str] = []
            col_i = 0
            for cell in cells:
                cell = cell.strip()
                colspan = 1
                align = aligns[col_i] if col_i < len(aligns) else "left"

                # \multicolumn{n}{spec}{content}
                mcm = re.match(r"^\\multicolumn\{(\d+)\}\{([^}]*)\}\{(.*)\}$", cell, re.S)
                if mcm:
                    colspan = int(mcm.group(1))
                    mspec = mcm.group(2)
                    if "c" in mspec:
                        align = "center"
                    elif "r" in mspec:
                        align = "right"
                    else:
                        align = "left"
                    cell = mcm.group(3)

                cell = cell.replace("CURRENTFRAME_MARK", "▸ ")
                cell_html = self._render_inline(cell)
                tag = "th" if (row_idx == 0 and (r"\bf" in cell or r"\textbf" in cell or has_top_hline)) else "td"
                cs_attr = f' colspan="{colspan}"' if colspan > 1 else ""
                tds.append(f'<{tag}{cs_attr} style="text-align:{align}">{cell_html}</{tag}>')
                col_i += colspan

            tr_cls = ' class="row-border-top"' if has_top_hline and row_idx > 0 else ""
            html_rows.append(f"<tr{tr_cls}>" + "".join(tds) + "</tr>")
            row_idx += 1

        tbl_cls = "book-table table-grid" if has_vlines else "book-table"
        return f'<div class="table-wrap"><table class="{tbl_cls}"><tbody>' + "".join(html_rows) + "</tbody></table></div>"

    @staticmethod
    def _split_table_cells(row: str) -> list[str]:
        cells: list[str] = []
        buf: list[str] = []
        depth = 0
        i = 0
        n = len(row)
        while i < n:
            ch = row[i]
            if ch == "\\" and i + 1 < n:
                if row.startswith(r"\verb", i):
                    j = i + 5 + (1 if i + 5 < n and row[i + 5] == "*" else 0)
                    if j < n:
                        end = row.find(row[j], j + 1)
                        end = end + 1 if end != -1 else n
                        buf.append(row[i:end])
                        i = end
                        continue
                if row.startswith(r"\lstinline", i):
                    j = i + 10
                    if j < n and row[j] == "[":
                        eb = row.find("]", j)
                        j = eb + 1 if eb != -1 else j
                    if j < n:
                        d = row[j]
                        end = row.find("}" if d == "{" else d, j + 1)
                        end = end + 1 if end != -1 else n
                        buf.append(row[i:end])
                        i = end
                        continue
                buf.append(row[i : i + 2])
                i += 2
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth = max(0, depth - 1)
            elif ch == "&" and depth == 0:
                cells.append("".join(buf))
                buf = []
                i += 1
                continue
            buf.append(ch)
            i += 1
        cells.append("".join(buf))
        return cells

    def _render_display_math(self, math_src: str, eq_num: str | None = None, anchor: str | None = None) -> str:
        math_src = math_src.replace(r"\ra", r"\rightarrow")
        id_attr = f' id="{anchor}"' if anchor else ""
        num_html = f'<span class="eq-num">({_esc(eq_num)})</span>' if eq_num else ""
        return f'<div{id_attr} class="math-display"><span class="katex-display-src">{_esc(math_src)}</span>{num_html}</div>'

    # ------------------------------------------------------------------
    # Inline LaTeX parser
    # ------------------------------------------------------------------
    def _render_plain_text(self, text: str) -> str:
        return self._html_to_plain(self._render_inline(text))

    def _render_inline(self, text: str) -> str:
        """Convert inline LaTeX text into HTML, safely handling code/math/commands."""
        out: list[str] = []
        i = 0
        n = len(text)

        while i < n:
            ch = text[i]

            # Inline math $...$
            if ch == "$":
                # Check $$...$$
                if i + 1 < n and text[i + 1] == "$":
                    end = text.find("$$", i + 2)
                    if end != -1:
                        out.append(self._render_display_math(text[i + 2 : end].strip()))
                        i = end + 2
                        continue
                end = i + 1
                while end < n:
                    if text[end] == "\\" and end + 1 < n:
                        end += 2
                        continue
                    if text[end] == "$":
                        break
                    end += 1
                if end < n:
                    math_src = text[i + 1 : end].strip()
                    if math_src == r"\dificil":
                        out.append('<span class="dificil-star" title="Ejercicio difícil">★</span>')
                    else:
                        math_src = re.sub(r"\\ra\b", r"\\rightarrow", math_src)
                        out.append(f'<span class="katex-inline-src">{_esc(math_src)}</span>')
                    i = end + 1
                    continue

            # Short inline code |...| (from \lstMakeShortInline|)
            if ch == "|":
                end = text.find("|", i + 1)
                if end != -1 and "\n\n" not in text[i + 1 : end]:
                    code_txt = text[i + 1 : end]
                    out.append(f'<code class="inline-code">{_highlight_python_plain(code_txt)}</code>')
                    i = end + 1
                    continue

            # Non-breaking space ~
            if ch == "~":
                out.append("&nbsp;")
                i += 1
                continue

            # Dashes --- and --
            if ch == "-":
                if text.startswith("---", i):
                    out.append("—")
                    i += 3
                    continue
                if text.startswith("--", i):
                    out.append("–")
                    i += 2
                    continue

            # Group { ... } (handles {\bf ...}, {\it ...}, {\tt ...}, {\em ...}, {\small ...})
            if ch == "{":
                inner, next_i = _read_balanced(text, i)
                m = re.match(r"^\s*\\(bf|bfseries|it|em|tt|ttfamily|small|footnotesize|tiny|normalsize|noindent)\b\s*", inner)
                if m:
                    cmd = m.group(1)
                    rest = inner[m.end() :]
                    if cmd in ("bf", "bfseries"):
                        out.append(f"<strong>{self._render_inline(rest)}</strong>")
                    elif cmd in ("it", "em"):
                        out.append(f"<em>{self._render_inline(rest)}</em>")
                    elif cmd in ("tt", "ttfamily"):
                        out.append(f'<code class="inline-tt">{self._render_inline(rest)}</code>')
                    elif cmd in ("small", "footnotesize", "tiny"):
                        out.append(f'<span class="text-small">{self._render_inline(rest)}</span>')
                    else:
                        out.append(self._render_inline(rest))
                else:
                    out.append(self._render_inline(inner))
                i = next_i
                continue

            # Backslash commands
            if ch == "\\" and i + 1 < n:
                nxt = text[i + 1]

                # Line break \\
                if nxt == "\\":
                    i += 2
                    if i < n and text[i] == "[":
                        _, i = _read_balanced(text, i, "[", "]")
                    out.append("<br>")
                    continue

                # Escaped punctuation / spacing
                if nxt in ("_", "%", "#", "&", "$", "{", "}"):
                    out.append(_esc(nxt))
                    i += 2
                    continue
                if nxt in (" ", ",", ";", "!"):
                    out.append(" " if nxt == " " else "&thinsp;")
                    i += 2
                    continue
                if nxt in ("@", "-", "/"):
                    i += 2
                    continue
                # Accents like \'o, \`a, \^o, \~n, \"u
                if nxt in ("'", "`", "^", "~", '"') and i + 2 < n:
                    acc_map = {
                        "'": {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú", "A": "Á", "E": "É", "I": "Í", "O": "Ó", "U": "Ú"},
                        "`": {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù"},
                        "^": {"a": "â", "e": "ê", "i": "î", "o": "ô", "u": "û"},
                        "~": {"n": "ñ", "N": "Ñ", "a": "ã", "o": "õ"},
                        '"': {"u": "ü", "U": "Ü", "a": "ä", "e": "ë", "i": "ï", "o": "ö"},
                    }
                    base_ch = text[i + 2]
                    if base_ch == "{":
                        b_in, next_i = _read_balanced(text, i + 2)
                        out.append(acc_map.get(nxt, {}).get(b_in, b_in))
                        i = next_i
                    else:
                        out.append(acc_map.get(nxt, {}).get(base_ch, base_ch))
                        i += 3
                    continue

                # Named command \cmd
                cm = re.match(r"\\([a-zA-Z@]+)", text[i:])
                if cm:
                    cmd = cm.group(1)
                    j = i + len(cm.group(0))
                    res, next_i = self._handle_inline_cmd(cmd, text, j)
                    out.append(res)
                    i = next_i
                    continue

            # Regular character
            out.append(_esc(ch))
            i += 1

        return "".join(out)

    def _handle_inline_cmd(self, cmd: str, text: str, j: int) -> tuple[str, int]:
        n = len(text)

        # \verb|...| / \lstinline[...]|...|
        if cmd in ("verb", "lstinline"):
            if cmd == "verb" and j < n and text[j] == "*":
                j += 1
            if cmd == "lstinline" and j < n and text[j] == "[":
                _, j = _read_balanced(text, j, "[", "]")
            if j < n:
                delim = text[j]
                if delim == "{":
                    code_txt, next_i = _read_balanced(text, j)
                else:
                    end = text.find(delim, j + 1)
                    if end == -1:
                        code_txt, next_i = text[j + 1 :], n
                    else:
                        code_txt, next_i = text[j + 1 : end], end + 1
                if cmd == "lstinline":
                    return f'<code class="inline-code">{_highlight_python_plain(code_txt)}</code>', next_i
                return f'<code class="inline-verb">{_esc(code_txt)}</code>', next_i
            return "", j

        # Single-argument formatting commands
        if cmd in ("emph", "textit", "textbf", "texttt", "enquote", "centerline"):
            while j < n and text[j] == " ":
                j += 1
            arg, next_i = _read_balanced(text, j)
            inner = self._render_inline(arg)
            if cmd in ("emph", "textit"):
                return f"<em>{inner}</em>", next_i
            if cmd == "textbf":
                return f"<strong>{inner}</strong>", next_i
            if cmd == "texttt":
                return f'<code class="inline-tt">{inner}</code>', next_i
            if cmd == "enquote":
                return f"«{inner}»", next_i
            if cmd == "centerline":
                return f'<div class="center-block">{inner}</div>', next_i

        if cmd == "textsuperscript":
            arg, next_i = _read_balanced(text, j)
            return f"<sup>{self._render_inline(arg)}</sup>", next_i

        # Links & URLs
        if cmd == "url":
            arg, next_i = _read_balanced(text, j)
            clean_url = arg.replace(r"\_", "_").replace(r"\%", "%").strip()
            return f'<a class="ext-link" href="{_esc(clean_url)}" target="_blank" rel="noopener">{_esc(clean_url)}</a>', next_i

        if cmd == "href":
            url_raw, k = _read_balanced(text, j)
            lbl_raw, next_i = _read_balanced(text, k)
            clean_url = url_raw.replace(r"\_", "_").strip()
            return f'<a class="ext-link" href="{_esc(clean_url)}" target="_blank" rel="noopener">{self._render_inline(lbl_raw)}</a>', next_i

        # Cross-references
        if cmd == "ref":
            arg, next_i = _read_balanced(text, j)
            return f"@@REF:{arg.strip()}@@", next_i

        if cmd == "label":
            arg, next_i = _read_balanced(text, j)
            self._register_label(arg.strip())
            return "", next_i

        # Footnotes
        if cmd == "footnote":
            arg, next_i = _read_balanced(text, j)
            fn_num = len(self.footnotes) + 1
            fn_html = self._render_inline(arg.strip())
            self.footnotes.append((fn_num, fn_html))
            return (
                f'<sup class="fn-ref" id="fnref-{fn_num}">'
                f'<a href="#fn-{fn_num}" title="Ver nota al pie {fn_num}">{fn_num}</a></sup>'
            ), next_i

        # Graphics
        if cmd == "includegraphics":
            opts = ""
            if j < n and text[j] == "[":
                opts, j = _read_balanced(text, j, "[", "]")
            arg, next_i = _read_balanced(text, j)
            key = arg.strip()
            src = self.graphics_map.get(key, f"assets/{key}.png")
            style_parts = []
            cls = "book-img"
            if "graficos/cc/" in key:
                cls = "cc-icon"
            elif "bmp" in key:
                cls = "book-img img-pixelated"
            hm = re.search(r"height=([0-9.]+)(cm|ex|em)", opts)
            if hm:
                val, unit = hm.group(1), hm.group(2)
                if unit == "cm":
                    style_parts.append(f"height:{float(val)*36:.0f}px")
                else:
                    style_parts.append(f"height:{val}{unit}")
            wm = re.search(r"width=([0-9.]+)\\(?:text|line)width", opts)
            if wm:
                pct = min(100, int(float(wm.group(1)) * 100))
                style_parts.append(f"max-width:{pct}%")
            style_attr = f' style="{";".join(style_parts)}"' if style_parts else ""
            alt = Path(key).stem.replace("-", " ").replace("_", " ")
            return f'<img class="{cls}" src="{_esc(src)}" alt="{_esc(alt)}"{style_attr} loading="lazy">', next_i

        # Keyboard keys (\keys{Ctrl}, \keys{\cmdmac}, \keys{\backspace{}})
        if cmd == "keys":
            arg, next_i = _read_balanced(text, j)
            k = arg.strip()
            if r"\cmdmac" in k:
                k = "⌘ Cmd"
            elif r"\backspace" in k:
                k = "⌫ Backspace"
            return f'<kbd class="keycap">{_esc(k)}</kbd>', next_i

        # Circled numbers (\circled{1})
        if cmd == "circled":
            arg, next_i = _read_balanced(text, j)
            return f'<span class="circled-badge">{_esc(arg.strip())}</span>', next_i

        # Special symbols & spacing
        if cmd == "dificil":
            return '<span class="dificil-star" title="Ejercicio difícil">★</span>', j
        if cmd == "copyright":
            return "©", j
        if cmd in ("ldots", "dots"):
            return "…", j
        if cmd == "textbackslash":
            return "\\", j
        if cmd in ("rightarrow", "ra"):
            return "→", j
        if cmd == "leftarrow":
            return "←", j
        if cmd == "newline" or cmd == "break":
            return "<br>", j
        if cmd == "par":
            return "</p><p>", j
        if cmd in ("hspace", "vspace"):
            if j < n and text[j] == "*":
                j += 1
            _, next_i = _read_balanced(text, j)
            return (" " if cmd == "hspace" else ""), next_i
        if cmd == "makebox":
            while j < n and text[j] == "[":
                _, j = _read_balanced(text, j, "[", "]")
            arg, next_i = _read_balanced(text, j)
            return self._render_inline(arg), next_i
        if cmd == "raisebox":
            _, j = _read_balanced(text, j)
            arg, next_i = _read_balanced(text, j)
            return self._render_inline(arg), next_i
        if cmd == "phantom":
            arg, next_i = _read_balanced(text, j)
            return f'<span style="visibility:hidden">{self._render_inline(arg)}</span>', next_i
        if cmd == "rowcolors":
            for _ in range(3):
                _, j = _read_balanced(text, j)
            return "", j
        if cmd in ("hfill", "noindent", "small", "footnotesize", "tiny", "normalsize", "bf", "bfseries", "it", "tt", "ttfamily", "raggedright", "medskipamount"):
            # Consume single trailing space after control word
            if j < n and text[j] == " ":
                j += 1
            return "", j

        # Escape sequences inside non-code text (e.g. \n, \r, \b, \xff in chapter 11 prose)
        if cmd in ("n", "r", "t", "b", "xff", "xd"):
            return _esc("\\" + cmd), j

        # Unknown command: if followed by {arg}, render its arg cleanly instead of leaking \cmd
        if j < n and text[j] == "{":
            arg, next_i = _read_balanced(text, j)
            return self._render_inline(arg), next_i
        return "", j


# ---------------------------------------------------------------------------
# Book-level orchestrator
# ---------------------------------------------------------------------------
def parse_book(
    repo_root: Path,
    graphics_map: dict[str, str],
    tikz_engine: str = "auto",
    tikz_cache: Path | None = None,
) -> BookData:
    apunte_tex = (repo_root / "apunte.tex").read_text(encoding="utf-8")

    # Strip \begin{extract}...\end{extract} (only for ejercicios.tex, not apunte)
    doc_start = apunte_tex.find(r"\begin{document}")
    doc_body = apunte_tex[doc_start:] if doc_start != -1 else apunte_tex
    doc_body = re.sub(r"\\begin\{extract\}.*?\\end\{extract\}", "", doc_body, flags=re.S)
    doc_body = _strip_comments(doc_body)

    # Extract title / edition
    title = "Algoritmos y Programación I"
    subtitle = "Aprendiendo a programar usando Python como herramienta"
    edition = "3ra edición"
    dm = re.search(r"\\date\{", doc_body)
    if dm:
        raw_ed, _ = _read_balanced(doc_body, dm.end() - 1)
        edition = re.sub(r"\\textsuperscript\{([^}]*)\}", r"\1", raw_ed).strip()

    includes = re.findall(r"\\include\{([^}]+)\}", doc_body)

    labels: dict[str, tuple[str, str, str]] = {}
    chapters: list[ChapterDoc] = []
    chap_counter = 0

    # Pass 1: compile all chapters & populate global labels
    for inc in includes:
        tex_path = repo_root / f"{inc}.tex"
        if not tex_path.exists():
            continue
        raw = tex_path.read_text(encoding="utf-8")
        is_starred = bool(re.search(r"\\chapter\*\{", raw))
        if not is_starred:
            chap_counter += 1
            c_num: int | None = chap_counter
        else:
            c_num = None

        slug = slugify(inc)
        compiler = ChapterCompiler(
            repo_root=repo_root,
            chapter_slug=slug,
            chapter_num=c_num,
            graphics_map=graphics_map,
            labels=labels,
            tikz_engine=tikz_engine,
            tikz_cache=tikz_cache,
        )
        doc = compiler.compile(raw)
        chapters.append(doc)

    # Pass 2: resolve all @@REF:label@@ cross-references across chapters
    ref_re = re.compile(r"@@REF:([^@]+)@@")
    for doc in chapters:
        def _resolve(m: re.Match) -> str:
            lbl = m.group(1).strip()
            if lbl in labels:
                target_slug, anchor, disp = labels[lbl]
                href = f"#{anchor}" if target_slug == doc.slug else f"{target_slug}.html#{anchor}"
                return f'<a class="xref" href="{href}">{_esc(disp)}</a>'
            return f'<span class="xref-missing" title="Referencia no encontrada: {_esc(lbl)}">[?]</span>'

        doc.html_body = ref_re.sub(_resolve, doc.html_body)
        doc.footnotes = [(n, ref_re.sub(_resolve, ft)) for n, ft in doc.footnotes]

    return BookData(
        title=title,
        subtitle=subtitle,
        edition=edition,
        chapters=chapters,
        labels=labels,
        graphics_map=graphics_map,
    )
