"""Gera os vetores dos artigos e das perguntas: python -m consumidor.vetorizar

Só chama o Gemini para o que mudou. Precisa da variável GEMINI_API_KEY.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .avaliar import CASOS, CONJUNTOS, ler_casos, ler_perguntas
from .busca import BASE
from .gemini import ErroDoGemini, como_pergunta, gerar_embeddings
from .semantica import (
    VETORES,
    VetoresDesatualizados,
    gravar_vetores,
    ler_vetores,
    textos_para_embedding,
)


def atualizar(caminho: Path, textos: list[str]) -> None:
    try:
        ler_vetores(caminho, textos)
        print(f"{caminho.name}: já está atualizado")
    except VetoresDesatualizados:
        gravar_vetores(caminho, textos, gerar_embeddings(textos))
        print(f"{caminho.name}: {len(textos)} vetores gravados")


def main() -> int:
    try:
        atualizar(VETORES, textos_para_embedding(json.loads(BASE.read_text("utf-8"))))
        for caminho in CONJUNTOS.values():
            textos = [como_pergunta(p["texto"]) for p in ler_perguntas(caminho)]
            atualizar(caminho.with_suffix(".npz"), textos)
        atualizar(CASOS.with_suffix(".npz"), [como_pergunta(c["texto"]) for c in ler_casos()])
    except ErroDoGemini as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
