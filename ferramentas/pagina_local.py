"""Abre a página no computador: python ferramentas/pagina_local.py [porta]"""

from __future__ import annotations

import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from api.caso import handler  # noqa: E402


class Pagina(handler, SimpleHTTPRequestHandler):
    """Arquivos de public/ no GET e a mesma função da Vercel no POST."""


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"http://localhost:{porta}")
    ThreadingHTTPServer(
        ("127.0.0.1", porta), partial(Pagina, directory=str(RAIZ / "public"))
    ).serve_forever()
