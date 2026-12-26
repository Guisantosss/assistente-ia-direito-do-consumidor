"""Gera um PDF a partir da página de uma norma no portal da Câmara dos Deputados.

A Câmara publica o CDC em PDF, mas os decretos só em HTML. O texto é copiado sem mudança,
e o rodapé do PDF diz de onde ele veio.

    python ferramentas/pagina_para_pdf.py URL SAIDA.pdf FONTE.ttf
"""

from __future__ import annotations

import html
import re
import sys
import urllib.request

from fpdf import FPDF


def texto_da_norma(pagina: str) -> tuple[str, list[str]]:
    titulo = re.search(r"<h1>(.*?)</h1>", pagina, re.S)[1].strip()
    ementa = re.search(r'<p class="ementa">(.*?)</p>', pagina, re.S)[1]
    corpo = re.search(r'<div class="texto">(.*?)</div>', pagina, re.S)[1]
    corpo = re.sub(r"\s+", " ", ementa + "<br>" + corpo)
    corpo = re.sub(r"(?i)<br\s*/?>|</?(p|center|dir)\b[^>]*>", "\n", corpo)
    corpo = html.unescape(re.sub(r"<[^>]+>", "", corpo))
    return titulo, [t for linha in corpo.split("\n") if (t := " ".join(linha.split()))]


def main() -> None:
    url, saida, fonte = sys.argv[1:]
    pagina = urllib.request.urlopen(url, timeout=60).read().decode("utf-8")
    titulo, paragrafos = texto_da_norma(pagina)

    class Documento(FPDF):
        def footer(self) -> None:
            self.set_y(-15)
            self.set_font("texto", size=8)
            self.cell(0, 5, f"Texto do portal da Câmara dos Deputados. Página {self.page_no()}")

    pdf = Documento()
    pdf.add_font("texto", fname=fonte)
    pdf.set_auto_page_break(True, margin=20)
    pdf.set_title(titulo)
    pdf.add_page()
    pdf.set_font("texto", size=14)
    pdf.multi_cell(0, 8, titulo, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("texto", size=11)
    for paragrafo in paragrafos:
        pdf.ln(2)
        pdf.multi_cell(0, 6, paragrafo, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.output(saida)
    print(f"{saida}: {len(paragrafos)} parágrafos, {pdf.page_no()} páginas")


if __name__ == "__main__":
    main()
