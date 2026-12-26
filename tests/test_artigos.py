from consumidor.artigos import separar_artigos
from consumidor.pdf import Linha


def separar(texto, pagina=1):
    return separar_artigos([Linha(pagina, t) for t in texto.strip().splitlines()])


def test_reconhece_os_formatos_de_numero():
    artigos = separar("Art. 1º Um.\nArt. 2o Dois.\nArt. 3° Três.\nArt. 4. Quatro.\nArt. 5 - Cinco.")
    assert [(a.numero, a.texto) for a in artigos] == [
        ("1", "Um."), ("2", "Dois."), ("3", "Três."), ("4", "Quatro."), ("5", "Cinco."),
    ]


def test_artigo_que_comeca_com_a_letra_o_fica_inteiro():
    artigos = separar("Art. 1º O consumidor.\nArt. 2 Os órgãos.")
    assert [a.texto for a in artigos] == ["O consumidor.", "Os órgãos."]


def test_artigos_com_letra():
    artigos = separar("Art. 1º Um.\nArt. 1º-A. Um A.\nArt. 1º-B Um B.\nArt. 2º Dois.")
    assert [a.numero for a in artigos] == ["1", "1-A", "1-B", "2"]


def test_referencia_no_comeco_da_linha_nao_abre_artigo():
    artigos = separar("Art. 1º Conforme o\nArt. 18 desta Lei, vale.\nArt. 2º Dois.")
    assert [a.numero for a in artigos] == ["1", "2"]
    assert artigos[0].texto == "Conforme o Art. 18 desta Lei, vale."


def test_artigo_citado_por_decreto_que_altera_outro():
    artigos = separar("Art. 1º O Decreto passa a vigorar:\n“Art. 2º Texto novo.” (NR)\nArt. 2º Vigência.")
    assert len(artigos) == 2
    assert "Texto novo" in artigos[0].texto


def test_separa_paragrafos_incisos_e_alineas():
    artigo = separar(
        "Art. 1º São direitos:\nI - a vida;\nII - a informação\nclara;\na) um;\n"
        "§ 1º Regra.\nParágrafo único. Fim."
    )[0]
    assert [p.texto for p in artigo.paragrafos] == [
        "São direitos:", "I - a vida;", "II - a informação clara;", "a) um;",
        "§ 1º Regra.", "Parágrafo único. Fim.",
    ]


def test_hifen_de_quebra_de_linha():
    artigo = separar("Art. 1º O consu-\nmidor obriga-\nse a pagar.")[0]
    assert artigo.texto == "O consumidor obriga-se a pagar."


def test_paragrafo_guarda_a_propria_pagina():
    linhas = [Linha(1, "Art. 1º Um."), Linha(2, "continua."), Linha(2, "§ 1º Dois.")]
    artigo = separar_artigos(linhas)[0]
    assert artigo.pagina == 1
    assert [p.pagina for p in artigo.paragrafos] == [1, 2]


def test_divisoes_nao_entram_no_texto_do_artigo():
    artigos = separar(
        "TÍTULO I\nDos Direitos\nCAPÍTULO I\nDisposições\nGerais\nArt. 1º Um.\n"
        "CAPÍTULO II\nDa Política\nArt. 2º Dois.\nTÍTULO II\nDas Infrações\nArt. 3º Três."
    )
    assert [a.texto for a in artigos] == ["Um.", "Dois.", "Três."]
    assert [a.divisao for a in artigos] == [
        "Título I: Dos Direitos > Capítulo I: Disposições Gerais",
        "Título I: Dos Direitos > Capítulo II: Da Política",
        "Título II: Das Infrações",
    ]


def test_referencia_a_capitulo_e_texto_corrido():
    artigo = separar("Art. 1º Aplica-se o\nCapítulo V deste título.")[0]
    assert artigo.texto == "Aplica-se o Capítulo V deste título."


def test_para_na_assinatura_e_ignora_o_preambulo():
    artigos = separar("O PRESIDENTE DA REPÚBLICA decreta:\nArt. 1º Um.\nBrasília, 11 de setembro de 1990.\nFulano")
    assert [a.texto for a in artigos] == ["Um."]


def test_vetado():
    artigos = separar("Art. 1º (Vetado).\nArt. 1º-A (VETADO na Lei nº 13.425)\nArt. 2º Vale. (Vetado).")
    assert [a.vetado for a in artigos] == [True, True, False]


def test_referencia_a_paragrafo_no_comeco_da_linha():
    artigo = separar("Art. 1º Vale o limite previsto no\n§ 1º.\n§ 1º Limite.")[0]
    assert [p.texto for p in artigo.paragrafos] == ["Vale o limite previsto no § 1º.", "§ 1º Limite."]


def test_nota_de_alteracao_sai_do_nome_da_divisao():
    artigo = separar("CAPÍTULO I\nDO CRÉDITO\n(Capítulo acrescido pela Lei nº 14.181, de\n1º/7/2021)\nArt. 1º Um.")[0]
    assert artigo.divisao == "Capítulo I: DO CRÉDITO"
