# Makefile para construir el Apunte de Algoritmos y Programación I (FIUBA) con Quarto + Typst

QUARTO ?= quarto
PYTHON ?= python3

.PHONY: all html pdf guia guia-pdf guia-html diagramas serve clean

all: pdf html guia

diagramas:
	$(PYTHON) scripts/generar_diagramas.py

html:
	$(QUARTO) render --to html
	if [ -f apunte.pdf ]; then cp apunte.pdf _book/apunte.pdf; fi

pdf:
	$(QUARTO) render --to typst
	cp _book/apunte.pdf apunte.pdf

guia_ejercicios.qmd: $(wildcard [0-9][0-9]_*.qmd) ejercicios_c.qmd scripts/generar_guia.py
	$(PYTHON) scripts/generar_guia.py

guia-pdf: guia_ejercicios.qmd
	$(QUARTO) render guia_ejercicios.qmd --to typst
	cp ejercicios.pdf _book/ejercicios.pdf 2>/dev/null || true

guia-html: guia_ejercicios.qmd
	$(QUARTO) render guia_ejercicios.qmd --to html
	mkdir -p _book
	cp ejercicios.html _book/ejercicios.html
	cp -R guia_ejercicios_files _book/ 2>/dev/null || true

guia: guia-pdf guia-html

serve:
	$(QUARTO) preview --to html

clean:
	rm -rf _book .quarto apunte.pdf ejercicios.pdf ejercicios.html guia_ejercicios.qmd guia_ejercicios_files
