import json

from consumidor.avaliar import Medida, acertos, buscas, ler_perguntas, medir
from consumidor.busca import BASE


def test_perguntas_apontam_para_artigos_que_existem():
    validos = {
        f"{r['documento']}:{r['artigo']}"
        for r in json.loads(BASE.read_text("utf-8"))
        if not r["vetado"]
    }
    perguntas = ler_perguntas()
    assert len({p["id"] for p in perguntas}) == len(perguntas) == 60
    assert sum(not p["artigos"] for p in perguntas) == 15
    for p in perguntas:
        assert set(p["artigos"]) <= validos, p["texto"]
        assert bool(p["artigos"]) != ("fora" in p), p["texto"]


def test_posicao_e_acertos():
    pergunta = {"artigos": ["cdc:39", "cdc:40"]}
    segundo = Medida(pergunta, ["cdc:1", "cdc:40", "cdc:39"])
    fora = Medida(pergunta, ["cdc:1"])
    assert (segundo.posicao, fora.posicao) == (2, None)
    assert [acertos([segundo, fora], n) for n in (1, 2, 5)] == [0, 1, 1]


def test_busca_nao_piora_sem_ninguem_perceber():
    # Resultados publicados no README. Se um deles mudar, atualize os dois lugares.
    perguntas = ler_perguntas()
    certos = {nome: acertos(medir(b, perguntas), 5) for nome, b in buscas(perguntas).items()}
    assert certos == {
        "BM25, artigo inteiro": 30,
        "BM25, por parágrafo": 30,
        "Embeddings": 44,
        "BM25 e embeddings": 39,
    }
