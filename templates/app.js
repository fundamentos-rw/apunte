/* ==========================================================================
   Algoritmos y Programación I — Interactive Runtime
   Pyodide Python 3 Runner + KaTeX + TikZ Arrow Overlays + Search + Mobile UX
   ========================================================================== */

(function () {
  "use strict";

  const PYODIDE_CDN = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js";

  // ------------------------------------------------------------------------
  // Theme (Light / Dark)
  // ------------------------------------------------------------------------
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("apunte-theme");
  if (savedTheme === "dark" || savedTheme === "light") {
    root.setAttribute("data-theme", savedTheme);
  }

  function toggleTheme() {
    const cur = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const next = cur === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    localStorage.setItem("apunte-theme", next);
    updateThemeBtn();
  }

  function updateThemeBtn() {
    const btn = document.getElementById("theme-toggle");
    if (!btn) return;
    const isDark = root.getAttribute("data-theme") === "dark";
    btn.setAttribute("aria-label", isDark ? "Cambiar a modo claro" : "Cambiar a modo oscuro");
    btn.title = isDark ? "Modo claro" : "Modo oscuro";
    const icon = btn.querySelector(".theme-icon");
    if (icon) icon.textContent = isDark ? "☀️" : "🌙";
  }

  // ------------------------------------------------------------------------
  // Mobile Sidebar Drawer
  // ------------------------------------------------------------------------
  function setSidebarOpen(open) {
    document.body.classList.toggle("sidebar-open", open);
    const btn = document.getElementById("menu-toggle");
    if (btn) btn.setAttribute("aria-expanded", String(open));
  }

  // ------------------------------------------------------------------------
  // Base64 UTF-8 helper
  // ------------------------------------------------------------------------
  function decodeB64Utf8(b64) {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder("utf-8").decode(bytes);
  }

  // ------------------------------------------------------------------------
  // KaTeX Math Rendering
  // ------------------------------------------------------------------------
  function renderMath() {
    if (typeof window.katex === "undefined") return;
    document.querySelectorAll(".katex-inline-src").forEach((el) => {
      if (el.dataset.rendered) return;
      const src = el.textContent || "";
      try {
        window.katex.render(src, el, { displayMode: false, throwOnError: false });
        el.dataset.rendered = "1";
      } catch (_) {}
    });
    document.querySelectorAll(".katex-display-src").forEach((el) => {
      if (el.dataset.rendered) return;
      const src = el.textContent || "";
      try {
        window.katex.render(src, el, { displayMode: true, throwOnError: false });
        el.dataset.rendered = "1";
      } catch (_) {}
    });
  }

  // ------------------------------------------------------------------------
  // TikZ Overlay Curved Arrows on Code Blocks (Unit 5: break/continue/return)
  // ------------------------------------------------------------------------
  function renderTikzArrows() {
    document.querySelectorAll(".code-has-arrows[data-tikz-arrows]").forEach((block) => {
      const wrap = block.querySelector(".code-pre-wrap");
      if (!wrap) return;
      let existing = wrap.querySelector(".tikz-arrow-overlay");
      if (existing) existing.remove();

      let pairs = [];
      try {
        pairs = JSON.parse(block.getAttribute("data-tikz-arrows") || "[]");
      } catch (_) {
        return;
      }

      const wrapRect = wrap.getBoundingClientRect();
      if (wrapRect.width === 0 || wrapRect.height === 0) return;

      const svgNS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("class", "tikz-arrow-overlay");
      svg.setAttribute("width", String(wrap.scrollWidth));
      svg.setAttribute("height", String(wrap.scrollHeight));

      const defs = document.createElementNS(svgNS, "defs");
      const marker = document.createElementNS(svgNS, "marker");
      const mid = "flow-arr-" + block.id;
      marker.setAttribute("id", mid);
      marker.setAttribute("viewBox", "0 0 10 8");
      marker.setAttribute("refX", "9");
      marker.setAttribute("refY", "4");
      marker.setAttribute("markerWidth", "8");
      marker.setAttribute("markerHeight", "6.5");
      marker.setAttribute("orient", "auto");
      const mpath = document.createElementNS(svgNS, "path");
      mpath.setAttribute("d", "M 0 0.8 L 10 4 L 0 7.2 L 2.2 4 Z");
      mpath.setAttribute("fill", "currentColor");
      marker.appendChild(mpath);
      defs.appendChild(marker);
      svg.appendChild(defs);

      pairs.forEach(([srcName, dstName]) => {
        const a1 = wrap.querySelector(`.tikzmark-anchor[data-tikzmark="${srcName}"]`);
        const a2 = wrap.querySelector(`.tikzmark-anchor[data-tikzmark="${dstName}"]`);
        if (!a1 || !a2) return;
        const r1 = a1.getBoundingClientRect();
        const r2 = a2.getBoundingClientRect();
        const x1 = r1.right - wrapRect.left + wrap.scrollLeft + 6;
        const y1 = r1.top - wrapRect.top + wrap.scrollTop + r1.height / 2;
        const x2 = r2.right - wrapRect.left + wrap.scrollLeft + 6;
        const y2 = r2.top - wrapRect.top + wrap.scrollTop + r2.height / 2;
        const ctrlX = Math.max(x1, x2) + 46;

        const path = document.createElementNS(svgNS, "path");
        path.setAttribute("d", `M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${ctrlX.toFixed(1)} ${y1.toFixed(1)}, ${ctrlX.toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", "currentColor");
        path.setAttribute("stroke-width", "1.7");
        path.setAttribute("marker-end", `url(#${mid})`);
        svg.appendChild(path);
      });

      wrap.appendChild(svg);
    });
  }

  // ------------------------------------------------------------------------
  // Pyodide Python Engine (Lazy-loaded, shared session per page, VFS + input)
  // ------------------------------------------------------------------------
  let pyodidePromise = null;
  let pyodideInstance = null;

  function setPyStatus(state, label) {
    const dot = document.getElementById("py-status-dot");
    const txt = document.getElementById("py-status-text");
    if (dot) {
      dot.classList.remove("loading", "ready");
      if (state) dot.classList.add(state);
    }
    if (txt && label) txt.textContent = label;
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(new Error("No se pudo cargar Pyodide desde " + src));
      document.head.appendChild(s);
    });
  }

  const PY_BOOTSTRAP = `
import ast, builtins, io, json, os, sys, traceback

__book_ns__ = {"__name__": "__main__"}
__orig_input__ = builtins.input

def __mount_vfs__(vfs_json):
    files = json.loads(vfs_json)
    for rel_path, content in files.items():
        d = os.path.dirname(rel_path)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(rel_path, "w", encoding="utf-8") as f:
            f.write(content)
        # Also expose flat copy in cwd for simple open("ventas.csv") / import Punto
        base = os.path.basename(rel_path)
        if not os.path.exists(base):
            with open(base, "w", encoding="utf-8") as f:
                f.write(content)
    # Provide a sample archivo.txt for Chapter 11 examples
    if not os.path.exists("archivo.txt"):
        with open("archivo.txt", "w", encoding="utf-8") as f:
            f.write("Primera línea de prueba\\nSegunda línea de prueba\\nTercera línea de prueba\\n")
    if "." not in sys.path:
        sys.path.insert(0, ".")

def __reset_ns__():
    __book_ns__.clear()
    __book_ns__["__name__"] = "__main__"

def __run_snippet__(code, mode="script", prompt_fn=None):
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr

    def custom_input(prompt=""):
        if prompt_fn is None:
            raise RuntimeError("input() no está disponible en este entorno")
        val = prompt_fn(str(prompt))
        if val is None:
            raise EOFError("Entrada cancelada por el usuario")
        buf_out.write(f"{prompt}{val}\\n")
        return str(val)

    sys.stdout = buf_out
    sys.stderr = buf_err
    builtins.input = custom_input
    ok = True
    try:
        if mode == "repl":
            tree = ast.parse(code, "<apunte>", "exec")
            for node in tree.body:
                if isinstance(node, ast.Expr):
                    expr = ast.Expression(node.value)
                    ast.fix_missing_locations(expr)
                    val = eval(compile(expr, "<apunte>", "eval"), __book_ns__, __book_ns__)
                    if val is not None:
                        __book_ns__["_"] = val
                        buf_out.write(repr(val) + "\\n")
                else:
                    mod = ast.Module(body=[node], type_ignores=[])
                    ast.fix_missing_locations(mod)
                    exec(compile(mod, "<apunte>", "exec"), __book_ns__, __book_ns__)
        else:
            compiled = compile(code, "<apunte>", "exec")
            exec(compiled, __book_ns__, __book_ns__)
    except BaseException:
        ok = False
        tb = traceback.format_exc()
        buf_err.write(tb)
    finally:
        sys.stdout = old_out
        sys.stderr = old_err
        builtins.input = __orig_input__

    return json.dumps({
        "ok": ok,
        "stdout": buf_out.getvalue(),
        "stderr": buf_err.getvalue(),
    })
`;

  async function ensurePyodide() {
    if (pyodideInstance) return pyodideInstance;
    if (pyodidePromise) return pyodidePromise;

    setPyStatus("loading", "Cargando Python…");
    pyodidePromise = (async () => {
      if (typeof window.loadPyodide !== "function") {
        await loadScript(PYODIDE_CDN);
      }
      const py = await window.loadPyodide();
      py.runPython(PY_BOOTSTRAP);

      // Load virtual filesystem (src/ modules & sample CSV data files)
      try {
        const resp = await fetch("assets/vfs.json");
        if (resp.ok) {
          const text = await resp.text();
          py.globals.get("__mount_vfs__")(text);
        }
      } catch (_) {}

      pyodideInstance = py;
      setPyStatus("ready", "Python listo");
      return py;
    })().catch((err) => {
      pyodidePromise = null;
      setPyStatus("", "Error Python");
      throw err;
    });

    return pyodidePromise;
  }

  async function runPythonCode(code, mode) {
    const py = await ensurePyodide();
    const promptFn = (msg) => window.prompt(msg || "Ingrese un valor (input de Python):", "");
    const runner = py.globals.get("__run_snippet__");
    const t0 = performance.now();
    const resJson = runner(code, mode, promptFn);
    const dt = Math.round(performance.now() - t0);
    const parsed = JSON.parse(resJson);
    parsed.ms = dt;
    return parsed;
  }

  async function resetPythonEnv() {
    if (!pyodideInstance) return;
    pyodideInstance.globals.get("__reset_ns__")();
  }

  // ------------------------------------------------------------------------
  // Interactive Code Block Wiring
  // ------------------------------------------------------------------------
  function getBlockCode(block) {
    const textarea = block.querySelector("textarea.code-editor");
    if (textarea) return textarea.value;
    const b64 = block.getAttribute("data-code-b64") || "";
    return b64 ? decodeB64Utf8(b64) : "";
  }

  function renderOutput(outEl, result) {
    outEl.hidden = false;
    const head = document.createElement("div");
    head.className = "code-output-head";
    const statusText = result.ok
      ? `Salida (${result.ms} ms)`
      : `Error (${result.ms} ms)`;
    head.innerHTML = `<span>${statusText}</span><button type="button" class="out-clear" title="Limpiar salida">✕ Cerrar</button>`;
    head.querySelector(".out-clear").addEventListener("click", () => {
      outEl.hidden = true;
    });

    const pre = document.createElement("pre");
    if (result.stdout) {
      const sp = document.createElement("span");
      sp.textContent = result.stdout;
      pre.appendChild(sp);
    }
    if (result.stderr) {
      const sp = document.createElement("span");
      sp.className = "out-err";
      sp.textContent = result.stderr;
      pre.appendChild(sp);
    }
    if (!result.stdout && !result.stderr) {
      const sp = document.createElement("span");
      sp.className = "out-muted";
      sp.textContent = "(Ejecutado correctamente sin salida por pantalla)";
      pre.appendChild(sp);
    }

    outEl.innerHTML = "";
    outEl.appendChild(head);
    outEl.appendChild(pre);
  }

  function handleTabKey(e) {
    if (e.key === "Tab") {
      e.preventDefault();
      const ta = e.target;
      const s = ta.selectionStart;
      const end = ta.selectionEnd;
      ta.value = ta.value.substring(0, s) + "    " + ta.value.substring(end);
      ta.selectionStart = ta.selectionEnd = s + 4;
    }
  }

  function wireCodeBlocks() {
    document.querySelectorAll(".code-block").forEach((block) => {
      const btnRun = block.querySelector(".btn-run");
      const btnEdit = block.querySelector(".btn-edit");
      const btnCopy = block.querySelector(".btn-copy");
      const outEl = block.querySelector(".code-output");
      const preWrap = block.querySelector(".code-pre-wrap");
      const mode = block.getAttribute("data-mode") || "script";

      async function doRun() {
        if (!outEl || !btnRun) return;
        const code = getBlockCode(block);
        const origLabel = btnRun.textContent;
        btnRun.disabled = true;
        btnRun.textContent = pyodideInstance ? "Ejecutando…" : "Cargando Python…";
        try {
          const res = await runPythonCode(code, mode);
          renderOutput(outEl, res);
        } catch (err) {
          renderOutput(outEl, { ok: false, stdout: "", stderr: String(err), ms: 0 });
        } finally {
          btnRun.disabled = false;
          btnRun.textContent = origLabel;
        }
      }

      if (btnRun) {
        btnRun.addEventListener("click", doRun);
      }

      if (btnEdit && preWrap) {
        btnEdit.addEventListener("click", () => {
          const existing = block.querySelector(".code-editor-wrap");
          if (existing) {
            existing.remove();
            preWrap.hidden = false;
            btnEdit.textContent = "✎ Editar";
            return;
          }
          const origCode = decodeB64Utf8(block.getAttribute("data-code-b64") || "");
          const wrap = document.createElement("div");
          wrap.className = "code-editor-wrap";

          const ta = document.createElement("textarea");
          ta.className = "code-editor";
          ta.spellcheck = false;
          ta.value = origCode;
          ta.rows = Math.min(22, Math.max(3, origCode.split("\n").length + 1));
          ta.addEventListener("keydown", (e) => {
            handleTabKey(e);
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
              e.preventDefault();
              doRun();
            }
          });

          const hint = document.createElement("div");
          hint.className = "code-editor-hint";
          hint.innerHTML = '<span>Ctrl+Enter / ⌘+Enter para ejecutar</span>';
          const resetBtn = document.createElement("button");
          resetBtn.type = "button";
          resetBtn.className = "btn-code";
          resetBtn.textContent = "↺ Restaurar";
          resetBtn.addEventListener("click", () => {
            ta.value = origCode;
          });
          hint.appendChild(resetBtn);

          wrap.appendChild(ta);
          wrap.appendChild(hint);
          preWrap.hidden = true;
          preWrap.insertAdjacentElement("afterend", wrap);
          ta.focus();
          btnEdit.textContent = "Ver original";
        });
      }

      if (btnCopy) {
        btnCopy.addEventListener("click", async () => {
          const code = getBlockCode(block);
          try {
            await navigator.clipboard.writeText(code);
            const prev = btnCopy.textContent;
            btnCopy.textContent = "✓ Copiado";
            setTimeout(() => {
              btnCopy.textContent = prev;
            }, 1400);
          } catch (_) {}
        });
      }
    });
  }

  // ------------------------------------------------------------------------
  // Floating Python Scratchpad ("Consola Python")
  // ------------------------------------------------------------------------
  function wireScratchpad() {
    const panel = document.getElementById("scratchpad");
    const toggleBtn = document.getElementById("scratchpad-toggle");
    const closeBtn = document.getElementById("scratchpad-close");
    const runBtn = document.getElementById("scratchpad-run");
    const resetBtn = document.getElementById("scratchpad-reset");
    const ta = document.getElementById("scratchpad-code");
    const out = document.getElementById("scratchpad-out");
    if (!panel || !toggleBtn || !ta || !out) return;

    function toggle() {
      panel.hidden = !panel.hidden;
      if (!panel.hidden) ta.focus();
    }

    toggleBtn.addEventListener("click", toggle);
    if (closeBtn) closeBtn.addEventListener("click", () => (panel.hidden = true));

    async function runScratch() {
      const code = ta.value;
      if (!code.trim()) return;
      runBtn.disabled = true;
      runBtn.textContent = pyodideInstance ? "Ejecutando…" : "Cargando Python…";
      try {
        const res = await runPythonCode(code, "repl");
        out.hidden = false;
        out.innerHTML = "";
        if (res.stdout) {
          const s = document.createElement("span");
          s.textContent = res.stdout;
          out.appendChild(s);
        }
        if (res.stderr) {
          const s = document.createElement("span");
          s.className = "out-err";
          s.textContent = res.stderr;
          out.appendChild(s);
        }
        if (!res.stdout && !res.stderr) {
          const s = document.createElement("span");
          s.className = "out-muted";
          s.textContent = "(Sin salida)";
          out.appendChild(s);
        }
      } catch (err) {
        out.hidden = false;
        out.textContent = String(err);
      } finally {
        runBtn.disabled = false;
        runBtn.textContent = "▶ Ejecutar";
      }
    }

    if (runBtn) runBtn.addEventListener("click", runScratch);
    ta.addEventListener("keydown", (e) => {
      handleTabKey(e);
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        runScratch();
      }
    });

    if (resetBtn) {
      resetBtn.addEventListener("click", async () => {
        await resetPythonEnv();
        out.hidden = false;
        out.innerHTML = '<span class="out-muted">Entorno Python reiniciado (variables y definiciones borradas).</span>';
      });
    }
  }

  // ------------------------------------------------------------------------
  // Client-side Full-Book Search
  // ------------------------------------------------------------------------
  let searchIndex = null;

  function normText(s) {
    return (s || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  }

  async function ensureSearchIndex() {
    if (searchIndex) return searchIndex;
    try {
      const resp = await fetch("assets/search-index.json");
      if (resp.ok) searchIndex = await resp.json();
    } catch (_) {
      searchIndex = [];
    }
    return searchIndex || [];
  }

  function wireSearch() {
    const input = document.getElementById("book-search");
    const box = document.getElementById("search-results");
    if (!input || !box) return;

    input.addEventListener("input", async () => {
      const q = normText(input.value.trim());
      if (q.length < 2) {
        box.hidden = true;
        box.innerHTML = "";
        return;
      }
      const idx = await ensureSearchIndex();
      const terms = q.split(/\s+/).filter(Boolean);
      const matches = [];
      for (const item of idx) {
        const hayTitle = normText(item.title + " " + item.chapter);
        const hayText = normText(item.text);
        const hayAll = hayTitle + " " + hayText;
        if (terms.every((t) => hayAll.includes(t))) {
          const score = terms.reduce((acc, t) => acc + (hayTitle.includes(t) ? 5 : 1), 0);
          matches.push({ item, score });
        }
      }
      matches.sort((a, b) => b.score - a.score);
      const top = matches.slice(0, 12);

      if (!top.length) {
        box.innerHTML = '<div class="search-empty">Sin resultados para «' + input.value.replace(/</g, "&lt;") + '»</div>';
        box.hidden = false;
        return;
      }

      box.innerHTML = "";
      for (const { item } of top) {
        const a = document.createElement("a");
        a.className = "search-result-item";
        a.href = item.url;
        const snippet = item.text.length > 120 ? item.text.slice(0, 120) + "…" : item.text;
        a.innerHTML =
          `<div class="search-result-title">${item.title.replace(/</g, "&lt;")}</div>` +
          `<div class="search-result-chap">${item.chapter.replace(/</g, "&lt;")}</div>` +
          `<div class="search-result-snippet">${snippet.replace(/</g, "&lt;")}</div>`;
        a.addEventListener("click", () => {
          box.hidden = true;
          setSidebarOpen(false);
        });
        box.appendChild(a);
      }
      box.hidden = false;
    });

    document.addEventListener("click", (e) => {
      if (!box.contains(e.target) && e.target !== input) {
        box.hidden = true;
      }
    });
  }

  // ------------------------------------------------------------------------
  // Init
  // ------------------------------------------------------------------------
  document.addEventListener("DOMContentLoaded", () => {
    updateThemeBtn();
    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) themeBtn.addEventListener("click", toggleTheme);

    const menuBtn = document.getElementById("menu-toggle");
    const backdrop = document.getElementById("sidebar-backdrop");
    if (menuBtn) {
      menuBtn.addEventListener("click", () => {
        setSidebarOpen(!document.body.classList.contains("sidebar-open"));
      });
    }
    if (backdrop) {
      backdrop.addEventListener("click", () => setSidebarOpen(false));
    }
    document.querySelectorAll(".sidebar-nav a").forEach((a) => {
      a.addEventListener("click", () => setSidebarOpen(false));
    });

    const resetTop = document.getElementById("py-reset-btn");
    if (resetTop) {
      resetTop.addEventListener("click", async () => {
        await resetPythonEnv();
        setPyStatus(pyodideInstance ? "ready" : "", pyodideInstance ? "Entorno reiniciado" : "Python listo al ejecutar");
        setTimeout(() => {
          if (pyodideInstance) setPyStatus("ready", "Python listo");
        }, 1600);
      });
    }

    // Cover page quick open scratchpad CTA
    const coverConsoleBtn = document.getElementById("open-console-cta");
    if (coverConsoleBtn) {
      coverConsoleBtn.addEventListener("click", () => {
        const panel = document.getElementById("scratchpad");
        if (panel) {
          panel.hidden = false;
          const ta = document.getElementById("scratchpad-code");
          if (ta) ta.focus();
        }
      });
    }

    wireCodeBlocks();
    wireScratchpad();
    wireSearch();
    renderMath();
    renderTikzArrows();

    window.addEventListener("resize", () => {
      requestAnimationFrame(renderTikzArrows);
    });
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => {
        renderMath();
        renderTikzArrows();
      });
    }
  });
})();
