import io
import json
import urllib.error

import numpy as np
import pytest

from consumidor import gemini
from consumidor.busca import Resultado
from consumidor.semantica import (
    BuscaCombinada,
    BuscaSemantica,
    VetoresDesatualizados,
    gravar_vetores,
    ler_vetores,
)

REGISTROS = [
    {
        "documento": "lei",
        "artigo": numero,
        "divisao": None,
        "vetado": vetado,
        "paragrafos": [{"pagina": 1, "texto": t} for t in textos],
    }
    for numero, textos, vetado in [
        ("1", ["caput", "I - inciso"], False),
        ("2", ["vetado"], True),
        ("3", ["outro"], False),
    ]
]
VETORES = np.array([[1, 0], [0, 1], [0.6, 0.8]], dtype=np.float32)


class BuscaFixa:
    def __init__(self, *artigos):
        self.artigos = artigos

    def buscar(self, pergunta, k):
        return [Resultado("lei", a, 1.0) for a in self.artigos][:k]


def test_artigo_vale_pelo_melhor_trecho_e_vetado_nao_desloca_os_vetores():
    busca = BuscaSemantica(REGISTROS, VETORES, lambda _: np.array([0, 1], dtype=np.float32))
    achados = busca.buscar("qualquer")
    assert [(a.artigo, round(a.nota, 2)) for a in achados] == [("1", 1.0), ("3", 0.8)]


def test_quantidade_de_vetores_diferente_da_base_para_com_erro():
    with pytest.raises(ValueError):
        BuscaSemantica(REGISTROS, VETORES[:2], lambda _: VETORES[0])


def test_combinada_favorece_quem_aparece_bem_nas_duas():
    busca = BuscaCombinada(BuscaFixa("1", "2", "3"), BuscaFixa("4", "2", "5"))
    assert busca.buscar("qualquer")[0].artigo == "2"


def test_vetores_de_outro_texto_sao_recusados(tmp_path):
    caminho = tmp_path / "v.npz"
    gravar_vetores(caminho, ["a", "b"], VETORES[:2])
    assert ler_vetores(caminho, ["a", "b"]).shape == (2, 2)
    with pytest.raises(VetoresDesatualizados):
        ler_vetores(caminho, ["a", "b mudou"])
    with pytest.raises(VetoresDesatualizados):
        ler_vetores(tmp_path / "nao_existe.npz", ["a"])


def test_embeddings_mantem_a_ordem_entre_lotes_e_saem_com_tamanho_1(monkeypatch):
    def enviar(modelo, metodo, corpo, esperas):
        textos = [p["content"]["parts"][0]["text"] for p in corpo["requests"]]
        return {"embeddings": [{"values": [int(t), 1]} for t in textos]}

    monkeypatch.setattr(gemini, "_enviar", enviar)
    vetores = gemini.gerar_embeddings([str(n) for n in range(gemini.POR_LOTE + 3)])
    assert np.allclose(vetores[:, 0] / vetores[:, 1], range(gemini.POR_LOTE + 3))
    assert np.allclose(np.linalg.norm(vetores, axis=1), 1)


def test_espera_e_tenta_de_novo_quando_passa_do_limite(monkeypatch):
    respostas = [urllib.error.HTTPError("u", 429, "limite", {}, io.BytesIO(b"")), None]
    esperas = []

    def abrir(pedido, timeout):
        if erro := respostas.pop(0):
            raise erro
        return io.BytesIO(json.dumps({"embeddings": []}).encode())

    monkeypatch.setenv("GEMINI_API_KEY", "teste")
    monkeypatch.setattr(gemini.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(gemini.time, "sleep", esperas.append)
    assert gemini._enviar("m", "metodo", {}) == {"embeddings": []}
    assert esperas == [gemini.ESPERAS[0]]


def test_sem_chave_explica_o_que_falta(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(gemini.ErroDoGemini, match="GEMINI_API_KEY"):
        gemini._enviar("m", "metodo", {})
