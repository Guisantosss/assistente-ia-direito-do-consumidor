import json

import pytest

from consumidor.avaliar_respostas import (
    ContaPedidos,
    calcular,
    ler_respostas,
    perguntas_de_todos,
)
from consumidor.busca import BASE
from consumidor.gemini import CotaDoDiaAcabou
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
        {"chave": "aluguel", "questoes": [], "fora": "lei do inquilinato"},
        {"chave": "trabalho", "questoes": [], "fora": "CLT"},
    ]
    respostas = {
        "certa": resposta("cdc:2", sustentada=True, responde=False),
        "errada": resposta("cdc:9", sustentada=False),
        "recusou": {"afirmacoes": []},
        "fora": {"afirmacoes": []},
        "inventou": resposta("cdc:1"),
        "caso": resposta("cdc:6"),
        "aluguel": resposta("cdc:18"),
        "trabalho": resposta("cdc:3"),
    }
    assert calcular(perguntas, respostas) == {
        "Artigo certo": (1, 3),
        "Recusa certa": (1, 2),
        "Questões na busca": (2, 2),
        "Questões cobertas": (1, 2),
        "Fora do CDC": (1, 2),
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
    # Resultados publicados em docs/detalhes-tecnicos.md. Se mudarem, atualize os dois lugares.
    vistas = calcular([p for p in perguntas if "questoes" not in p], respostas)
    assert vistas["Artigo certo"] == (58, 59)
    assert vistas["Recusa certa"] == (15, 16)
    assert vistas["Fidelidade"] == (59, 59)
    ajuste = calcular([p for p in perguntas if p["conjunto"] == "Casos"], respostas)
    assert ajuste["Questões cobertas"] == (30, 33)
    assert ajuste["Fidelidade"] == (17, 20)
    teste = calcular([p for p in perguntas if p["conjunto"] == "Casos novos"], respostas)
    assert teste["Questões na busca"] == (26, 30)
    assert teste["Questões cobertas"] == (25, 30)
    assert teste["Fora do CDC"] == (3, 3)
    assert teste["Fidelidade"] == (16, 17)


def test_avaliacao_para_antes_de_gastar_a_cota_do_site(tmp_path):
    uso = tmp_path / "uso.json"

    def gerar_na_segunda_tentativa(_modelo, ao_pedir):
        ao_pedir()
        ao_pedir()
        return {"ok": True}

    # As tentativas que falham também gastam cota, então cada uma conta.
    assert ContaPedidos(gerar_na_segunda_tentativa, uso, maximo=3)("m") == {"ok": True}
    with pytest.raises(CotaDoDiaAcabou):
        ContaPedidos(gerar_na_segunda_tentativa, uso, maximo=3)("m")
