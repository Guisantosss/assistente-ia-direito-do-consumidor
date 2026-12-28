import json

import pytest

from consumidor.avaliar import (
    CASOS,
    CASOS_NOVOS,
    PERGUNTAS,
    PERGUNTAS_EXTRAS,
    Medida,
    acertos,
    buscas,
    ler_casos,
    ler_perguntas,
    medir,
)
from consumidor.busca import BASE


@pytest.mark.parametrize(
    ("caminho", "total", "sem_resposta"), [(PERGUNTAS, 60, 15), (PERGUNTAS_EXTRAS, 15, 1)]
)
def test_perguntas_apontam_para_artigos_que_existem(caminho, total, sem_resposta):
    validos = {
        f"{r['documento']}:{r['artigo']}"
        for r in json.loads(BASE.read_text("utf-8"))
        if not r["vetado"]
    }
    perguntas = ler_perguntas(caminho)
    assert len({p["id"] for p in perguntas}) == len(perguntas) == total
    assert sum(not p["artigos"] for p in perguntas) == sem_resposta
    for p in perguntas:
        assert set(p["artigos"]) <= validos, p["texto"]
        assert bool(p["artigos"]) != ("fora" in p), p["texto"]


def test_posicao_e_acertos():
    pergunta = {"artigos": ["cdc:39", "cdc:40"]}
    segundo = Medida(pergunta, ["cdc:1", "cdc:40", "cdc:39"])
    fora = Medida(pergunta, ["cdc:1"])
    assert (segundo.posicao, fora.posicao) == (2, None)
    assert [acertos([segundo, fora], n) for n in (1, 2, 5)] == [0, 1, 1]


@pytest.mark.parametrize(
    ("caminho", "esperado"), [(PERGUNTAS, [30, 30, 44, 39]), (PERGUNTAS_EXTRAS, [8, 7, 14, 11])]
)
def test_busca_nao_piora_sem_ninguem_perceber(caminho, esperado):
    # Resultados publicados em docs/detalhes-tecnicos.md, na ordem da tabela. Se mudarem, atualize os dois lugares.
    perguntas = ler_perguntas(caminho)
    assert [acertos(medir(b, perguntas), 5) for b in buscas(caminho).values()] == esperado


@pytest.mark.parametrize(("caminho", "questoes", "fora"), [(CASOS, 33, 0), (CASOS_NOVOS, 30, 3)])
def test_casos_apontam_para_artigos_que_existem(caminho, questoes, fora):
    validos = {
        f"{r['documento']}:{r['artigo']}"
        for r in json.loads(BASE.read_text("utf-8"))
        if not r["vetado"]
    }
    casos = ler_casos(caminho)
    assert [c["id"] for c in casos] == list(range(1, 21))
    assert sum(len(c["questoes"]) for c in casos) == questoes
    assert sum("fora" in c for c in casos) == fora
    for caso in casos:
        assert caso["texto"] and bool(caso["questoes"]) != ("fora" in caso), caso["titulo"]
        for questao in caso["questoes"]:
            assert questao["artigos"] and set(questao["artigos"]) <= validos, questao["tema"]
