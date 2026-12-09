# Apunte de Algoritmos y Programación I - FIUBA (3ra edición)

A partir de la misma fuente en LaTeX (`apunte.tex` y los archivos de cada unidad) se pueden generar tanto la versión **PDF** como la versión **HTML interactiva** (con ejecución de Python 3 en el navegador vía Pyodide, diagramas TikZ convertidos a SVG y diseño adaptable a mobile).

## Generar versión HTML interactiva

```bash
make html
```

O directamente con el script de build:

```bash
uv run --with pymupdf python3 scripts/build.py html
```

El sitio estático queda generado en `dist/html/` (listo para publicar en GitHub Pages, Netlify o cualquier servidor estático).

### Probar localmente

```bash
make serve
```

Levanta un servidor HTTP local en `http://127.0.0.1:8000/`.

## Generar versión PDF

Con XeLaTeX instalado localmente:

```bash
make pdf
```

O usando Docker (`texlive/texlive:latest`), sin instalar TeX Live localmente:

```bash
make pdf-docker
```

## Generar ambas versiones (PDF + HTML)

```bash
make dist
```

(Si `apunte.pdf` existe al construir el HTML, la portada web incluye automáticamente un botón para descargar el PDF.)

### Opciones de diagramas TikZ

Por defecto (`--tikz-engine auto`), todos los diagramas TikZ y overlays `tikzmark` del apunte se renderizan a SVG vectoriales responsivos sin depender de TeX. Si en el futuro se agregan diagramas TikZ arbitrarios nuevos, también se soporta compilación directa con XeLaTeX + `dvisvgm` (local o Docker):

```bash
python3 scripts/build.py html --tikz-engine xelatex
# o
python3 scripts/build.py html --tikz-engine docker
```

## Licencia y copyright

Copyright (C) 2008-2016

* Rosita Wachenchauzer <rositaw@gmail.com>
* Margarita Manterola <margamanterola@gmail.com>
* Maximiliano Curia <maxy@gnuservers.com.ar>
* Marcos Medrano <mmedrano@fi.uba.ar>
* Nicolás Paez <nicopaez@computer.org>
* Diego Essaya <dessaya@gmail.com>
* Dato Simó <dato@net.com.org.es>

![Licencia Creative Commons](https://i.creativecommons.org/l/by-sa/4.0/88x31.png)

Esta obra se distribuye bajo la [Licencia Creative
Commons Atribución-CompartirIgual 4.0 Internacional](http://creativecommons.org/licenses/by-sa/4.0/deed.es).
