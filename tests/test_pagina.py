import json
import re
import threading
import tomllib
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import api.caso
from consumidor.avaliar_respostas import calcular, ler_respostas, perguntas_de_todos
from consumidor.busca import BASE, sem_notas_de_alteracao
from consumidor.dispositivo import comparavel, destacar
from consumidor.exemplos import EXEMPLOS, em_json
from consumidor.gemini import CotaDoDiaAcabou, ErroDoGemini
from consumidor.pagina import DEZ_MINUTOS, UM_DIA, Limitador, PedidoRecusado, atender, montar
from consumidor.questoes import Achados
from consumidor.responder import Assistente, Resposta

REGISTROS = {f"{r['documento']}:{r['artigo']}": r for r in json.loads(BASE.read_text("utf-8"))}


class BuscaFalsa:
    def __init__(self, erro=None):
        self.erro = erro

    def buscar(self, relato, k):
        if self.erro:
            raise self.erro
        return Achados(["direito de arrependimento"], ["cdc:49"], ["Posso desistir?"])


def assistente(erro=None):
    def gerar(*_):
        citacao = {"artigo": "cdc:49", "trecho": "no prazo de 7 dias a contar de sua assinatura"}
        return {
            "encontrou": True,
            "afirmacoes": [{"tema": "Prazo", "texto": "São 7 dias.", "citacoes": [citacao]}],
            "perguntas_ao_cliente": [],
            "sem_resposta": [],
        }

    return Assistente(BuscaFalsa(erro), list(REGISTROS.values()), gerar)


def test_um_caso_sao_dois_pedidos():
    busca = atender({"relato": "quero devolver"}, "BR", assistente())
    assert busca == {
        "buscas": ["direito de arrependimento"],
        "artigos": ["cdc:49"],
        "questoes": ["Posso desistir?"],
    }
    resposta = atender({"relato": "quero devolver", **busca}, "BR", assistente())
    artigo = resposta["afirmacoes"][0]["artigos"][0]
    assert artigo["dispositivos"] == ["art. 49, caput"]
    assert artigo["fonte"].endswith(".pdf#page=13")
    [[inicio, fim]] = artigo["paragrafos"][0]["marcas"]
    assert artigo["paragrafos"][0]["texto"][inicio:fim].startswith("no prazo de 7 dias")


@pytest.mark.parametrize(
    "pedido",
    [
        [],
        {},
        {"relato": 3},
        {"relato": "  "},
        {"relato": "a" * 3001},
        {"relato": "caso", "artigos": []},
        {"relato": "caso", "artigos": ["cdc:1"] * 13},
        {"relato": "caso", "artigos": [1]},
        {"relato": "caso", "artigos": ["cdc:999"]},
        {"relato": "caso", "artigos": ["cdc:1"], "questoes": "uma"},
        {"relato": "caso", "artigos": ["cdc:1"], "questoes": ["a"] * 12},
        {"relato": "caso", "artigos": ["cdc:1"], "questoes": ["a" * 401]},
    ],
)
def test_pedido_errado_e_recusado(pedido):
    with pytest.raises(PedidoRecusado) as recusa:
        atender(pedido, "BR", assistente())
    assert recusa.value.status == 400


@pytest.mark.parametrize(
    "dado",
    ["123.456.789-09", "123456789-09", "12345678909", "ana@exemplo.com", "(11) 98765-4321"],
)
def test_dado_pessoal_nao_vai_para_o_gemini(dado):
    with pytest.raises(PedidoRecusado, match="parece ter"):
        atender({"relato": f"Meu contato é {dado}, comprei um celular"}, "BR", assistente())


@pytest.mark.parametrize("texto", ["R$ 1.999,00 em 12/12/2026", "pedido 2026-0045", "0800 123 4567"])
def test_valor_data_e_protocolo_passam(texto):
    assert atender({"relato": texto}, "BR", assistente())["artigos"]


def test_nenhum_caso_da_avaliacao_parece_ter_dado_pessoal():
    for p in perguntas_de_todos():
        assert atender({"relato": p["texto"]}, "BR", assistente())["artigos"], p["chave"]


def test_gemini_gratuito_nao_e_oferecido_na_europa():
    with pytest.raises(PedidoRecusado) as recusa:
        atender({"relato": "caso"}, "PT", assistente())
    assert recusa.value.status == 403


