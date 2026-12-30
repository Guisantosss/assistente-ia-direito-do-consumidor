"""Mede as respostas do assistente: python -m consumidor.avaliar_respostas [--gerar | --julgar]

Sem opção, só mostra o que está gravado em avaliacao/respostas.json, sem chamar o Gemini.
--gerar faz as respostas que faltam, e --julgar pede ao juiz os julgamentos que faltam. Os dois
gravam a cada passo, então dá para interromper e continuar. Se as instruções, os modelos ou a
base mudarem, as respostas são refeitas. Depois da opção, dá para escolher os conjuntos pelo nome
do arquivo: --gerar perguntas perguntas-extras.

- Artigo certo: das perguntas com resposta, quantas citam um dos artigos esperados. Recusar
  conta como erro.
- Recusa certa: das perguntas sem resposta, quantas o assistente recusa.
- Questões cobertas: das questões jurídicas dos casos, em quantas a resposta cita um dos artigos
  esperados. "Na busca" é a mesma conta com os artigos que a busca entregou ao modelo.
- Fora do CDC: dos casos que não são relação de consumo, em quantos o assistente recusa ou cita só
  os artigos que dizem quem é consumidor e fornecedor.
- Fidelidade: das respostas já julgadas, em quantas todas as afirmações são sustentadas pelos
  artigos citados, segundo outro modelo.
- Responde: das respostas já julgadas, quantas respondem mesmo ao que foi perguntado, segundo o
  mesmo juiz. Citar o artigo certo não basta: a resposta pode ser vaga.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import questoes, responder
from .avaliar import (
    CONJUNTOS,
    CONJUNTOS_DE_CASOS,
    PASTA,
    cobertas,
    ler_casos,
    ler_perguntas,
)
from .busca import BASE
from .gemini import CotaDoDiaAcabou, ErroDoGemini, gerar_json
from .questoes import Achados
from .responder import Assistente

RESPOSTAS = PASTA / "respostas.json"
USO = PASTA / ".uso-do-dia.json"
JUIZ = "gemini-3.6-flash"
POR_JULGAMENTO = 10
EM_PARALELO = 2
# O site no ar usa a mesma cota gratuita, de 500 pedidos por dia. A avaliação para antes do fim
# dela para sobrar pelo menos 75 casos para os visitantes.
PEDIDOS_POR_DIA = 350
# Dizem quem é consumidor e quem é fornecedor. Servem para explicar por que um caso está fora do CDC.
DEFINICOES = {"cdc:2", "cdc:3"}

INSTRUCAO_DO_JUIZ = """\
Você confere respostas sobre direito do consumidor. Cada item traz a pergunta, as afirmações \
que formam a resposta e o texto dos artigos citados.

Leia as afirmações em conjunto e no contexto da pergunta: uma pode completar a outra, e a \
resposta não precisa tratar de casos diferentes do perguntado.

Para cada afirmação, na ordem, marque "sustentada" como false se ela:
- diz algo que não está nos artigos, mesmo que seja verdade;
- troca prazo, valor, condição ou quem tem a obrigação;
- omite uma exceção ou condição que se aplica ao caso perguntado e leva o leitor ao erro.
Linguagem mais simples que a da lei não é problema.

Para a resposta inteira, marque "responde" como false se ela não responde à pergunta ou fica \
vaga, sem o dado concreto que os artigos trazem.

