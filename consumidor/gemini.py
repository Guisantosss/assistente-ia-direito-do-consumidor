"""Embeddings do Gemini pela API REST, sem SDK. A chave vem da variável GEMINI_API_KEY."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

import numpy as np

MODELO = "gemini-embedding-2"
DIMENSOES = 768
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:batchEmbedContents"
POR_LOTE = 50
ESPERAS = (5, 20, 40, 60)  # segundos, quando o limite gratuito por minuto é atingido


class ErroDoGemini(Exception):
    pass


def como_pergunta(texto: str) -> str:
    """Formato que o gemini-embedding-2 pede para a pergunta de uma busca."""
    return f"task: search result | query: {texto}"


def como_documento(titulo: str, texto: str) -> str:
    """Formato que o gemini-embedding-2 pede para o texto que vai ser achado."""
    return f"title: {titulo} | text: {texto}"


def gerar_embeddings(textos: list[str]) -> np.ndarray:
    """Um vetor de tamanho 1 por texto, na mesma ordem."""
    vetores: list[list[float]] = []
    for i in range(0, len(textos), POR_LOTE):
        lote = textos[i : i + POR_LOTE]
        resposta = _enviar({"requests": [_pedido(t) for t in lote]})
        recebidos = [e["values"] for e in resposta["embeddings"]]
        if len(recebidos) != len(lote):
            raise ErroDoGemini(f"pedi {len(lote)} vetores e vieram {len(recebidos)}")
        vetores += recebidos
    matriz = np.array(vetores, dtype=np.float32)
    return matriz / np.linalg.norm(matriz, axis=1, keepdims=True)


def _pedido(texto: str) -> dict:
    return {
        "model": f"models/{MODELO}",
        "content": {"parts": [{"text": texto}]},
        "outputDimensionality": DIMENSOES,
    }


def _enviar(corpo: dict) -> dict:
    chave = os.environ.get("GEMINI_API_KEY")
    if not chave:
        raise ErroDoGemini("defina a variável GEMINI_API_KEY")
    pedido = urllib.request.Request(
        URL,
        data=json.dumps(corpo).encode(),
        headers={"content-type": "application/json", "x-goog-api-key": chave},
    )
    for espera in (*ESPERAS, None):
        try:
            with urllib.request.urlopen(pedido, timeout=60) as resposta:
                return json.load(resposta)
        except urllib.error.HTTPError as erro:
            if erro.code in (429, 500, 503) and espera is not None:
                time.sleep(espera)
                continue
            detalhe = erro.read().decode(errors="replace")[:300]
            raise ErroDoGemini(f"HTTP {erro.code}: {detalhe}") from erro
    raise AssertionError("inalcançável")
