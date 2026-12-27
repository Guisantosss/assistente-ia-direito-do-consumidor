"""Busca por sentido (embeddings) e a combinação dela com o BM25.

Os vetores dos trechos e das perguntas de avaliação ficam gravados no repositório, então
medir a busca e rodar os testes não gasta a cota do Gemini. Cada arquivo guarda também um
resumo dos textos: se a base mudar e os vetores não, a carga para com erro.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .busca import BASE, Resultado, melhores_artigos, trechos_da_base
from .gemini import DIMENSOES, MODELO, como_documento

VETORES = BASE.with_name("vetores.npz")
# Constante usual da fusão por posição (Cormack et al., 2009). Não foi ajustada aqui.
K_DA_FUSAO = 60
CANDIDATOS = 50


class VetoresDesatualizados(Exception):
    pass


def textos_para_embedding(registros: list[dict]) -> list[str]:
    return [
        como_documento(r["divisao"] or "none", trecho) for r, trecho in trechos_da_base(registros)
    ]


def _resumo(textos: list[str]) -> str:
    conteudo = json.dumps([MODELO, DIMENSOES, textos], ensure_ascii=False)
    return hashlib.sha256(conteudo.encode()).hexdigest()


def gravar_vetores(caminho: Path, textos: list[str], vetores: np.ndarray) -> None:
    np.savez_compressed(caminho, vetores=vetores.astype(np.float16), resumo=_resumo(textos))


def ler_vetores(caminho: Path, textos: list[str]) -> np.ndarray:
    if not caminho.exists():
        raise VetoresDesatualizados(f"{caminho.name} não existe: rode python -m consumidor.vetorizar")
    with np.load(caminho) as arquivo:
        if str(arquivo["resumo"]) != _resumo(textos):
            raise VetoresDesatualizados(
                f"{caminho.name} não corresponde aos textos: rode python -m consumidor.vetorizar"
            )
        return arquivo["vetores"].astype(np.float32)


class BuscaSemantica:
    def __init__(
        self,
        registros: list[dict],
        vetores: np.ndarray,
        vetor_da_pergunta: Callable[[str], np.ndarray],
    ):
        self._donos = [(r["documento"], r["artigo"]) for r, _ in trechos_da_base(registros)]
        if len(self._donos) != len(vetores):
            raise ValueError(f"{len(self._donos)} trechos e {len(vetores)} vetores")
        self._vetores = vetores
        self._vetor_da_pergunta = vetor_da_pergunta

    @classmethod
    def da_base(cls, vetor_da_pergunta: Callable[[str], np.ndarray]) -> BuscaSemantica:
        registros = json.loads(BASE.read_text("utf-8"))
        vetores = ler_vetores(VETORES, textos_para_embedding(registros))
        return cls(registros, vetores, vetor_da_pergunta)

    def buscar(self, pergunta: str, k: int = 5) -> list[Resultado]:
        return self.buscar_por_vetor(self._vetor_da_pergunta(pergunta), k)

    def buscar_por_vetor(self, vetor: np.ndarray, k: int = 5) -> list[Resultado]:
        return melhores_artigos(self._donos, self._vetores @ vetor, k)


class BuscaCombinada:
    """Soma 1 / (60 + posição) de cada busca: vale a posição, não a nota, que não se compara."""

    def __init__(self, *buscas):
        self._buscas = buscas

    def buscar(self, pergunta: str, k: int = 5) -> list[Resultado]:
        notas: dict[tuple[str, str], float] = {}
        for busca in self._buscas:
            for posicao, r in enumerate(busca.buscar(pergunta, CANDIDATOS), start=1):
                dono = (r.documento, r.artigo)
                notas[dono] = notas.get(dono, 0.0) + 1 / (K_DA_FUSAO + posicao)
        return melhores_artigos(list(notas), list(notas.values()), k)
