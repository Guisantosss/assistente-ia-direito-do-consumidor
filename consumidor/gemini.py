"""Embeddings e respostas do Gemini pela API REST, sem SDK. A chave vem da variável GEMINI_API_KEY."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable

import numpy as np

MODELO = "gemini-embedding-2"
DIMENSOES = 768
URL = "https://generativelanguage.googleapis.com/v1beta/models"
POR_LOTE = 50
ESPERAS = (5, 20, 40, 60)  # segundos, quando passa do limite por minuto ou o modelo está cheio


class ErroDoGemini(Exception):
    pass


class CotaDoDiaAcabou(ErroDoGemini):
    pass


def como_pergunta(texto: str) -> str:
    """Formato que o gemini-embedding-2 pede para a pergunta de uma busca."""
    return f"task: search result | query: {texto}"


def como_documento(titulo: str, texto: str) -> str:
    """Formato que o gemini-embedding-2 pede para o texto que vai ser achado."""
    return f"title: {titulo} | text: {texto}"


def gerar_embeddings(textos: list[str], esperas: tuple[int, ...] = ESPERAS) -> np.ndarray:
    """Um vetor de tamanho 1 por texto, na mesma ordem."""
    vetores: list[list[float]] = []
    for i in range(0, len(textos), POR_LOTE):
        lote = textos[i : i + POR_LOTE]
        corpo = {"requests": [_pedido(t) for t in lote]}
        resposta = _enviar(MODELO, "batchEmbedContents", corpo, esperas)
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


def gerar_json(
    modelo: str,
    instrucao: str,
    mensagem: str,
    esquema: dict,
    pensar: str | None = None,
    esperas: tuple[int, ...] = ESPERAS,
    ao_pedir: Callable[[], None] | None = None,
) -> dict:
    """Pede uma resposta no formato do esquema. A instrução vai separada da mensagem.

    "pensar" é quanto o modelo raciocina antes de responder: low, medium ou high.
    "ao_pedir" é chamada antes de cada tentativa, porque as que falham também gastam cota.
    """
    resposta = _enviar(
        modelo,
        "generateContent",
        {
            "systemInstruction": {"parts": [{"text": instrucao}]},
            "contents": [{"role": "user", "parts": [{"text": mensagem}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": esquema,
                **({"thinkingConfig": {"thinkingLevel": pensar}} if pensar else {}),
            },
        },
        esperas,
        ao_pedir,
    )
    candidato = (resposta.get("candidates") or [{}])[0]
    if candidato.get("finishReason") != "STOP":
        raise ErroDoGemini(f"resposta interrompida: {candidato.get('finishReason', 'vazia')}")
    partes = candidato["content"]["parts"]
    try:
        return json.loads("".join(p.get("text", "") for p in partes if not p.get("thought")))
    except json.JSONDecodeError as erro:
        raise ErroDoGemini("a resposta não veio em JSON") from erro


def _enviar(
    modelo: str,
    metodo: str,
    corpo: dict,
    esperas: tuple[int, ...] = ESPERAS,
    ao_pedir: Callable[[], None] | None = None,
) -> dict:
    chave = os.environ.get("GEMINI_API_KEY")
    if not chave:
        raise ErroDoGemini("defina a variável GEMINI_API_KEY")
    pedido = urllib.request.Request(
        f"{URL}/{modelo}:{metodo}",
        data=json.dumps(corpo).encode(),
        headers={"content-type": "application/json", "x-goog-api-key": chave},
    )
    for espera in (*esperas, None):
        if ao_pedir:
            ao_pedir()
        try:
            with urllib.request.urlopen(pedido, timeout=300) as resposta:
                return json.load(resposta)
        except urllib.error.HTTPError as erro:
            detalhe = erro.read().decode(errors="replace")
            if "PerDay" in detalhe:
                raise CotaDoDiaAcabou(f"acabou a cota gratuita de hoje do {modelo}") from erro
            if erro.code in (429, 500, 502, 503) and espera is not None:
                time.sleep(espera)
                continue
            raise ErroDoGemini(f"HTTP {erro.code}: {detalhe[:300]}") from erro
        except (urllib.error.URLError, TimeoutError) as erro:
            if espera is None:
                raise ErroDoGemini(f"sem resposta do Gemini: {erro}") from erro
            time.sleep(espera)
    raise AssertionError("inalcançável")
