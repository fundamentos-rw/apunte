#!/usr/bin/env python3
"""
Extrae todos los ejercicios marcados con `.guia` de las unidades del apunte (.qmd)
y los ejercicios de `ejercicios_c.qmd` para generar `guia_ejercicios.qmd`,
reproduciendo (y mejorando) el comportamiento del antiguo paquete LaTeX `extract`.
"""

import re
from pathlib import Path

CHAPTER_FILES = [
    (1, "01_conceptos.qmd"),
    (2, "02_programacion.qmd"),
    (3, "03_funciones.qmd"),
    (4, "04_decisiones.qmd"),
    (5, "05_ciclos.qmd"),
    (6, "06_cadenas.qmd"),
    (7, "07_tuplas_y_listas.qmd"),
    (8, "08_busqueda.qmd"),
    (9, "09_diccionarios.qmd"),
    (10, "10_contratos.qmd"),
    (11, "11_archivos.qmd"),
    (12, "12_excepciones.qmd"),
    (13, "13_procesamiento.qmd"),
    (14, "14_objetos.qmd"),
    (15, "15_listas.qmd"),
    (16, "16_pilas_colas.qmd"),
    (17, "17_modelo_de_ejecucion.qmd"),
    (18, "18_ordenamiento.qmd"),
    (19, "19_ordenamiento_recursivo.qmd"),
]

EXTERNAL_REF_FALLBACKS = {
    "sec-conceptos": "la Unidad 1 del apunte",
    "sec-funciones": "la Unidad 3 del apunte",
    "sec-punto-flotante": "la sección de Valores y tipos (Unidad 1)",
    "sec-centinela": "la sección de Ciclo con centinela (Unidad 5)",
    "sec-ciclos-resumen": "el Resumen de la Unidad 5",
    "sec-mastermind": "la sección de Mastermind (Unidad 6)",
    "sec-enumerate": "la Unidad 7 del apunte",
    "sec-ordenar": "la sección de Ordenar listas (Unidad 7)",
    "sec-map-filter": "la sección de Funciones de orden superior (Unidad 7)",
    "sec-busqueda-lineal": "la Unidad 8 del apunte",
    "sec-lookup-listas": "la Unidad 8 del apunte",
    "sec-invariantes": "la Unidad 10 del apunte",
    "sec-mutabilidad": "la Unidad 10 del apunte",
    "sec-archivos": "la Unidad 11 del apunte",
    "sec-objetos": "la Unidad 14 del apunte",
    "sec-invariante-objetos": "la Unidad 15 del apunte",
    "sec-recursion-potencia": "la Unidad 17 del apunte",
    "lst-cuadrados": "el código `cuadrados.py` (Unidad 1)",
    "lst-saludar": "el código `saludar.py` (Unidad 1)",
    "lst-mastermind": "el código `mastermind.py` (Unidad 6)",
    "lst-busquedabinaria": "el código `busqueda_binaria.py` (Unidad 8)",
    "lst-calculadora-polaca": "el código `calculadora_polaca.py` (Unidad 16)",
    "fig-bmp": "la figura del formato BMP (Unidad 11)",
}

HEADER = """---
title: "75.40 Algoritmos y Programación I"
subtitle: "Guía de Ejercicios — 3ra edición"
lang: es
engine: markdown
filters:
  - filters/apunte.lua
crossref:
  exr-title: "Ejercicio"
  exr-prefix: "Ejercicio"
language:
  crossref-exr-title: "Ejercicio"
  crossref-exr-prefix: "Ejercicio"
format:
  typst:
    output-file: "ejercicios.pdf"
    syntax-highlighting: idiomatic
    papersize: a4
    margin:
      x: 2.3cm
      y: 2.3cm
    mainfont: "Palatino"
    monofont: "DejaVu Sans Mono"
    fontsize: 10.5pt
    number-sections: false
    toc: true
    toc-title: "Contenidos"
    toc-depth: 1
    include-in-header:
      - templates/guia-typst.typ
  html:
    output-file: "ejercicios.html"
    theme:
      light: [cosmo, assets/styles.scss]
      dark: [darkly, assets/styles.scss, assets/styles-dark.scss]
    toc: true
    toc-depth: 2
    number-sections: false
    html-math-method: mathjax
    embed-resources: false
---

{{< pagebreak >}}

## Recomendaciones al realizar las guías {.unnumbered}

- Probá el código que escribas ejecutándolo con el intérprete Python, para verificar que tu solución sea correcta.
- Prestá atención al leer el enunciado del ejercicio. En particular:
  - Revisá si lo que se pide es una *función* o un *programa*. Si se pide un programa, se espera que produzcas un archivo `.py`, que puede contener varias funciones y ser ejecutado con el comando `python3 archivo.py`.
  - Si se pide que una función *devuelva* o *calcule* un valor, la función debe tener una instrucción `return` y **no** utilizar las funciones `input` ni `print`.
  - Si se pide que una función o programa *imprima* o *muestre* un valor, la función debe llamar a `print`.
  - Si se pide que una función o programa *pida* o *pregunte* un valor al usuario, debe haber al menos una invocación de la función `input`.
- Cada ejercicio puede tener muchas soluciones posibles. Una vez que encuentres una solución, en lugar de pasar al siguiente ejercicio pensá si se te ocurre una solución cuya codificación sea más simple.
- Es muy importante que el código que escribas sea lo más claro y legible posible.
  - En particular, los nombres de funciones y variables deben ser descriptivos.
  - También prestá atención a los espacios. Por ejemplo, una línea en blanco entre las definiciones de función simplifica la lectura del programa.
- Los ejercicios marcados con el símbolo [★]{.dificil} son más difíciles y no son de resolución obligatoria.
- No documentes en exceso, pero tampoco ahorres documentación necesaria. La documentación debe ser breve y concisa.
  - Documentá con `\"\"\"` *qué* hace cada una de las funciones que desarrolles. ¿Qué parámetros recibe? ¿Qué devuelve? ¿Imprime algo? ¿Recibe información del usuario?
  - En caso de ser necesario, documentá con comentarios (`#`) *cómo* funciona el código. Sólo debería ser necesario en secciones de código complejas, donde sea difícil entender la intención del código.

{{< pagebreak >}}
"""


