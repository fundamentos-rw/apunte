-- Filtro Lua para el Apunte de Algoritmos y Programación I (FIUBA)
-- Unifica cajas pedagógicas, bloques interactivos Pyodide -> Python en Typst,
-- listas `partes` (a) b)), entornos `solucion` y `nota`, teclas `<kbd>`,
-- marca de ejercicio difícil (★), y bloques `sintaxis` en HTML y Typst.

local function typst_escape(s)
  -- Escapa caracteres especiales de string literal en Typst
  s = s:gsub("\\", "\\\\")
  s = s:gsub('"', '\\"')
  return s
end

-- Transformar bloques {pyodide} cuando el formato NO es HTML (por ej. Typst)
function CodeBlock(el)
  local is_pyodide = el.classes:includes("pyodide")
    or el.classes:includes("{pyodide}")
    or el.classes:includes("{pyodide-python}")

  if is_pyodide and not quarto.doc.is_format("html") then
    -- Revisar opciones #|
    local lines = {}
    local include_block = true
    local echo_block = true
    for line in (el.text .. "\n"):gmatch("([^\r\n]*)\r?\n") do
      local opt = line:match("^#|%s*(.+)$")
      if opt then
        if opt:match("^include:%s*false") then
          include_block = false
        elseif opt:match("^echo:%s*false") then
          echo_block = false
        end
      else
        table.insert(lines, line)
      end
    end

    if not include_block or not echo_block then
      return {}
    end

    -- Quitar líneas vacías iniciales/finales generadas al remover #|
    while #lines > 0 and lines[1]:match("^%s*$") do
      table.remove(lines, 1)
    end
    while #lines > 0 and lines[#lines]:match("^%s*$") do
      table.remove(lines)
    end

    local new_classes = pandoc.List({ "python" })
    for _, cls in ipairs(el.classes) do
      if cls ~= "pyodide" and cls ~= "{pyodide}" and cls ~= "{pyodide-python}" and cls ~= "python" then
        new_classes:insert(cls)
      end
    end

    el.classes = new_classes
    el.text = table.concat(lines, "\n")
    return el
  end

  return nil
end

-- Transformar spans personalizados: .kbd, .dificil, .circled, .err
function Span(el)
  if el.classes:includes("kbd") then
    local txt = pandoc.utils.stringify(el)
    if quarto.doc.is_format("html") then
      return pandoc.RawInline("html", "<kbd>" .. txt .. "</kbd>")
    elseif quarto.doc.is_format("typst") then
      return pandoc.RawInline("typst", '#kbd("' .. typst_escape(txt) .. '")')
    end
  end

  if el.classes:includes("dificil") then
    if quarto.doc.is_format("html") then
      return pandoc.RawInline("html", '<span class="marca-dificil" title="Ejercicio difícil (optativo)">★</span>')
    elseif quarto.doc.is_format("typst") then
      return pandoc.RawInline("typst", "#marca-dificil")
    end
  end

  if el.classes:includes("circled") then
    local txt = pandoc.utils.stringify(el)
    if quarto.doc.is_format("html") then
      return pandoc.RawInline("html", '<span class="num-circled">' .. txt .. '</span>')
    elseif quarto.doc.is_format("typst") then
      return pandoc.RawInline("typst", '#num-circled("' .. typst_escape(txt) .. '")')
    end
  end

  return nil
end

-- Helper para envolver un Div en una función Typst: #fn(title: ...)[ ... ]
local function wrap_typst_box(fn_name, el, extra_args)
  local args = extra_args or ""
  local blocks = pandoc.List()
  blocks:insert(pandoc.RawBlock("typst", "#" .. fn_name .. "(" .. args .. ")["))
  for _, b in ipairs(el.content) do
    blocks:insert(b)
  end
  blocks:insert(pandoc.RawBlock("typst", "]"))
  return blocks
end

