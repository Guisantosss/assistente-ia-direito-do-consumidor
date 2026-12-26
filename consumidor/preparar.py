"""Transforma os PDFs em data/artigos.json: python -m consumidor.preparar

Para com erro se faltar artigo ou se o texto do PDF vier quebrado, para que um documento
ruim nunca chegue à busca.
"""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

from .artigos import Artigo, separar_artigos
from .pdf import ler_pdf, proporcao_de_letras_soltas

DADOS = Path(__file__).resolve().parent.parent / "data"
MAXIMO_DE_LETRAS_SOLTAS = 0.005


class DocumentoInvalido(Exception):
    pass


def conferir(doc: dict, artigos: list[Artigo]) -> None:
    esperados = {str(n) for n in range(1, doc["ultimo_artigo"] + 1)} | set(doc["com_letra"])
    achados = {a.numero for a in artigos}
    problemas = []
    if faltam := esperados - achados:
        problemas.append(f"faltam os artigos {', '.join(sorted(faltam, key=_ordem))}")
    if sobram := achados - esperados:
        problemas.append(f"sobram os artigos {', '.join(sorted(sobram, key=_ordem))}")
    if vazios := [a.numero for a in artigos if not a.texto.strip()]:
        problemas.append(f"artigos sem texto: {', '.join(vazios)}")
    if problemas:
        raise DocumentoInvalido(f"{doc['arquivo']}: {'; '.join(problemas)}")


def _ordem(numero: str) -> tuple[int, str]:
    n, _, letra = numero.partition("-")
    return int(n), letra


def preparar(dados: Path = DADOS) -> list[dict]:
    documentos = tomllib.loads((dados / "documentos.toml").read_text("utf-8"))["documento"]
    registros = []
    for doc in documentos:
        caminho = dados / "pdfs" / doc["arquivo"]
        if not caminho.exists():
            raise DocumentoInvalido(f"{doc['arquivo']}: arquivo não encontrado em {caminho.parent}")
        linhas = ler_pdf(caminho)
        soltas = proporcao_de_letras_soltas(linhas)
        if soltas > MAXIMO_DE_LETRAS_SOLTAS:
            raise DocumentoInvalido(
                f"{doc['arquivo']}: texto quebrado ({soltas:.1%} de letras soltas)"
            )
        artigos = separar_artigos(linhas)
        conferir(doc, artigos)
        registros += [_registro(doc, a) for a in artigos]
    return registros


def _registro(doc: dict, artigo: Artigo) -> dict:
    return {
        "documento": doc["id"],
        "artigo": artigo.numero,
        "divisao": artigo.divisao,
        "pagina": artigo.pagina,
        "vetado": artigo.vetado,
        "paragrafos": [{"pagina": p.pagina, "texto": p.texto} for p in artigo.paragrafos],
    }


def main() -> int:
    try:
        registros = preparar()
    except DocumentoInvalido as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    destino = DADOS / "artigos.json"
    destino.write_text(json.dumps(registros, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{len(registros)} artigos gravados em {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
