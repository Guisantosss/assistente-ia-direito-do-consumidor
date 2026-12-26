"""Leitura dos PDFs: devolve as linhas de texto, cada uma com o número da página.

A página acompanha cada linha até o fim do processo, porque é ela que permite abrir
o PDF no lugar certo quando alguém clica na citação.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

# Palavras de uma letra que existem em português ou aparecem em leis: "a) ...", "Título I", "Lei n. 8.078".
LETRAS_SOLTAS_VALIDAS = set("aeoàéóivxlcdmn")


@dataclass(frozen=True)
class Linha:
    pagina: int  # começa em 1, como no leitor de PDF
    texto: str


def ler_pdf(caminho: Path) -> list[Linha]:
    paginas = [(p.extract_text() or "").splitlines() for p in PdfReader(caminho).pages]
    return limpar(paginas)


def limpar(paginas: list[list[str]]) -> list[Linha]:
    """Normaliza espaços e tira cabeçalho, rodapé e número de página."""
    paginas = [[t for linha in p if (t := " ".join(linha.split()))] for p in paginas]
    repetidas = _cabecalhos_e_rodapes(paginas)
    linhas = []
    for numero, pagina in enumerate(paginas, start=1):
        ultima = len(pagina) - 1
        for i, texto in enumerate(pagina):
            na_borda = i in (0, ultima)
            if na_borda and (_sem_numeros(texto) in repetidas or texto.isdigit()):
                continue
            linhas.append(Linha(numero, texto))
    return linhas


def _sem_numeros(texto: str) -> str:
    return re.sub(r"\d+", "#", texto)


def _cabecalhos_e_rodapes(paginas: list[list[str]]) -> set[str]:
    """Linhas de borda que se repetem em pelo menos metade das páginas."""
    if len(paginas) < 3:
        return set()
    bordas = Counter(
        borda for p in paginas if p for borda in {_sem_numeros(p[0]), _sem_numeros(p[-1])}
    )
    return {texto for texto, vezes in bordas.items() if vezes >= len(paginas) / 2}


def proporcao_de_letras_soltas(linhas: list[Linha]) -> float:
    """Mede texto quebrado, como "uti l iza" no lugar de "utiliza".

    Alguns PDFs guardam espaços no meio das palavras. Isso estraga a busca sem dar erro
    nenhum, então é melhor medir e recusar o arquivo.
    """
    palavras = re.findall(r"[^\W\d_ºª]+", " ".join(linha.texto for linha in linhas).lower())
    if not palavras:
        return 1.0
    soltas = sum(len(p) == 1 and p not in LETRAS_SOLTAS_VALIDAS for p in palavras)
    return soltas / len(palavras)
