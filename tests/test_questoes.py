import numpy as np

from consumidor.busca import Resultado
from consumidor.questoes import CONFERENCIA, BuscaPorQuestoes, revezar


def test_revezar_da_um_lugar_para_cada_busca_e_nao_repete():
    listas = [["a", "b", "c"], ["a", "d"], ["e", "f", "g"]]
    assert revezar(listas, 5) == ["a", "e", "b", "d", "f"]
    assert revezar([], 5) == []


class SemanticaFalsa:
    """O vetor é o número da busca, e cada busca acha um artigo com esse número."""

    def buscar_por_vetor(self, vetor, k):
        return [Resultado("cdc", str(int(vetor[0])), 1.0)]


def test_relato_original_vem_na_frente_das_buscas_escritas_pelo_modelo():
    pedidos = []

    def embeddings(textos):
        pedidos.extend(textos)
        return np.arange(len(textos)).reshape(-1, 1)

    questoes = [
        {"questao": "O celular pifou", "busca": "vício do produto"},
        {"questao": "Sem busca", "busca": " "},
        {"questao": "Dá tempo de reclamar?", "busca": "prazo"},
    ]
    saida = {"assuntos": [], "questoes": questoes}
    busca = BuscaPorQuestoes(SemanticaFalsa(), lambda *_: saida, embeddings)
    achados = busca.buscar("meu celular pifou", 8)
    assert achados.buscas == ["vício do produto", "prazo"]
    assert achados.questoes == ["O celular pifou", "Dá tempo de reclamar?"]
    assert achados.artigos == ["cdc:0", "cdc:1", "cdc:2"]
    assert "meu celular pifou" in pedidos[0] and "vício do produto" in pedidos[1]


def test_assunto_marcado_vira_questao_e_busca():
    saida = {
        "assuntos": ["nome_negativado", "defeito", "nome_negativado"],
        "questoes": [{"questao": "O celular pifou", "busca": "vício do produto"}],
    }
    busca = BuscaPorQuestoes(
        SemanticaFalsa(), lambda *_: saida, lambda textos: np.arange(len(textos)).reshape(-1, 1)
    )
    achados = busca.buscar("meu celular pifou", 8)
    fixas = [CONFERENCIA["defeito"], CONFERENCIA["nome_negativado"]]
    assert achados.questoes == ["O celular pifou", *(questao for questao, _ in fixas)]
    assert achados.buscas == ["vício do produto", *(busca for _, busca in fixas)]
