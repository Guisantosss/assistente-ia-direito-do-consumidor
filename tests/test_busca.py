import pytest

from consumidor.busca import BuscaBM25, sem_notas_de_alteracao, termos


def registro(artigo, *textos, vetado=False):
    return {
        "documento": "lei",
        "artigo": artigo,
        "vetado": vetado,
        "paragrafos": [{"pagina": 1, "texto": t} for t in textos],
    }


BASE = [
    registro("1", "O prazo de troca é de sete dias."),
    registro("2", "São proibidas:", "I - a venda casada;", "II - a cobrança com ameaça."),
    registro("3", "A garantia será entregue por escrito."),
    registro("4", "Fica criado o cadastro nacional."),
    registro("5", "(VETADO). Troca de produtos.", vetado=True),
]


@pytest.mark.parametrize("modo", ["artigo", "paragrafo"])
def test_acha_artigo_ignorando_acento_plural_e_maiuscula(modo):
    achados = BuscaBM25(BASE, modo).buscar("AMEAÇAS nas cobranças")
    assert achados[0].id == "lei:2"


@pytest.mark.parametrize("modo", ["artigo", "paragrafo"])
def test_artigo_vetado_fica_fora(modo):
    achados = BuscaBM25(BASE, modo).buscar("troca de produtos")
    assert [a.artigo for a in achados] == ["1"]


def test_artigo_aparece_uma_vez_mesmo_com_varios_trechos():
    achados = BuscaBM25(BASE, "paragrafo").buscar("proibidas venda cobrança")
    assert [a.artigo for a in achados] == ["2"]


def test_pergunta_sem_palavra_em_comum_nao_devolve_nada():
    assert BuscaBM25(BASE).buscar("receita de bolo") == []


def test_nota_de_alteracao_sai_e_parenteses_do_texto_ficam():
    texto = "prazo de 2 (dois) dias. (Inciso acrescido pela Lei nº 1, em 180 (cento e oitenta) dias)"
    assert sem_notas_de_alteracao(texto) == "prazo de 2 (dois) dias. "


def test_termos_junta_formas_da_mesma_palavra():
    assert termos("a garantia") == termos("as Garantias")
