"""POST /api/caso: a função que a Vercel roda. As regras estão em consumidor/pagina.py."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from consumidor.pagina import Limitador, PedidoRecusado, atender  # noqa: E402

MAXIMO_DO_CORPO = 20_000  # bytes
limitador = Limitador()


class handler(BaseHTTPRequestHandler):  # a Vercel procura este nome
    def do_POST(self):
        try:
            pedido = self._ler()
            # A Vercel sobrescreve estes cabeçalhos, então o visitante não consegue forjá-los.
            limitador.contar(self.headers.get("x-real-ip", "local"))
            self._enviar(200, atender(pedido, self.headers.get("x-vercel-ip-country", "")))
        except PedidoRecusado as recusa:
            if recusa.__cause__:  # o motivo do Gemini vai para o registro da Vercel, sem o relato
                print(repr(recusa.__cause__), file=sys.stderr)
            self._enviar(recusa.status, {"erro": str(recusa)})

    def _ler(self) -> object:
        # Exigir JSON impede que um formulário de outro site use a cota pelo navegador da pessoa.
        if self.headers.get_content_type() != "application/json":
            raise PedidoRecusado(415, "O pedido precisa ser JSON.")
        try:
            tamanho = int(self.headers.get("content-length", ""))
        except ValueError:
            raise PedidoRecusado(411, "O pedido não informa o tamanho.") from None
        if not 0 <= tamanho <= MAXIMO_DO_CORPO:
            raise PedidoRecusado(413, "O pedido é grande demais.")
        try:
            return json.loads(self.rfile.read(tamanho))
        except ValueError:
            raise PedidoRecusado(400, "O pedido não é um JSON válido.") from None

    def _enviar(self, status: int, corpo: dict) -> None:
        dados = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(dados)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(dados)
