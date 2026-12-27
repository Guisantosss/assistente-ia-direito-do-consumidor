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
    texto = re.sub(r"[“”\"'‘’]", "", texto.lower())
    return " ".join(re.sub(r"[–—]", "-", texto).split())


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
    numero = registro["artigo"]
    ordinal = "º" if numero.isdigit() and int(numero) < 10 else ""
    return Dispositivo(", ".join([f"art. {numero}{ordinal}", *partes]), pagina)
