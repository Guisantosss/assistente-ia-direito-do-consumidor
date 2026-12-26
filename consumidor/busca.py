"""Busca por palavras (BM25) nos artigos da base.

O resultado é sempre um artigo, porque é ele que a resposta vai citar. O índice pode ser
montado de dois jeitos:

- "artigo": cada artigo é um texto só;
- "paragrafo": cada parágrafo ou inciso é um texto, junto com o caput, e o artigo fica com
  a nota do seu melhor trecho. Artigos longos, como o 39 e o 51, deixam de ser punidos
  pelo tamanho.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import snowballstemmer
from rank_bm25 import BM25Okapi

BASE = Path(__file__).resolve().parent.parent / "data" / "artigos.json"

# Só palavras de ligação. Palavras do assunto, como "prazo" ou "loja", ficam.
PALAVRAS_VAZIAS = set(
    """a ao aos as o os à às um uma uns umas de da do das dos em no na nos nas num numa por
    pelo pela pelos pelas para pra pro com sem e ou que se como qual quais quando quanto
    quantos quantas quem onde eu ele ela eles elas me meu minha seu sua isso esse essa este
    esta lhe é são foi ser não já mais mas também só até""".split()
)
PARENTESES = re.compile(r"\((?:[^()]|\([^()]*\))*\)")
ALTERACAO = re.compile(r"acrescid|redação|transformado|vetado|renumerad|publicad", re.I)
_radical = snowballstemmer.stemmer("portuguese")


@dataclass(frozen=True)
class Resultado:
    documento: str
    artigo: str
    nota: float

    @property
    def id(self) -> str:
        return f"{self.documento}:{self.artigo}"


def sem_notas_de_alteracao(texto: str) -> str:
    """Tira "(Inciso acrescido pela Lei nº ...)", que repete palavras sem dizer nada."""
    return PARENTESES.sub(lambda m: "" if ALTERACAO.search(m[0]) else m[0], texto)


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def termos(texto: str) -> list[str]:
    """Palavras em minúsculas, reduzidas ao radical e sem acento."""
    palavras = [p for p in re.findall(r"[^\W_]+", texto.lower()) if p not in PALAVRAS_VAZIAS]
    return [_sem_acento(r) for r in _radical.stemWords(palavras)]


def _trechos(registro: dict, modo: str) -> list[str]:
    paragrafos = [sem_notas_de_alteracao(p["texto"]) for p in registro["paragrafos"]]
    if modo == "artigo":
        return [" ".join(paragrafos)]
    caput, *resto = paragrafos
    return [caput] + [f"{caput} {p}" for p in resto]


class BuscaBM25:
    def __init__(self, registros: list[dict], modo: str = "paragrafo"):
        if modo not in ("artigo", "paragrafo"):
            raise ValueError(f"modo desconhecido: {modo}")
        self._donos: list[tuple[str, str]] = []
        corpus = []
        for registro in registros:
            if registro["vetado"]:
                continue
            for trecho in _trechos(registro, modo):
                self._donos.append((registro["documento"], registro["artigo"]))
                corpus.append(termos(trecho))
        if not corpus:
            raise ValueError("a base de artigos está vazia")
        self._bm25 = BM25Okapi(corpus)

    @classmethod
    def da_base(cls, caminho: Path = BASE, modo: str = "paragrafo") -> BuscaBM25:
        return cls(json.loads(caminho.read_text("utf-8")), modo)

    def buscar(self, pergunta: str, k: int = 5) -> list[Resultado]:
        melhores: dict[tuple[str, str], float] = {}
        for dono, nota in zip(self._donos, self._bm25.get_scores(termos(pergunta))):
            if nota > 0:
                melhores[dono] = max(nota, melhores.get(dono, 0.0))
        ordem = sorted(melhores.items(), key=lambda item: -item[1])
        return [Resultado(doc, artigo, float(nota)) for (doc, artigo), nota in ordem[:k]]
