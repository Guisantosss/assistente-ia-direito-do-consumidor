import json

from consumidor.avaliar_respostas import calcular, ler_respostas, perguntas_de_todos
from consumidor.busca import BASE
from consumidor.responder import conferir


def resposta(artigo, sustentada=None, responde=True):
    r = {
        "buscados": [artigo, "cdc:7"],
        "afirmacoes": [{"texto": "a", "citacoes": [{"artigo": artigo, "trecho": "t"}]}],
    }
    if sustentada is not None:
        r["julgamento"] = {"afirmacoes": [{"sustentada": sustentada}], "responde": responde}
    return r


def test_medidas():
    perguntas = [
        {"chave": "certa", "artigos": ["cdc:1", "cdc:2"]},
        {"chave": "errada", "artigos": ["cdc:1"]},
        {"chave": "recusou", "artigos": ["cdc:1"]},
        {"chave": "fora", "artigos": []},
        {"chave": "inventou", "artigos": []},
        {"chave": "caso", "questoes": [{"artigos": ["cdc:5", "cdc:6"]}, {"artigos": ["cdc:7"]}]},
    ]
    respostas = {
        "certa": resposta("cdc:2", sustentada=True, responde=False),
        "errada": resposta("cdc:9", sustentada=False),
        "recusou": {"afirmacoes": []},
        "fora": {"afirmacoes": []},
        "inventou": resposta("cdc:1"),
        "caso": resposta("cdc:6"),
    }
    assert calcular(perguntas, respostas) == {
        "Artigo certo": (1, 3),
        "Recusa certa": (1, 2),
        "Questões na busca": (2, 2),
        "Questões cobertas": (1, 2),
        "Fidelidade": (1, 2),
        "Responde": (1, 2),
    }


def test_respostas_gravadas_cobrem_as_perguntas_e_citam_a_lei():
    registros = {
        f"{r['documento']}:{r['artigo']}": r for r in json.loads(BASE.read_text("utf-8"))
    }
    perguntas, respostas = perguntas_de_todos(), ler_respostas()
    assert {p["chave"]: p["texto"] for p in perguntas} == {
        c: r["pergunta"] for c, r in respostas.items()
    }
    for chave, r in respostas.items():
        assert conferir(r, registros) == [], chave
    medidas = calcular(perguntas, respostas)
    # Resultados publicados no README. Se mudarem, atualize os dois lugares.
    assert (medidas["Artigo certo"], medidas["Recusa certa"]) == ((56, 59), (16, 16))