function Div(el)
  -- 1. Caja: Observación (celeste)
  if el.classes:includes("observacion") then
    if quarto.doc.is_format("typst") then
      return wrap_typst_box("caja-observacion", el)
    elseif quarto.doc.is_format("html") then
      el.classes:insert("apunte-box")
      return el
    end
  end

  -- 2. Caja: Sabías que... (verde con lamparita)
  if el.classes:includes("sabias-que") then
    if quarto.doc.is_format("typst") then
      return wrap_typst_box("caja-sabias-que", el)
    elseif quarto.doc.is_format("html") then
      local header = pandoc.RawBlock(
        "html",
        '<div class="apunte-box-header"><img src="graficos/lamparita.svg" alt="" class="apunte-box-icon"/><span>Sabías que…</span></div>'
      )
      local body = pandoc.Div(el.content, pandoc.Attr("", { "apunte-box-body" }))
      return pandoc.Div({ header, body }, pandoc.Attr(el.identifier, { "apunte-box", "sabias-que" }))
    end
  end

  -- 3. Caja: Atención (amarillo con ícono)
  if el.classes:includes("atencion") then
    if quarto.doc.is_format("typst") then
      return wrap_typst_box("caja-atencion", el)
    elseif quarto.doc.is_format("html") then
      local header = pandoc.RawBlock(
        "html",
        '<div class="apunte-box-header"><img src="graficos/atencion.svg" alt="" class="apunte-box-icon"/><span>Atención</span></div>'
      )
      local body = pandoc.Div(el.content, pandoc.Attr("", { "apunte-box-body" }))
      return pandoc.Div({ header, body }, pandoc.Attr(el.identifier, { "apunte-box", "atencion" }))
    end
  end

  -- 4. Caja: Referencia Python (verde con logo Python)
  if el.classes:includes("referencia-python") then
    if quarto.doc.is_format("typst") then
      return wrap_typst_box("caja-referencia-python", el)
    elseif quarto.doc.is_format("html") then
      local header = pandoc.RawBlock(
        "html",
        '<div class="apunte-box-header ref-python-header"><span>Referencia Python</span><img src="graficos/logo-python.svg" alt="Python" class="apunte-box-icon"/></div>'
      )
      local body = pandoc.Div(el.content, pandoc.Attr("", { "apunte-box-body" }))
      return pandoc.Div({ header, body }, pandoc.Attr(el.identifier, { "apunte-box", "referencia-python" }))
    end
  end

  -- 5. Sub-bloque Sintaxis dentro de Referencia Python
  if el.classes:includes("sintaxis") then
    local title = el.attributes["title"] or ""
    if quarto.doc.is_format("typst") then
      -- Convertir `código` dentro del título a #raw("...") para Typst
      local parts = {}
      local pos = 1
      while pos <= #title do
        local s, e, code = title:find("`([^`]+)`", pos)
        if not s then
          local rest = title:sub(pos)
          if rest ~= "" then
            table.insert(parts, '#text("' .. typst_escape(rest) .. '")')
          end
          break
        end
        if s > pos then
          table.insert(parts, '#text("' .. typst_escape(title:sub(pos, s - 1)) .. '")')
        end
        table.insert(parts, '#raw("' .. typst_escape(code) .. '")')
        pos = e + 1
      end
      local title_content = "[" .. table.concat(parts, "") .. "]"
      return wrap_typst_box("bloque-sintaxis", el, title_content)
    elseif quarto.doc.is_format("html") then
      local html_title = title:gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;")
      html_title = html_title:gsub("`([^`]+)`", "<code>%1</code>")
      local header = pandoc.RawBlock(
        "html",
        '<div class="sintaxis-title">' .. html_title .. '</div>'
      )
      local body = pandoc.Div(el.content, pandoc.Attr("", { "sintaxis-body" }))
      return pandoc.Div({ header, body }, pandoc.Attr(el.identifier, { "sintaxis-block" }))
    end
  end

  -- 6. Entorno Solución
  if el.classes:includes("solucion") then
    local title = el.attributes["title"] or "Solución"
    if quarto.doc.is_format("typst") then
      return wrap_typst_box("bloque-solucion", el, 'titulo: "' .. typst_escape(title) .. '"')
    elseif quarto.doc.is_format("html") then
      local header = pandoc.RawBlock("html", '<div class="solucion-title">' .. title .. '.</div>')
      local body = pandoc.Div(el.content, pandoc.Attr("", { "solucion-body" }))
      return pandoc.Div({ header, body }, pandoc.Attr(el.identifier, { "solucion-block" }))
    end
  end

  -- 7. Entorno Nota
  if el.classes:includes("nota") then
    if quarto.doc.is_format("typst") then
      return wrap_typst_box("bloque-nota", el)
    elseif quarto.doc.is_format("html") then
      local header = pandoc.RawBlock("html", '<div class="nota-title">Nota.</div>')
      local body = pandoc.Div(el.content, pandoc.Attr("", { "nota-body" }))
      return pandoc.Div({ header, body }, pandoc.Attr(el.identifier, { "nota-block" }))
    end
  end

  -- 8. Listas `partes`: a) b) c)
  if el.classes:includes("partes") then
    if quarto.doc.is_format("typst") then
      local blocks = pandoc.List()
      blocks:insert(pandoc.RawBlock("typst", '#block(inset: (left: 0.3em))[#set enum(numbering: "a)")'))
      for _, b in ipairs(el.content) do
        blocks:insert(b)
      end
      blocks:insert(pandoc.RawBlock("typst", "]"))
      return blocks
    end
  end

  return nil
end

return {
  { CodeBlock = CodeBlock, Span = Span, Div = Div }
}