@pytest.mark.parametrize(
    ("erro", "mensagem"), [(CotaDoDiaAcabou("x"), "amanhã"), (ErroDoGemini("x"), "um minuto")]
)
def test_erro_do_gemini_vira_mensagem_para_o_visitante(erro, mensagem):
    with pytest.raises(PedidoRecusado, match=mensagem) as recusa:
        atender({"relato": "caso"}, "BR", assistente(erro))
    assert recusa.value.status == 503


def test_limite_por_visitante():
    hora = [0.0]
    limitador = Limitador(((DEZ_MINUTOS, 2), (UM_DIA, 3)), agora=lambda: hora[0])
    limitador.contar("a")
    limitador.contar("a")
    with pytest.raises(PedidoRecusado, match="10 minutos"):
        limitador.contar("a")
    limitador.contar("b")
    hora[0] = DEZ_MINUTOS
    limitador.contar("a")
    hora[0] = 2 * DEZ_MINUTOS
    with pytest.raises(PedidoRecusado, match="amanhã"):
        limitador.contar("a")
    hora[0] = 2 * UM_DIA
    limitador.contar("a")


def test_marca_cobre_exatamente_cada_trecho_ja_citado():
    for chave, r in ler_respostas().items():
        for citacao in (c for a in r["afirmacoes"] for c in a["citacoes"]):
            registro = REGISTROS[citacao["artigo"]]
            marcado = " ".join(
                sem_notas_de_alteracao(registro["paragrafos"][i]["texto"])[inicio:fim]
                for i, inicio, fim in destacar(registro, citacao["trecho"])
            )
            assert comparavel(marcado) == comparavel(citacao["trecho"]), chave


def test_trechos_que_se_sobrepoem_viram_uma_marca():
    citacoes = [
        {"artigo": "cdc:49", "trecho": "desistir do contrato, no prazo de 7 dias"},
        {"artigo": "cdc:49", "trecho": "no prazo de 7 dias a contar de sua assinatura"},
    ]
    afirmacao = {"tema": "t", "texto": "x", "citacoes": citacoes}
    [artigo] = montar(Resposta([afirmacao], ["cdc:49"]), REGISTROS)["afirmacoes"][0]["artigos"]
    assert len(artigo["paragrafos"][0]["marcas"]) == 1


def test_recusa_diz_o_que_foi_lido():
    assert montar(Resposta([], ["cdc:6", "sac:20"]), REGISTROS)["lidos"] == [
        "Lei 8.078/1990, art. 6º",
        "Decreto 13.135/2026, art. 20",
    ]


def test_exemplos_sao_as_respostas_gravadas():
    # Se falhar, rode python -m consumidor.exemplos
    assert EXEMPLOS.read_text("utf-8") == em_json()


def test_numeros_da_pagina_sao_os_da_avaliacao():
    casos = [p for p in perguntas_de_todos() if p["conjunto"] == "Casos novos"]
    medidas = calcular(casos, ler_respostas())
    html = Path("public/index.html").read_text("utf-8")
    numeros = [int(n) for n in re.findall(r"\d+", html.split("<h2>Quanto acerta</h2>")[1].split("</p>")[0])]
    (cobertas, questoes), (fieis, julgadas) = medidas["Questões cobertas"], medidas["Fidelidade"]
    assert numeros == [len(casos), questoes, cobertas, julgadas, fieis]


def test_vercel_instala_as_mesmas_dependencias():
    projeto = tomllib.loads(Path("pyproject.toml").read_text("utf-8"))["project"]
    assert projeto["dependencies"] == Path("requirements.txt").read_text("utf-8").split()


@pytest.fixture
def endereco():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), api.caso.handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}/api/caso"
    servidor.shutdown()


def enviar(endereco, corpo, tipo="application/json"):
    pedido = urllib.request.Request(endereco, corpo, {"content-type": tipo})
    try:
        with urllib.request.urlopen(pedido) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as erro:
        return erro.code, json.load(erro)


def test_funcao_da_vercel(endereco, monkeypatch):
    monkeypatch.setattr(api.caso, "atender", lambda pedido, pais: {"ok": pedido["relato"]})
    monkeypatch.setattr(api.caso, "limitador", Limitador(((DEZ_MINUTOS, 1),)))
    assert enviar(endereco, b"relato=x", "application/x-www-form-urlencoded")[0] == 415
    assert enviar(endereco, b"{")[0] == 400
    assert enviar(endereco, b" " * 20_001)[0] == 413
    assert enviar(endereco, '{"relato": "ação"}'.encode()) == (200, {"ok": "ação"})
    assert enviar(endereco, b'{"relato": "outra"}')[0] == 429