Em cada "motivo", explique em uma frase. Julgue todos os itens e devolva o mesmo "id"."""

ESQUEMA_DO_JUIZ = {
    "type": "object",
    "properties": {
        "julgamentos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "afirmacoes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "motivo": {"type": "string"},
                                "sustentada": {"type": "boolean"},
                            },
                            "required": ["motivo", "sustentada"],
                        },
                    },
                    "motivo": {"type": "string"},
                    "responde": {"type": "boolean"},
                },
                "required": ["id", "afirmacoes", "motivo", "responde"],
            },
        }
    },
    "required": ["julgamentos"],
}


def _resumo(*partes) -> str:
    return hashlib.sha256(json.dumps(partes, ensure_ascii=False).encode()).hexdigest()[:16]


def perguntas_de_todos() -> list[dict]:
    lidos = [(c, a, ler_perguntas(a)) for c, a in CONJUNTOS.items()]
    lidos += [(c, a, ler_casos(a)) for c, a in CONJUNTOS_DE_CASOS.items()]
    return [
        {**p, "chave": f"{caminho.stem}:{p['id']}", "conjunto": conjunto}
        for conjunto, caminho, perguntas in lidos
        for p in perguntas
    ]


def ler_respostas(caminho: Path = RESPOSTAS) -> dict[str, dict]:
    return json.loads(caminho.read_text("utf-8")) if caminho.exists() else {}


def _gravar(respostas: dict[str, dict]) -> None:
    RESPOSTAS.write_text(json.dumps(respostas, ensure_ascii=False, indent=1) + "\n", "utf-8")


def _em_paralelo(tarefa: Callable, itens: Iterable, respostas: dict[str, dict]) -> None:
    """Roda a tarefa para cada item e grava as respostas que ela devolve assim que chegam."""
    ordem = [p["chave"] for p in perguntas_de_todos()]
    with ThreadPoolExecutor(EM_PARALELO) as executor:
        futuros = [executor.submit(tarefa, item) for item in itens]
        try:
            for futuro in as_completed(futuros):
                novas = futuro.result()
                respostas |= novas
                _gravar({c: respostas[c] for c in ordem if c in respostas})
                print(f"pronto: {', '.join(novas)}", flush=True)
        except ErroDoGemini:
            executor.shutdown(cancel_futures=True)
            raise


def versao_da_busca(pergunta: str) -> str:
    """Muda quando muda qualquer coisa que influencia os artigos achados."""
    return _resumo(
        [
            questoes.MODELO,
            questoes.INSTRUCAO,
            questoes.ESQUEMA,
            questoes.CONFERENCIA,
            responder.ARTIGOS_POR_PERGUNTA,
        ],
        BASE.read_text("utf-8"),
        pergunta,
    )


def versao(pergunta: str) -> str:
    """Muda quando muda qualquer coisa que influencia a resposta."""
    return _resumo(
        versao_da_busca(pergunta),
        [responder.MODELO, responder.INSTRUCAO, responder.ESQUEMA, responder.PENSAR],
    )


class ContaPedidos:
    """Conta os pedidos do dia em um arquivo e para a avaliação quando chegam ao máximo."""

    def __init__(self, gerar=gerar_json, caminho: Path = USO, maximo: int = PEDIDOS_POR_DIA):
        self._gerar, self._caminho, self._maximo = gerar, caminho, maximo
        self._trava = threading.Lock()

    def __call__(self, *args, **opcoes) -> dict:
        return self._gerar(*args, **opcoes, ao_pedir=self._contar)

    def _contar(self) -> None:
        # A cota renova à meia-noite do horário do Pacífico.
        hoje = datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
        with self._trava:
            uso = json.loads(self._caminho.read_text("utf-8")) if self._caminho.exists() else {}
            feitos = uso.get(hoje, 0)
            if feitos >= self._maximo:
                raise CotaDoDiaAcabou(
                    f"a avaliação já fez {feitos} pedidos hoje, e o resto da cota é do site"
                )
            self._caminho.write_text(json.dumps({hoje: feitos + 1}), "utf-8")


def gerar_respostas(perguntas: list[dict]) -> None:
    assistente = Assistente.da_base(gerar=ContaPedidos())
    respostas = ler_respostas()

    def fazer(p: dict) -> dict[str, dict]:
        antiga = respostas.get(p["chave"], {})
        achados = None
        if antiga.get("versao_da_busca") == versao_da_busca(p["texto"]):
            achados = Achados(antiga["buscas"], antiga["buscados"], antiga["questoes"])
        achados = achados or assistente.buscar(p["texto"])
        r = assistente.responder(p["texto"], achados)
        return {
            p["chave"]: {
                "versao_da_busca": versao_da_busca(p["texto"]),
                "versao": versao(p["texto"]),
                "modelo": responder.MODELO,
                "pergunta": p["texto"],
                "questoes": achados.questoes,
                "buscas": r.buscas,
                "buscados": r.buscados,
                "afirmacoes": r.afirmacoes,
                "perguntas_ao_cliente": r.perguntas_ao_cliente,
                "sem_resposta": r.sem_resposta,
                "problemas": r.problemas,
            }
        }

    faltam = [
        p for p in perguntas if respostas.get(p["chave"], {}).get("versao") != versao(p["texto"])
    ]
    _em_paralelo(fazer, faltam, respostas)


def julgar_respostas(perguntas: list[dict]) -> None:
    assistente = Assistente.da_base()
    respostas = ler_respostas()

    def julgar(chaves: list[str]) -> dict[str, dict]:
        julgados = pedir_julgamento({c: respostas[c] for c in chaves}, assistente)
        return {c: respostas[c] | {"juiz": JUIZ, "julgamento": julgados[c]} for c in chaves}

    feitas = {p["chave"]: respostas[p["chave"]] for p in perguntas if p["chave"] in respostas}
    sem_juiz = [c for c, r in feitas.items() if r["afirmacoes"] and r.get("juiz") != JUIZ]
    lotes = [sem_juiz[i : i + POR_JULGAMENTO] for i in range(0, len(sem_juiz), POR_JULGAMENTO)]
    _em_paralelo(julgar, lotes, respostas)


def pedir_julgamento(lote: dict[str, dict], assistente: Assistente) -> dict[str, dict]:
    itens = [
        {
            "id": chave,
            "pergunta": r["pergunta"],
            "afirmacoes": [a["texto"] for a in r["afirmacoes"]],
            "artigos": {artigo: assistente.texto(artigo) for artigo in sorted(citados(r))},
        }
        for chave, r in lote.items()
    ]
    mensagem = json.dumps(itens, ensure_ascii=False, indent=1)
    saida = gerar_json(JUIZ, INSTRUCAO_DO_JUIZ, mensagem, ESQUEMA_DO_JUIZ)
    julgados = {j.pop("id"): j for j in saida["julgamentos"]}
    for chave, r in lote.items():
        if len(julgados.get(chave, {}).get("afirmacoes", [])) != len(r["afirmacoes"]):
            raise ErroDoGemini(f"o juiz não avaliou {chave} por inteiro")
    return julgados


def citados(resposta: dict) -> set[str]:
    return {c["artigo"] for a in resposta["afirmacoes"] for c in a["citacoes"]}


def fiel(resposta: dict) -> bool:
    return all(a["sustentada"] for a in resposta["julgamento"]["afirmacoes"])


def calcular(perguntas: list[dict], respostas: dict[str, dict]) -> dict[str, tuple[int, int]]:
    """Cada medida como (acertos, total)."""
    casos = [p for p in perguntas if "questoes" in p]
    fora = [c for c in casos if "fora" in c]
    com = [p for p in perguntas if p.get("artigos")]
    sem = [p for p in perguntas if p.get("artigos") == []]
    julgadas = [r for p in perguntas if "julgamento" in (r := respostas[p["chave"]])]
    questoes_dos_casos = sum(len(c["questoes"]) for c in casos)
    return {
        "Artigo certo": (
            sum(bool(citados(respostas[p["chave"]]) & set(p["artigos"])) for p in com),
            len(com),
        ),
        "Recusa certa": (sum(not respostas[p["chave"]]["afirmacoes"] for p in sem), len(sem)),
        "Questões na busca": (
            sum(cobertas(c, respostas[c["chave"]]["buscados"]) for c in casos),
            questoes_dos_casos,
        ),
        "Questões cobertas": (
            sum(cobertas(c, citados(respostas[c["chave"]])) for c in casos),
            questoes_dos_casos,
        ),
        "Fora do CDC": (sum(citados(respostas[c["chave"]]) <= DEFINICOES for c in fora), len(fora)),
        "Fidelidade": (sum(fiel(r) for r in julgadas), len(julgadas)),
        "Responde": (sum(r["julgamento"]["responde"] for r in julgadas), len(julgadas)),
    }


def mostrar(perguntas: list[dict], respostas: dict[str, dict]) -> None:
    for conjunto in dict.fromkeys(p["conjunto"] for p in perguntas):
        print(f"\n{conjunto}")
        grupo = [p for p in perguntas if p["conjunto"] == conjunto]
        for nome, (n, total) in calcular(grupo, respostas).items():
            if total:
                print(f"  {nome}: {n} de {total} ({n / total:.0%})")
    if faltam := sum(bool(r["afirmacoes"]) and "julgamento" not in r for r in respostas.values()):
        print(f"\nFaltam julgar {faltam} respostas. Rode com --julgar.")
    print("\nPara conferir:")
    for p in perguntas:
        r = respostas[p["chave"]]
        veio = ", ".join(sorted(citados(r))) or "nada (recusou)"
        for tema, esperados in _esperados(p):
            if esperados and not citados(r) & set(esperados):
                print(f"  {p['chave']} citou {veio}, esperado {' ou '.join(esperados)}: {tema}")
        if p.get("artigos") == [] and r["afirmacoes"]:
            print(f"  {p['chave']} citou {veio}, esperado recusa: {p['texto']}")
        if "fora" in p and not citados(r) <= DEFINICOES:
            print(f"  {p['chave']} citou {veio}, mas é {p['fora']}")
        if "julgamento" not in r:
            continue
        for a, j in zip(r["afirmacoes"], r["julgamento"]["afirmacoes"], strict=True):
            if not j["sustentada"]:
                print(f"  {p['chave']} infiel: {a['texto']}\n      juiz: {j['motivo']}")
        if not r["julgamento"]["responde"]:
            print(f"  {p['chave']} não responde: {r['julgamento']['motivo']}")


def _esperados(p: dict) -> list[tuple[str, list[str]]]:
    if "questoes" in p:
        return [(q["tema"], q["artigos"]) for q in p["questoes"]]
    return [(p["texto"], p["artigos"])]


def main() -> int:
    opcao, *nomes = sys.argv[1:] or [""]
    perguntas = perguntas_de_todos()
    if nomes:
        perguntas = [p for p in perguntas if p["chave"].split(":")[0] in nomes]
    passos = {"--gerar": gerar_respostas, "--julgar": julgar_respostas}
    if opcao in passos:
        try:
            passos[opcao](perguntas)
        except ErroDoGemini as erro:
            print(f"Erro: {erro}. O que já foi feito está gravado.", file=sys.stderr)
            return 1
    mostrar(perguntas, ler_respostas())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
