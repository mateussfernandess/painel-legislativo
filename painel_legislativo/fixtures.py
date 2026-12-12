"""Cliente falso que responde a partir de respostas JSON gravadas (tests/fixtures).

O arquivo ``manifesto.json`` mapeia cada URL (com parâmetros ordenados) para um
arquivo de resposta. Usado nos testes e no comando ``demo``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .cliente_http import ClienteHTTP
from .coleta import coletar_tudo


class ClienteFixtures:
    def __init__(self, pasta: Path | str) -> None:
        self.pasta = Path(pasta)
        self.manifesto: dict[str, str] = json.loads((self.pasta / "manifesto.json").read_text(encoding="utf-8"))
        self.chamadas: list[str] = []

    @property
    def anos(self) -> list[int]:
        return json.loads((self.pasta / "anos.json").read_text(encoding="utf-8"))

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        chave = ClienteHTTP.montar_url(url, params)
        self.chamadas.append(chave)
        if chave not in self.manifesto:
            raise KeyError(f"URL sem fixture gravada: {chave}")
        return json.loads((self.pasta / self.manifesto[chave]).read_text(encoding="utf-8"))


def pacote_das_fixtures(pasta: Path | str) -> dict:
    cliente = ClienteFixtures(pasta)
    return coletar_tudo(cliente, cliente.anos)
