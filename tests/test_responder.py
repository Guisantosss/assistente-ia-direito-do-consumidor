import pytest

from consumidor.busca import Resultado
from consumidor.responder import MAXIMO_DA_PERGUNTA, Assistente, conferir

REGISTROS = [
    {
        "documento": "cdc",
        "artigo": "49",
        "vetado": False,
        "paragrafos": [
            {"pagina": 1, "texto": "O consumidor pode desistir do contrato, no prazo de 7 dias."},
            {"pagina": 1, "texto": "Parágrafo único. Os valores “pagos” serão devolvidos. (Acrescido pela Lei nº 1)"},
        ],
    },
    {
        "documento": "cdc",
        "artigo": "1",
        "vetado": False,
        "paragrafos": [{"pagina": 1, "texto": "Este código protege o consumidor brasileiro."}],
    },
]


class BuscaFixa:
    def buscar(self, pergunta, k):
        return [Resultado("cdc", "49", 1.0)]


class ModeloFalso:
    def __init__(self, *saidas):
        self.saidas = list(saidas)
        self.mensagens = []

    def __call__(self, modelo, instrucao, mensagem, esquema):
        self.mensagens.append(mensagem)
        return self.saidas.pop(0)


def saida(trecho, artigo="cdc:49"):
    citacao = {"artigo": artigo, "trecho": trecho}
    return {"encontrou": True, "afirmacoes": [{"texto": "Pode.", "citacoes": [citacao]}]}


CERTA = saida("desistir do contrato, no prazo de 7 dias")
INVENTADA = saida("desistir do contrato, no prazo de 30 dias")


def responder(*saidas, pergunta="Posso devolver?"):
    modelo = ModeloFalso(*saidas)
    return Assistente(BuscaFixa(), REGISTROS, modelo).responder(pergunta), modelo


def test_citacao_que_esta_na_lei_passa():
    resposta, modelo = responder(CERTA)
    assert resposta.citados == ["cdc:49"]
    assert len(modelo.mensagens) == 1


def test_citacao_inventada_volta_para_o_modelo_corrigir():
    resposta, modelo = responder(INVENTADA, CERTA)
    assert not resposta.recusou
    assert "30 dias" in modelo.mensagens[1] and "RECUSADA" in modelo.mensagens[1]


def test_duas_citacoes_inventadas_viram_recusa():
    resposta, _ = responder(INVENTADA, INVENTADA)
    assert resposta.recusou
    assert len(resposta.problemas) == 2


def test_modelo_que_nao_encontrou_vira_recusa():
    resposta, _ = responder({"encontrou": False, "afirmacoes": CERTA["afirmacoes"]})
    assert resposta.recusou


@pytest.mark.parametrize(
    ("trecho", "artigo", "problema"),
    [
        ("desistir do contrato, no prazo de 7 dias", "cdc:18", "não estava entre os enviados"),
        ("prazo de 7", "cdc:49", "curto demais"),
        ("desistir do contrato ... 7 dias", "cdc:49", "não está em"),
    ],
)
def test_conferencia_recusa(trecho, artigo, problema):
    textos = {"cdc:49": "O consumidor pode desistir do contrato, no prazo de 7 dias."}
    assert problema in conferir(saida(trecho, artigo), textos)[0]


def test_afirmacao_sem_citacao_e_recusada():
    assert conferir({"afirmacoes": [{"texto": "Pode.", "citacoes": []}]}, {})


def test_aspas_maiusculas_e_espacos_nao_derrubam_a_citacao():
    resposta, _ = responder(saida('Os  valores "pagos" serão\ndevolvidos.'))
    assert not resposta.recusou


@pytest.mark.parametrize("pergunta", ["  ", "a" * (MAXIMO_DA_PERGUNTA + 1)])
def test_pergunta_vazia_ou_longa_demais_e_recusada_antes_do_modelo(pergunta):
    with pytest.raises(ValueError):
        responder(pergunta=pergunta)
