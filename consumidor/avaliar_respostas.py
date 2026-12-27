"""Mede as respostas do assistente: python -m consumidor.avaliar_respostas [--gerar]

Sem --gerar, só mostra o que está gravado em avaliacao/respostas.json, sem chamar o Gemini.
Com --gerar, faz as respostas e os julgamentos que faltam e grava a cada passo, então dá
para interromper e continuar. Se a instrução, o modelo ou os artigos buscados mudarem, as
respostas afetadas são refeitas.

- Artigo certo: das perguntas com resposta, quantas citam um dos artigos esperados. Recusar
  conta como erro.
- Recusa certa: das perguntas sem resposta, quantas o assistente recusa.
- Fidelidade: das respostas já julgadas, em quantas todas as afirmações são sustentadas pelos
  artigos citados, segundo outro modelo.
- Responde: das respostas já julgadas, quantas respondem mesmo ao que foi perguntado, segundo o
  mesmo juiz. Citar o artigo certo não basta: a resposta pode ser vaga.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .avaliar import CONJUNTOS, PASTA, ler_perguntas, vetores_das_perguntas
from .gemini import ErroDoGemini, gerar_json
from .responder import ARTIGOS_POR_PERGUNTA, ESQUEMA, INSTRUCAO, MODELO, Assistente

RESPOSTAS = PASTA / "respostas.json"
JUIZ = "gemini-3.8-flash"
POR_JULGAMENTO = 8
EM_PARALELO = 2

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
    return [
        {**p, "chave": f"{caminho.stem}:{p['id']}", "conjunto": conjunto}
        for conjunto, caminho in CONJUNTOS.items()
        for p in ler_perguntas(caminho)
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


def gerar_respostas() -> None:
    vetores = {}
    for caminho in CONJUNTOS.values():
        vetores |= vetores_das_perguntas(caminho)
    assistente = Assistente.da_base(vetores.__getitem__)
    respostas = ler_respostas()

    def versao(p: dict) -> str:
        textos = [assistente.texto(a) for a in assistente.buscar(p["texto"])]
        return _resumo(MODELO, INSTRUCAO, ESQUEMA, ARTIGOS_POR_PERGUNTA, p["texto"], textos)

    def responder(p: dict) -> dict[str, dict]:
        r = assistente.responder(p["texto"])
        return {
            p["chave"]: {
                "versao": versao(p),
                "modelo": MODELO,
                "pergunta": p["texto"],
                "buscados": r.buscados,
                "afirmacoes": r.afirmacoes,
                "problemas": r.problemas,
            }
        }

    def julgar(chaves: list[str]) -> dict[str, dict]:
        julgados = pedir_julgamento({c: respostas[c] for c in chaves}, assistente)
        return {c: respostas[c] | {"juiz": JUIZ, "julgamento": julgados[c]} for c in chaves}

    faltam = [
        p for p in perguntas_de_todos() if respostas.get(p["chave"], {}).get("versao") != versao(p)
    ]
    _em_paralelo(responder, faltam, respostas)
    sem_juiz = [c for c, r in respostas.items() if r["afirmacoes"] and "julgamento" not in r]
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
    com = [p for p in perguntas if p["artigos"]]
    sem = [p for p in perguntas if not p["artigos"]]
    julgadas = [r for p in perguntas if "julgamento" in (r := respostas[p["chave"]])]
    return {
        "Artigo certo": (
            sum(bool(citados(respostas[p["chave"]]) & set(p["artigos"])) for p in com),
            len(com),
        ),
        "Recusa certa": (sum(not respostas[p["chave"]]["afirmacoes"] for p in sem), len(sem)),
        "Fidelidade": (sum(fiel(r) for r in julgadas), len(julgadas)),
        "Responde": (sum(r["julgamento"]["responde"] for r in julgadas), len(julgadas)),
    }


def mostrar(perguntas: list[dict], respostas: dict[str, dict]) -> None:
    for conjunto in [*CONJUNTOS, None]:
        grupo = [p for p in perguntas if conjunto in (None, p["conjunto"])]
        print(f"\n{conjunto or 'Total'}")
        for nome, (n, total) in calcular(grupo, respostas).items():
            print(f"  {nome}: {n} de {total}" + (f" ({n / total:.0%})" if total else ""))
    if faltam := sum(bool(r["afirmacoes"]) and "julgamento" not in r for r in respostas.values()):
        print(f"\nFaltam julgar {faltam} respostas. Rode de novo com --gerar.")
    print("\nPara conferir:")
    for p in perguntas:
        r = respostas[p["chave"]]
        esperado = " ou ".join(p["artigos"]) or "recusa"
        if not r["afirmacoes"]:
            if p["artigos"]:
                print(f"  {p['chave']} recusou, esperado {esperado}: {p['texto']}")
            continue
        if not citados(r) & set(p["artigos"]):
            veio = ", ".join(sorted(citados(r)))
            print(f"  {p['chave']} citou {veio}, esperado {esperado}: {p['texto']}")
        if "julgamento" not in r:
            continue
        for a, j in zip(r["afirmacoes"], r["julgamento"]["afirmacoes"], strict=True):
            if not j["sustentada"]:
                print(f"  {p['chave']} infiel: {a['texto']}\n      juiz: {j['motivo']}")
        if not r["julgamento"]["responde"]:
            print(f"  {p['chave']} não responde: {r['julgamento']['motivo']}")


def main() -> int:
    if "--gerar" in sys.argv[1:]:
        try:
            gerar_respostas()
        except ErroDoGemini as erro:
            print(f"Erro: {erro}. O que já foi feito está gravado.", file=sys.stderr)
            return 1
    mostrar(perguntas_de_todos(), ler_respostas())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
