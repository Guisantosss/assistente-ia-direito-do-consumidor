"""O que a página web precisa: conferir o pedido, limitar o uso e montar a resposta para a tela.

Cada caso são dois pedidos, para a página mostrar o que está sendo procurado enquanto a resposta
não chega: o primeiro busca os artigos e o segundo responde com eles.
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from functools import cache

from .busca import sem_notas_de_alteracao
from .dispositivo import destacar, localizar, nome_do_artigo
from .gemini import CotaDoDiaAcabou, ErroDoGemini
from .questoes import MAXIMO_DE_QUESTOES, Achados
from .responder import (
    ARTIGOS_POR_PERGUNTA,
    LIMITE,
    MAXIMO_DA_PERGUNTA,
    RECUSA,
    Assistente,
    Resposta,
    ler_documentos,
)

# Quem está na página não espera os dois minutos que a avaliação espera.
ESPERAS = (3, 8, 15)
DEZ_MINUTOS, UM_DIA = 600, 24 * 60 * 60
# Em pedidos. Cada caso são dois.
LIMITES = ((DEZ_MINUTOS, 10), (UM_DIA, 40))
MAXIMO_DA_QUESTAO = 400

# A versão gratuita do Gemini não pode ser oferecida no Espaço Econômico Europeu, no Reino Unido
# nem na Suíça: https://ai.google.dev/gemini-api/terms
PAISES_SEM_ACESSO = frozenset(
    """AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE
    IS LI NO GB CH""".split()
)

DADOS_PESSOAIS = (
    ("um CPF", re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-?\d{2}(?!\d)|(?<!\d)\d{9}-\d{2}(?!\d)")),
    ("um e-mail", re.compile(r"[\w.+-]+@[\w-]+\.\w+")),
    ("um telefone", re.compile(r"(?<!\d)\(?\d{2}\)? ?9?\d{4}[- ]\d{4}(?!\d)")),
    ("um número de 11 dígitos, como CPF ou celular", re.compile(r"(?<!\d)\d{11}(?!\d)")),
)


class PedidoRecusado(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status = status


class Limitador:
    """Conta os pedidos de cada visitante na memória do servidor.

    A Vercel pode ligar mais de um servidor, e cada um conta sozinho. Por isso existe também uma
    regra no firewall dela, descrita em docs/detalhes-tecnicos.md.
    """

    def __init__(self, limites=LIMITES, agora=time.monotonic):
        self._limites = limites
        self._maior_janela = max(janela for janela, _ in limites)
        self._agora = agora
        self._pedidos: dict[str, deque[float]] = {}
        self._trava = threading.Lock()

    def contar(self, visitante: str) -> None:
        agora = self._agora()
        with self._trava:
            self._esquecer(agora)
            pedidos = self._pedidos.setdefault(visitante, deque())
            for janela, maximo in self._limites:
                if sum(agora - p < janela for p in pedidos) >= maximo:
                    quando = "em 10 minutos" if janela == DEZ_MINUTOS else "amanhã"
                    raise PedidoRecusado(
                        429, f"Você já analisou {maximo // 2} casos. Tente de novo {quando}."
                    )
            pedidos.append(agora)

    def _esquecer(self, agora: float) -> None:
        for visitante, pedidos in list(self._pedidos.items()):
            while pedidos and agora - pedidos[0] >= self._maior_janela:
                pedidos.popleft()
            if not pedidos:
                del self._pedidos[visitante]


@cache
def _assistente() -> Assistente:
    return Assistente.da_base(esperas=ESPERAS)


def atender(pedido: object, pais: str = "", assistente: Assistente | None = None) -> dict:
    """Um passo do caso. Sem "artigos" no pedido, busca. Com eles, responde."""
    if pais in PAISES_SEM_ACESSO:
        raise PedidoRecusado(
            403,
            "A análise não funciona no seu país por uma regra do Gemini gratuito. "
            "Os exemplos prontos continuam disponíveis.",
        )
    relato, artigos, questoes = _conferir(pedido)
    assistente = assistente or _assistente()
    if artigos is not None and not all(a in assistente.registros for a in artigos):
        raise PedidoRecusado(400, "O pedido traz um artigo que não existe na base.")
    try:
        if artigos is None:
            achados = assistente.buscar(relato)
            return {
                "buscas": achados.buscas,
                "artigos": achados.artigos,
                "questoes": [q[:MAXIMO_DA_QUESTAO] for q in achados.questoes],
            }
        resposta = assistente.responder(relato, Achados([], artigos, questoes))
        return montar(resposta, assistente.registros)
    except CotaDoDiaAcabou as erro:
        raise PedidoRecusado(
            503,
            "As análises gratuitas de hoje acabaram. Elas voltam amanhã de manhã. "
            "Os exemplos prontos continuam disponíveis.",
        ) from erro
    except ErroDoGemini as erro:
        raise PedidoRecusado(
            503, "O Gemini está sobrecarregado e não respondeu. Tente de novo em um minuto."
        ) from erro


def _conferir(pedido: object) -> tuple[str, list[str] | None, list[str]]:
    if not isinstance(pedido, dict) or not isinstance(pedido.get("relato"), str):
        raise PedidoRecusado(400, "O pedido não traz o relato do caso.")
    relato = pedido["relato"].strip()
    if not relato:
        raise PedidoRecusado(400, "Escreva o caso antes de analisar.")
    if len(relato) > MAXIMO_DA_PERGUNTA:
        raise PedidoRecusado(
            400, f"O caso tem {len(relato)} caracteres. O máximo é {MAXIMO_DA_PERGUNTA}."
        )
    for nome, padrao in DADOS_PESSOAIS:
        if padrao.search(relato):
            raise PedidoRecusado(
                400, f"O texto parece ter {nome}. Apague antes de analisar: ele não muda a resposta."
            )
    artigos = pedido.get("artigos")
    if artigos is not None and not (
        isinstance(artigos, list)
        and 0 < len(artigos) <= ARTIGOS_POR_PERGUNTA
        and all(isinstance(a, str) for a in artigos)
    ):
        raise PedidoRecusado(400, "A lista de artigos do pedido não é válida.")
    questoes = pedido.get("questoes", [])
    if not (
        isinstance(questoes, list)
        and len(questoes) <= MAXIMO_DE_QUESTOES
        and all(isinstance(q, str) and len(q) <= MAXIMO_DA_QUESTAO for q in questoes)
    ):
        raise PedidoRecusado(400, "A lista de questões do pedido não é válida.")
    return relato, artigos, questoes


def montar(resposta: Resposta, registros: dict[str, dict]) -> dict:
    """A resposta com o texto dos artigos e o lugar exato de cada trecho citado."""
    documentos = ler_documentos()
    if resposta.recusou:
        lidos = [a.split(":") for a in resposta.buscados]
        return {
            "recusa": RECUSA,
            "lidos": [f"{documentos[d]['norma']}, {nome_do_artigo(n)}" for d, n in lidos],
        }
    return {
        "afirmacoes": [
            {
                "tema": a["tema"],
                "texto": a["texto"],
                "artigos": _artigos_citados(a["citacoes"], registros, documentos),
            }
            for a in resposta.afirmacoes
        ],
        "perguntas_ao_cliente": resposta.perguntas_ao_cliente,
        "sem_resposta": resposta.sem_resposta,
        "limite": LIMITE,
    }


def _artigos_citados(citacoes: list[dict], registros: dict, documentos: dict) -> list[dict]:
    """Um item por artigo, mesmo que a afirmação cite dois trechos dele."""
    artigos = []
    for chave in dict.fromkeys(c["artigo"] for c in citacoes):
        registro = registros[chave]
        documento = documentos[registro["documento"]]
        trechos = [c["trecho"] for c in citacoes if c["artigo"] == chave]
        pontos = [localizar(registro, t) for t in trechos]
        marcas: dict[int, list[tuple[int, int]]] = {}
        for trecho in trechos:
            for paragrafo, inicio, fim in destacar(registro, trecho):
                marcas.setdefault(paragrafo, []).append((inicio, fim))
        # Os decretos vêm de uma página da internet, então o número da página não ajuda ninguém.
        em_pdf = documento["fonte"].endswith(".pdf")
        artigos.append(
            {
                "documento": documento["titulo"],
                "norma": documento["norma"],
                "artigo": nome_do_artigo(registro["artigo"]),
                "dispositivos": list(dict.fromkeys(p.artigo for p in pontos)),
                "pagina": pontos[0].pagina if em_pdf else None,
                "fonte": documento["fonte"] + (f"#page={pontos[0].pagina}" if em_pdf else ""),
                "aviso": documento.get("avisos", {}).get(registro["artigo"]),
                "paragrafos": [
                    {
                        "texto": sem_notas_de_alteracao(p["texto"]),
                        "marcas": _juntar(marcas.get(i, [])),
                    }
                    for i, p in enumerate(registro["paragrafos"])
                ],
            }
        )
    return artigos


def _juntar(marcas: list[tuple[int, int]]) -> list[list[int]]:
    """Trechos que se sobrepõem viram um só."""
    juntas: list[list[int]] = []
    for inicio, fim in sorted(marcas):
        if juntas and inicio <= juntas[-1][1]:
            juntas[-1][1] = max(juntas[-1][1], fim)
        else:
            juntas.append([inicio, fim])
    return juntas