def extract_title(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            title = re.sub(r"\s*\{[^}]+\}\s*$", "", title)
            return title
    return "Sin título"


def extract_guia_exercises(text: str) -> list[str]:
    """Extrae todos los divs `::: {#exr-... .guia}` respetando anidamientos."""
    lines = text.splitlines()
    exercises = []
    i = 0
    n = len(lines)
    while i < n:
        s = lines[i].strip()
        if re.match(r"^:::\s*\{#exr-[^}]*\.guia[^}]*\}\s*$", s):
            buf = [lines[i]]
            depth = 1
            in_code = False
            i += 1
            while i < n and depth > 0:
                ls = lines[i].strip()
                if ls.startswith("```"):
                    in_code = not in_code
                elif not in_code:
                    if re.match(r"^:{3,}\s*\{", ls):
                        depth += 1
                    elif re.match(r"^:{3,}$", ls):
                        depth -= 1
                buf.append(lines[i])
                i += 1
            # Convertir cualquier bloque {pyodide} dentro de ejercicios a python estático
            ex_text = "\n".join(buf).replace("```{pyodide}", "```python")
            exercises.append(ex_text)
        else:
            i += 1
    return exercises


def main():
    sections = []
    total_ex = 0
    guide_ids = set()

    # Primera pasada: recolectar capítulos y sus ejercicios .guia
    raw_sections = []
    for unit_num, fname in CHAPTER_FILES:
        p = Path(fname)
        if not p.exists():
            continue
        txt = p.read_text(encoding="utf-8")
        title = extract_title(txt)
        exs = extract_guia_exercises(txt)
        if not exs:
            continue
        for ex in exs:
            for m in re.finditer(r"\{[^}]*#([a-zA-Z0-9_-]+)", ex):
                guide_ids.add(m.group(1))
        raw_sections.append((f"Unidad {unit_num}: {title}", exs))
        total_ex += len(exs)

    # Agregar ejercicios de Lenguaje C
    c_path = Path("ejercicios_c.qmd")
    if c_path.exists():
        c_txt = c_path.read_text(encoding="utf-8")
        c_exs = extract_guia_exercises(c_txt)
        for ex in c_exs:
            for m in re.finditer(r"\{[^}]*#([a-zA-Z0-9_-]+)", ex):
                guide_ids.add(m.group(1))
        raw_sections.append(("Lenguaje C", c_exs))
        total_ex += len(c_exs)

    # Resolver referencias cruzadas externas al documento de la guía
    def fix_refs(ex_text: str) -> str:
        def repl(m):
            ref_id = m.group(1)
            if ref_id in guide_ids:
                return f"@{ref_id}"
            return EXTERNAL_REF_FALLBACKS.get(ref_id, f"la sección correspondiente del apunte")

        return re.sub(r"(?<![a-zA-Z0-9_])@((?:fig|tbl|lst|sec|exr|exm|def|prp)-[a-zA-Z0-9_-]+)", repl, ex_text)

    for heading, exs in raw_sections:
        block = [f"\n# {heading}\n"]
        for ex in exs:
            block.append(fix_refs(ex))
        sections.append("\n\n".join(block))

    out_path = Path("guia_ejercicios.qmd")
    out_path.write_text(HEADER + "\n".join(sections) + "\n", encoding="utf-8")
    print(f"[OK] Generado {out_path} con {total_ex} ejercicios en {len(raw_sections)} secciones.")


if __name__ == "__main__":
    main()
