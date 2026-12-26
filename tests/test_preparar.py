import json

import pytest
from fpdf import FPDF

from consumidor import preparar as modulo
from consumidor.pdf import Linha, limpar, proporcao_de_letras_soltas
from consumidor.preparar import DocumentoInvalido, preparar

# Lei inventada, só para testar o caminho inteiro a partir de um PDF de verdade.
PAGINAS = [
    ["CAPÍTULO I", "Disposições Gerais", "Art. 1º O consumidor tem direito à", "informação."],
    ["§ 1º A informação será clara.", "Art. 2º (Vetado)."],
    ["Art. 2º-A. O prazo é de 7 dias.", "Brasília, 1º de janeiro de 2026."],
]


def criar(pasta, paginas=PAGINAS, ultimo=2, com_letra='["2-A"]'):
    (pasta / "pdfs").mkdir()
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for numero, linhas in enumerate(paginas, start=1):
        pdf.add_page()
        for linha in ["Lei de Teste", *linhas, f"Página {numero}"]:
            pdf.cell(0, 8, linha, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(pasta / "pdfs" / "teste.pdf"))
    (pasta / "documentos.toml").write_text(
        f'[[documento]]\nid = "teste"\narquivo = "teste.pdf"\n'
        f"ultimo_artigo = {ultimo}\ncom_letra = {com_letra}\n", "utf-8",
    )
    return pasta


def test_do_pdf_aos_artigos(tmp_path):
    registros = preparar(criar(tmp_path))
    assert [(r["artigo"], r["pagina"], r["vetado"]) for r in registros] == [
        ("1", 1, False), ("2", 2, True), ("2-A", 3, False),
    ]
    assert registros[0]["paragrafos"] == [
        {"pagina": 1, "texto": "O consumidor tem direito à informação."},
        {"pagina": 2, "texto": "§ 1º A informação será clara."},
    ]
    assert registros[0]["divisao"] == "Capítulo I: Disposições Gerais"


def test_recusa_documento_com_artigo_faltando(tmp_path):
    with pytest.raises(DocumentoInvalido, match="faltam os artigos 3, 4"):
        preparar(criar(tmp_path, ultimo=4))


def test_recusa_artigo_inesperado(tmp_path):
    with pytest.raises(DocumentoInvalido, match="sobram os artigos 2-A"):
        preparar(criar(tmp_path, com_letra="[]"))


def test_recusa_texto_quebrado(tmp_path):
    with pytest.raises(DocumentoInvalido, match="texto quebrado"):
        preparar(criar(tmp_path, paginas=[["Art. 1º O fornecedor uti l iza pr incípios b ons."]]))


def test_recusa_pdf_ausente(tmp_path):
    pasta = criar(tmp_path)
    (pasta / "pdfs" / "teste.pdf").unlink()
    with pytest.raises(DocumentoInvalido, match="não encontrado"):
        preparar(pasta)


def test_comando_grava_o_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(modulo, "DADOS", criar(tmp_path))
    monkeypatch.setattr(modulo, "preparar", lambda: preparar(tmp_path))
    assert modulo.main() == 0
    assert len(json.loads((tmp_path / "artigos.json").read_text("utf-8"))) == 3


def test_limpar_tira_so_as_bordas_repetidas():
    paginas = [["Lei X", "Lei X", f"texto {n}", str(n)] for n in range(1, 5)]
    assert limpar(paginas)[:2] == [Linha(1, "Lei X"), Linha(1, "texto 1")]


def test_letras_soltas_aceita_texto_normal():
    linhas = [Linha(1, "É direito do consumidor: a) o acesso à informação e à escolha; TÍTULO V, art. 1º, Lei n. 8")]
    assert proporcao_de_letras_soltas(linhas) == 0


def test_limpar_tira_rodape_de_documento_com_duas_paginas():
    paginas = [["um", "Texto da Câmara. Página 1"], ["dois", "Texto da Câmara. Página 2"]]
    assert limpar(paginas) == [Linha(1, "um"), Linha(2, "dois")]
