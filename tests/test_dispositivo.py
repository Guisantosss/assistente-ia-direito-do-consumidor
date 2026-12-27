import json

import pytest

from consumidor.busca import BASE
from consumidor.dispositivo import localizar

REGISTROS = {
    f"{r['documento']}:{r['artigo']}": r for r in json.loads(BASE.read_text("utf-8"))
}


@pytest.mark.parametrize(
    ("artigo", "trecho", "esperado"),
    [
        ("cdc:18", "respondem solidariamente pelos vícios de qualidade", "art. 18, caput"),
        ("cdc:18", "Não sendo o vício sanado no prazo máximo de trinta dias", "art. 18, § 1º"),
        ("cdc:18", "a restituição imediata da quantia paga", "art. 18, § 1º, II"),
        ("cdc:18", "os produtos cujos prazos de validade estejam vencidos", "art. 18, § 6º, I"),
        ("cdc:49", "os valores eventualmente pagos, a qualquer título", "art. 49, parágrafo único"),
        ("cdc:4", "pela presença do Estado no mercado de consumo", "art. 4º, II, “c”"),
        # No PDF, o inciso XII está no fim da linha do XI, que virou uma nota.
        ("cdc:39", "deixar de estipular prazo para o cumprimento", "art. 39, XII"),
        ("cdc:39", "XII - deixar de estipular prazo para o cumprimento", "art. 39, XII"),
        ("cdc:39", "recusar a venda de bens ou a prestação de serviços", "art. 39, IX"),
        ("cdc:47", "interpretadas de maneira mais favorável ao consumidor", "art. 47"),
    ],
)
def test_ponto_exato_do_artigo(artigo, trecho, esperado):
    assert localizar(REGISTROS[artigo], trecho).artigo == esperado


def test_pagina_e_trecho_que_atravessa_a_quebra_de_paragrafo():
    achado = localizar(
        REGISTROS["cdc:18"], "alternativamente e à sua escolha:\nI - a substituição do produto"
    )
    assert (achado.artigo, achado.pagina) == ("art. 18, § 1º", 6)


def test_trecho_que_nao_esta_no_artigo():
    assert localizar(REGISTROS["cdc:18"], "no prazo máximo de quarenta dias") is None
