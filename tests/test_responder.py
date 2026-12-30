from dataclasses import replace

import pytest

from consumidor.questoes import Achados
from consumidor.responder import LIMITE, MAXIMO_DA_PERGUNTA, Assistente, conferir, em_texto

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
        return Achados(["direito de arrependimento"], ["cdc:49"])


class ModeloFalso:
    def __init__(self, *saidas):
        self.saidas = list(saidas)
        self.mensagens = []

    def __call__(self, modelo, instrucao, mensagem, esquema, pensar):
        self.mensagens.append(mensagem)
        return self.saidas.pop(0)


def saida(trecho, artigo="cdc:49", texto="Pode.", perguntas=(), sem_resposta=()):
    citacao = {"artigo": artigo, "trecho": trecho}
    return {
        "encontrou": True,
        "afirmacoes": [{"tema": "Desistência", "texto": texto, "citacoes": [citacao]}],
        "perguntas_ao_cliente": list(perguntas),
        "sem_resposta": list(sem_resposta),
    }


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


def test_na_segunda_vez_sai_so_a_afirmacao_com_citacao_certa():
    errada = INVENTADA["afirmacoes"][0] | {"tema": "Prazo de 30 dias"}
    mista = CERTA | {"afirmacoes": CERTA["afirmacoes"] + [errada]}
    resposta, _ = responder(mista, mista)
    assert [a["tema"] for a in resposta.afirmacoes] == ["Desistência"]
    assert resposta.sem_resposta == ["Prazo de 30 dias"]
    assert len(resposta.problemas) == 2


def test_modelo_que_nao_encontrou_vira_recusa():
    resposta, _ = responder(CERTA | {"encontrou": False})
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
    assert problema in conferir(saida(trecho, artigo), {"cdc:49": REGISTROS[0]})[0]


def test_afirmacao_sem_citacao_e_recusada():
    assert conferir({"afirmacoes": [{"texto": "Pode.", "citacoes": []}]}, {})


def test_sumula_que_o_modelo_sabe_de_memoria_e_recusada():
    com_sumula = saida("desistir do contrato, no prazo de 7 dias", texto="Pode (Súmula 1 do STJ).")
    resposta, modelo = responder(com_sumula, CERTA)
    assert "súmula" in resposta.problemas[0]
    assert resposta.afirmacoes == CERTA["afirmacoes"]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Sim, a loja tem que vender.", "A loja tem que vender."),
        ("Não. O prazo é de 7 dias.", "O prazo é de 7 dias."),
        ("Não pode cobrar de novo.", "Não pode cobrar de novo."),
    ],
)
def test_sim_ou_nao_do_modelo_sai_da_frente_da_resposta(texto, esperado):
    resposta, _ = responder(saida("desistir do contrato, no prazo de 7 dias", texto=texto))
    assert resposta.afirmacoes[0]["texto"] == esperado


def test_perguntas_ao_cliente_nao_viram_afirmacao_sobre_a_lei():
    resposta, _ = responder(
        saida(
            "desistir do contrato, no prazo de 7 dias",
            perguntas=["Quando o produto chegou?", "O prazo é de 30 dias."],
        )
    )
    assert resposta.perguntas_ao_cliente == ["Quando o produto chegou?"]


def test_texto_mostra_o_dispositivo_a_pagina_e_o_limite():
    resposta, _ = responder(
        saida("valores pagos serão devolvidos", sem_resposta=["Dano moral pela espera."])
    )
    texto = em_texto(resposta, {"cdc:49": REGISTROS[0]})
    assert "Lei 8.078/1990, art. 49, parágrafo único (p. 1)" in texto
    assert "- Dano moral pela espera." in texto
    assert texto.endswith(LIMITE)


def test_artigo_57_avisa_que_a_redacao_e_de_medida_provisoria():
    resposta, _ = responder(CERTA)
    citacao = resposta.afirmacoes[0]["citacoes"][0] | {"artigo": "cdc:57"}
    com_aviso = replace(resposta, afirmacoes=[resposta.afirmacoes[0] | {"citacoes": [citacao]}])
    assert "Atenção: Redação da Medida Provisória 1.393/2026" in em_texto(
        com_aviso, {"cdc:57": REGISTROS[0]}
    )


def test_aspas_maiusculas_e_espacos_nao_derrubam_a_citacao():
    resposta, _ = responder(saida('Os  valores "pagos" serão\ndevolvidos.'))
    assert not resposta.recusou


@pytest.mark.parametrize("pergunta", ["  ", "a" * (MAXIMO_DA_PERGUNTA + 1)])
def test_pergunta_vazia_ou_longa_demais_e_recusada_antes_do_modelo(pergunta):
    with pytest.raises(ValueError):
        responder(pergunta=pergunta)


def test_questoes_do_relato_vao_para_o_modelo():
    modelo = ModeloFalso(CERTA)
    achados = Achados([], ["cdc:49"], ["Dá tempo de desistir?"])
    Assistente(BuscaFixa(), REGISTROS, modelo).responder("Posso devolver?", achados)
    assert modelo.mensagens[0].endswith("QUESTÕES DO RELATO\n\n- Dá tempo de desistir?")


def test_letra_escrita_como_codigo_de_pagina():
    consertada, _ = responder(saida("desistir do contrato, no prazo de 7 dias", texto="N&atilde;o cabe multa."))
    assert consertada.afirmacoes[0]["texto"] == "Não cabe multa."
    quebrada = saida("desistir do contrato, no prazo de 7 dias", texto="O prazo m&3nimo.")
    nova, modelo = responder(quebrada, CERTA)
    assert "códigos com &" in modelo.mensagens[1] and not nova.recusou
