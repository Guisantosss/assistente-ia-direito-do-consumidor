"""Mede a busca com as perguntas de avaliação: python -m consumidor.avaliar

Só entram as perguntas que têm resposta nos documentos. As outras servem para medir se o
assistente sabe dizer que não encontrou, e isso depende da etapa de resposta.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .busca import BuscaBM25
from .gemini import como_pergunta
from .semantica import BuscaCombinada, BuscaSemantica, ler_vetores

PASTA = Path(__file__).resolve().parent.parent / "avaliacao"
PERGUNTAS = PASTA / "perguntas.toml"
PERGUNTAS_EXTRAS = PASTA / "perguntas-extras.toml"
CASOS = PASTA / "casos.toml"
CASOS_NOVOS = PASTA / "casos-novos.toml"
CONJUNTOS_DE_CASOS = {"Casos": CASOS, "Casos novos": CASOS_NOVOS}
CONJUNTOS = {"Primeiro conjunto": PERGUNTAS, "Perguntas extras": PERGUNTAS_EXTRAS}


@dataclass(frozen=True)
class Medida:
    pergunta: dict
    achados: list[str]

    @property
    def posicao(self) -> int | None:
        """Posição, a partir de 1, do primeiro artigo que responde à pergunta."""
        for i, achado in enumerate(self.achados, start=1):
            if achado in self.pergunta["artigos"]:
                return i
        return None


def ler_perguntas(caminho: Path = PERGUNTAS) -> list[dict]:
    return tomllib.loads(caminho.read_text("utf-8"))["pergunta"]


def ler_casos(caminho: Path = CASOS) -> list[dict]:
    return tomllib.loads(caminho.read_text("utf-8"))["caso"]


def cobertas(caso: dict, artigos: Iterable[str]) -> int:
    """Quantas questões do caso têm pelo menos um dos seus artigos entre os que vieram."""
    return sum(bool(set(q["artigos"]) & set(artigos)) for q in caso["questoes"])


def medir(busca, perguntas: list[dict], k: int = 5) -> list[Medida]:
    return [
        Medida(p, [r.id for r in busca.buscar(p["texto"], k)]) for p in perguntas if p["artigos"]
    ]


def questoes_achadas(busca, casos: list[dict], k: int = 8) -> int:
    return sum(cobertas(c, [r.id for r in busca.buscar(c["texto"], k)]) for c in casos)


def acertos(medidas: list[Medida], ate: int) -> int:
    return sum(m.posicao is not None and m.posicao <= ate for m in medidas)


def vetores_das_perguntas(caminho: Path) -> dict[str, np.ndarray]:
    textos = [p["texto"] for p in (ler_casos() if caminho == CASOS else ler_perguntas(caminho))]
    vetores = ler_vetores(caminho.with_suffix(".npz"), [como_pergunta(t) for t in textos])
    return dict(zip(textos, vetores, strict=True))


def buscas(caminho: Path = PERGUNTAS) -> dict:
    bm25 = BuscaBM25.da_base()
    semantica = BuscaSemantica.da_base(vetores_das_perguntas(caminho).__getitem__)
    return {
        "BM25, artigo inteiro": BuscaBM25.da_base(modo="artigo"),
        "BM25, por parágrafo": bm25,
        "Embeddings": semantica,
        "BM25 e embeddings": BuscaCombinada(bm25, semantica),
    }


def main() -> None:
    for conjunto, caminho in CONJUNTOS.items():
        perguntas = ler_perguntas(caminho)
        for nome, busca in buscas(caminho).items():
            mostrar(f"{conjunto}: {nome}", medir(busca, perguntas))
    casos = ler_casos()
    print(f"\nCasos: questões com artigo certo entre os 8 ({sum(len(c['questoes']) for c in casos)})")
    for nome, busca in buscas(CASOS).items():
        print(f"  {nome}: {questoes_achadas(busca, casos)}")


def mostrar(titulo: str, medidas: list[Medida]) -> None:
    total = len(medidas)
    print(f"\n{titulo} ({total} perguntas)")
    for ate in (1, 3, 5):
        n = acertos(medidas, ate)
        print(f"  artigo certo entre os {ate} primeiros: {n} ({n / total:.0%})")
    if erros := [m for m in medidas if m.posicao is None]:
        print("  não achou:")
        for m in erros:
            print(f"    {m.pergunta['id']:>2}. {m.pergunta['texto']}")
            esperado = " ou ".join(m.pergunta["artigos"])
            print(f"        esperado {esperado}; veio {', '.join(m.achados) or 'nada'}")


if __name__ == "__main__":
    main()
