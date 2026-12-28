"""Diz em que ponto do artigo está um trecho: caput, parágrafo, inciso ou alínea, e a página.

Quem calcula isso é o código, a partir do texto da lei. Se o modelo escrevesse "art. 18, § 1º,
II", não haveria como garantir que está certo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .busca import sem_notas_de_alteracao

PARAGRAFO = re.compile(r"§ ?(\d+)(º?)")
INCISO = re.compile(r"([IVXL]+(?:-[A-Z])?) [-–—] ")
ALINEA = re.compile(r"([a-z])\) ")
# Dois incisos podem estar na mesma linha do PDF, como "... de 23/11/1999 XII - deixar".
INCISO_NO_MEIO = re.compile(r"(?<=\s)([ivxl]+) - ")


@dataclass(frozen=True)
class Dispositivo:
    artigo: str
    """Como se escreve em uma petição: "art. 18, § 1º, II"."""
    pagina: int


def comparavel(texto: str) -> str:
    """Ignora só o que não muda o sentido: espaços, maiúsculas e o desenho das aspas."""
    return _limpo(texto).strip(" .;:,")


def _limpo(texto: str) -> str:
    return _limpo_com_origem(texto)[0]


def _limpo_com_origem(texto: str) -> tuple[str, list[int]]:
    """O texto comparável e, para cada caractere dele, a posição no texto original."""
    limpo, origem = [], []
    for posicao, caractere in enumerate(texto):
        if caractere in "“”\"'‘’":
            continue
        if caractere.isspace():
            if not limpo or limpo[-1] == " ":
                continue
            caractere = " "
        elif caractere in "–—":
            caractere = "-"
        for c in caractere.lower():
            limpo.append(c)
            origem.append(posicao)
    if limpo and limpo[-1] == " ":
        limpo.pop()
        origem.pop()
    return "".join(limpo), origem


def destacar(registro: dict, trecho: str) -> list[tuple[int, int, int]]:
    """Onde pintar o trecho: (parágrafo, início, fim), no texto sem as notas de alteração."""
    corpo, lugares = "", []
    for i, paragrafo in enumerate(registro["paragrafos"]):
        limpo, origem = _limpo_com_origem(sem_notas_de_alteracao(paragrafo["texto"]))
        corpo += limpo + " "
        lugares += [(i, posicao) for posicao in origem] + [(i, None)]
    procurado = comparavel(trecho)
    inicio = corpo.find(procurado)
    if inicio < 0:
        return []
    marcas: dict[int, list[int]] = {}
    for i, posicao in lugares[inicio : inicio + len(procurado)]:
        if posicao is not None:
            marcas.setdefault(i, []).append(posicao)
    return [(i, posicoes[0], posicoes[-1] + 1) for i, posicoes in marcas.items()]


def localizar(registro: dict, trecho: str) -> Dispositivo | None:
    """Onde o trecho começa. None se ele não estiver no artigo."""
    corpo, inicios = "", []
    for paragrafo in registro["paragrafos"]:
        inicios.append(len(corpo))
        corpo += _limpo(sem_notas_de_alteracao(paragrafo["texto"])) + " "
    posicao = corpo.find(comparavel(trecho))
    if posicao < 0:
        return None

    paragrafo = inciso = alinea = ""
    pagina = registro["paragrafos"][0]["pagina"]
    for inicio, p in zip(inicios, registro["paragrafos"], strict=True):
        if inicio > posicao:
            break
        pagina, texto = p["pagina"], p["texto"]
        if m := PARAGRAFO.match(texto):
            paragrafo, inciso, alinea = f"§ {m[1]}{m[2]}", "", ""
        elif texto.startswith("Parágrafo único"):
            paragrafo, inciso, alinea = "parágrafo único", "", ""
        elif m := INCISO.match(texto):
            inciso, alinea = m[1], ""
            for outro in INCISO_NO_MEIO.finditer(corpo, inicio + 1, posicao + 8):
                if outro.start() <= posicao:
                    inciso = outro[1].upper()
        elif m := ALINEA.match(texto):
            alinea = f"“{m[1]}”"
    partes = [p for p in (paragrafo, inciso, alinea) if p] or ["caput"]
    if len(registro["paragrafos"]) == 1:
        partes = []
    return Dispositivo(", ".join([nome_do_artigo(registro["artigo"]), *partes]), pagina)


def nome_do_artigo(numero: str) -> str:
    ordinal = "º" if numero.isdigit() and int(numero) < 10 else ""
    return f"art. {numero}{ordinal}"
