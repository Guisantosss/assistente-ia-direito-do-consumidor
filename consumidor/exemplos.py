"""Exemplos prontos da página: python -m consumidor.exemplos

São respostas gravadas da avaliação, sem retoque. Abrem na hora e funcionam mesmo quando a cota
gratuita do dia acabou.
"""

from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path

from .avaliar_respostas import ler_respostas
from .busca import BASE
from .pagina import montar
from .responder import Resposta

EXEMPLOS = Path(__file__).resolve().parent.parent / "public" / "exemplos.json"
CASOS = {
    "casos:8": "Queda no supermercado",
    "casos:4": "TV com outro preço no caixa",
    "casos:10": "Cobrança depois de cancelar",
}


def exemplos() -> list[dict]:
    registros = {
        f"{r['documento']}:{r['artigo']}": r for r in json.loads(BASE.read_text("utf-8"))
    }
    respostas = ler_respostas()
    campos = {f.name for f in fields(Resposta)}
    return [
        {
            "titulo": titulo,
            "relato": respostas[chave]["pergunta"],
            "buscas": respostas[chave]["buscas"],
            "resposta": montar(
                Resposta(**{c: v for c, v in respostas[chave].items() if c in campos}), registros
            ),
        }
        for chave, titulo in CASOS.items()
    ]


def em_json() -> str:
    return json.dumps(exemplos(), ensure_ascii=False, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    EXEMPLOS.write_text(em_json(), "utf-8")
