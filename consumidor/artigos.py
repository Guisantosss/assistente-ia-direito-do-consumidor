"""Separa o texto de uma lei em artigos, guardando a página de cada parágrafo.

O artigo é a unidade de citação: é assim que uma lei é citada, e é fácil de conferir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .pdf import Linha

# "Art. 1º", "Art. 1o", "Art. 10.", "Art. 54-A."
ARTIGO = re.compile(r"^Art\.?\s*(\d+)\s*(?:[ºª°]|o\b)?\s*(?:[-–]\s*([A-Z])\b)?\s*[.\-–]?\s*(.*)$")
DIVISAO = re.compile(r"^(T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O)\s+([IVXLC]+(?:-[A-Z])?)\b\s*[-–]?\s*(.*)$", re.I)
NIVEIS = {"T": 0, "C": 1, "S": 2}
# Começo de parágrafo novo: "§ 1º", "Parágrafo único", inciso "IV -" ou alínea "a)".
PARAGRAFO = re.compile(r"^(§|Par[áa]grafo [úu]nico|[IVXLC]+(?:-[A-Z])?\s*[-–]\s|[a-z]\)\s)")
ASSINATURA = re.compile(r"^Bras[íi]lia,\s*(?:em\s+)?\d{1,2}\b")
# Em "obriga-" + "se" o hífen é da palavra; em "consu-" + "midor" é só quebra de linha.
# Um parágrafo novo só começa depois de pontuação. Sem isso, "o limite previsto no" + "§ 1º."
# viraria dois parágrafos.
FIM_DE_PARAGRAFO = re.compile(r"([.;:)\"”]|[;,]\s*(e|ou))$")
# Notas da Câmara no nome da divisão: "(Capítulo acrescido pela Lei nº 14.181, de 1º/7/2021)".
NOTA = re.compile(r"\s*\([^()]*\b(?:acrescid|reda[çc][ãa]o)[^()]*\)", re.I)
PRONOME = re.compile(r"^(se|lhes?|l[oa]s?|n[oa]s|me)\b")


@dataclass
class Paragrafo:
    pagina: int
    texto: str


@dataclass
class Artigo:
    numero: str  # "49" ou "54-A"
    divisao: str  # "Título I > Capítulo VI: Da Proteção Contratual"
    paragrafos: list[Paragrafo] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return "\n".join(p.texto for p in self.paragrafos)

    @property
    def pagina(self) -> int:
        return self.paragrafos[0].pagina

    @property
    def vetado(self) -> bool:
        return re.fullmatch(r"\(?vetado\b[^()]*\)?\.?", self.texto.strip(), re.I) is not None


def separar_artigos(linhas: list[Linha]) -> list[Artigo]:
    artigos: list[Artigo] = []
    divisoes: dict[int, str] = {}
    nivel_aberto: int | None = None  # divisão cujo nome ainda pode continuar na linha seguinte

    for linha in linhas:
        if artigos and ASSINATURA.match(linha.texto):
            break  # daqui em diante só há assinaturas e anexos

        if m := DIVISAO.match(linha.texto):
            # Ignora frases como "Capítulo V deste Código", que são texto corrido.
            if not m[3] or m[3][0].isupper():
                nivel_aberto = NIVEIS[m[1][0].upper()]
                divisoes = {n: t for n, t in divisoes.items() if n < nivel_aberto}
                nome = f"{m[1].capitalize()} {m[2].upper()}"
                divisoes[nivel_aberto] = f"{nome}: {m[3]}" if m[3] else nome
                continue

        m = ARTIGO.match(linha.texto)
        if m and _e_o_proximo(artigos, int(m[1]), m[2] or ""):
            nivel_aberto = None
            numero = f"{m[1]}-{m[2]}" if m[2] else m[1]
            divisao = NOTA.sub("", " > ".join(divisoes[n] for n in sorted(divisoes)))
            artigos.append(Artigo(numero, divisao, [Paragrafo(linha.pagina, m[3])]))
        elif nivel_aberto is not None:
            separador = " " if ":" in divisoes[nivel_aberto] else ": "
            divisoes[nivel_aberto] += separador + linha.texto
        elif artigos:
            _acrescentar(artigos[-1].paragrafos, linha)
    return artigos


def _e_o_proximo(artigos: list[Artigo], numero: int, letra: str) -> bool:
    """Só aceita o artigo seguinte da sequência.

    Assim, uma linha que começa com "Art. 5" dentro de outro artigo (uma referência, ou
    um decreto que altera outro) não abre um artigo falso.
    """
    if not artigos:
        return numero == 1 and not letra
    anterior, _, letra_anterior = artigos[-1].numero.partition("-")
    if letra:
        esperada = chr(ord(letra_anterior) + 1) if letra_anterior else "A"
        return numero == int(anterior) and letra == esperada
    return numero == int(anterior) + 1


def _acrescentar(paragrafos: list[Paragrafo], linha: Linha) -> None:
    ultimo = paragrafos[-1]
    if PARAGRAFO.match(linha.texto) and FIM_DE_PARAGRAFO.search(ultimo.texto):
        paragrafos.append(Paragrafo(linha.pagina, linha.texto))
    elif re.search(r"[^\W\d_]-$", ultimo.texto) and linha.texto[0].islower():
        inicio = ultimo.texto if PRONOME.match(linha.texto) else ultimo.texto[:-1]
        ultimo.texto = inicio + linha.texto
    else:
        ultimo.texto = f"{ultimo.texto} {linha.texto}".strip()
