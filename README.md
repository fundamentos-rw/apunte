# Apunte de Algoritmos y Programación I - FIUBA (3ra edición)

Apunte oficial del curso de **Algoritmos y Programación I** (FIUBA) — *Aprendiendo a programar usando Python como herramienta*, migrado a **Quarto** para generar desde una única fuente (`.qmd`):

- **Versión web interactiva (HTML + Pyodide via `quarto-live`)**: los ejemplos de Python pueden editarse y ejecutarse directamente en el navegador, con los archivos de `src/` precargados en el sistema de archivos virtual, buscador, TOC navegable, diseño adaptable a mobile y modo claro/oscuro.
- **Versión PDF (`apunte.pdf`)**: compilada directamente con **Typst** (sin dependencia de LaTeX).
- **Guía de ejercicios (`ejercicios.pdf` y `ejercicios.html`)**: extraída automáticamente a partir de los ejercicios marcados con `.guia` en cada unidad más los ejercicios de Lenguaje C (`ejercicios_c.qmd`).

## Requisitos

- [Quarto](https://quarto.org/) >= 1.5 (incluye Typst integrado).
- Python 3 (solo para regenerar la guía de ejercicios o los diagramas SVG).
- La extensión `r-wasm/quarto-live` ya está incluida en `_extensions/r-wasm/live/` (o puede reinstalarse con `quarto add r-wasm/quarto-live`).

## Comandos principales

```bash
# Construir todo: libro HTML interactivo, apunte.pdf y guía de ejercicios (PDF + HTML)
make all

# Solo versión web interactiva (salida en _book/)
make html
# o directamente:
quarto render --to html

# Solo PDF del apunte vía Typst (salida en apunte.pdf y _book/apunte.pdf)
make pdf
# o directamente:
quarto render --to typst

# Solo guía de ejercicios (ejercicios.pdf y ejercicios.html)
make guia

# Levantar servidor local con recarga en vivo
make serve

# Regenerar todos los diagramas vectoriales SVG desde Python
make diagramas

# Limpiar archivos generados
make clean
```

## Estructura del proyecto

- `_quarto.yml`: configuración principal del libro (HTML interactivo + PDF Typst).
- `index.qmd`, `01_conceptos.qmd` … `19_ordenamiento_recursivo.qmd`, `copyright.qmd`: prólogo, las 19 unidades activas y licencia.
- `ejercicios_c.qmd`: guía de ejercicios de Lenguaje C.
- `src/`: archivos fuente Python y conjuntos de datos CSV originales (precargados en Pyodide).
- `graficos/`: íconos, imágenes raster y diagramas vectoriales SVG (`graficos/diagramas/`).
- `filters/apunte.lua`: filtro Lua que renderiza cajas pedagógicas (`observacion`, `sabias-que`, `atencion`, `referencia-python`, `sintaxis`), listas `partes`, teclas `<kbd>`, marca `★` y bloques `{pyodide}` tanto en HTML como en Typst.
- `templates/`: plantillas Typst (`apunte-typst.typ` y `guia-typst.typ`).
- `assets/`: estilos SCSS claro/oscuro y utilidades de interfaz web.
- `scripts/`: generadores de diagramas SVG (`generar_diagramas.py`) y extractor de la guía de ejercicios (`generar_guia.py`).

## Licencia y copyright

Copyright (C) 2008–2026

* Rosita Wachenchauzer <rositaw@gmail.com>
* Margarita Manterola <margamanterola@gmail.com>
* Maximiliano Curia <maxy@gnuservers.com.ar>
* Marcos Medrano <mmedrano@fi.uba.ar>
* Nicolás Paez <nicopaez@computer.org>
* Diego Essaya <dessaya@gmail.com>
* Dato Simó <dato@net.com.org.es>
* Sebastián Santisi <s@ntisi.com.ar>

![Licencia Creative Commons](https://i.creativecommons.org/l/by-sa/4.0/88x31.png)

Esta obra se distribuye bajo la [Licencia Creative Commons Atribución-CompartirIgual 4.0 Internacional](http://creativecommons.org/licenses/by-sa/4.0/deed.es).
