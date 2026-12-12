"""Coleta de PECs, tramitações e votações nas APIs de dados abertos.

O resultado é um "pacote bruto" (dict serializável em JSON) com as respostas
quase sem transformação. A normalização fica em ``normalizacao.py``.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Protocol

log = logging.getLogger(__name__)

CAMARA = "https://dadosabertos.camara.leg.br/api/v2"
SENADO = "https://legis.senado.leg.br/dadosabertos"


class Cliente(Protocol):
    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any: ...


def _proxima_pagina(links: list[dict[str, str]]) -> str | None:
    for link in links or []:
        if link.get("rel") == "next":
            return link.get("href")
    return None


def listar_pecs_camara(cliente: Cliente, ano: int) -> list[dict]:
    """Lista PECs apresentadas na Câmara no ano, seguindo a paginação."""
    itens: list[dict] = []
    url: str | None = f"{CAMARA}/proposicoes"
    params: dict[str, Any] | None = {
        "siglaTipo": "PEC",
        "ano": ano,
        "itens": 100,
        "ordem": "ASC",
        "ordenarPor": "id",
    }
    while url:
        pagina = cliente.get_json(url, params)
        itens.extend(pagina.get("dados", []))
        url, params = _proxima_pagina(pagina.get("links", [])), None
    return itens


def coletar_camara(cliente: Cliente, anos: Iterable[int], com_votacoes: bool = True) -> dict:
    proposicoes, tramitacoes, votacoes = [], {}, {}
    for ano in anos:
        lista = listar_pecs_camara(cliente, ano)
        log.info("Câmara %s: %d PECs", ano, len(lista))
        for item in lista:
            pid = item["id"]
            detalhe = cliente.get_json(f"{CAMARA}/proposicoes/{pid}")
            proposicoes.append(detalhe.get("dados", item))
            tramitacoes[str(pid)] = cliente.get_json(f"{CAMARA}/proposicoes/{pid}/tramitacoes").get("dados", [])
            if com_votacoes:
                votacoes[str(pid)] = cliente.get_json(f"{CAMARA}/proposicoes/{pid}/votacoes").get("dados", [])
    return {"proposicoes": proposicoes, "tramitacoes": tramitacoes, "votacoes": votacoes}


def coletar_senado(cliente: Cliente, anos: Iterable[int], com_votacoes: bool = True) -> dict:
    processos, votacoes = [], []
    for ano in anos:
        lista = cliente.get_json(f"{SENADO}/processo", {"sigla": "PEC", "ano": ano}) or []
        log.info("Senado %s: %d PECs", ano, len(lista))
        processos.extend(lista)
        if com_votacoes:
            votos = cliente.get_json(f"{SENADO}/votacao", {"sigla": "PEC", "ano": ano}) or []
            for v in votos:
                # Remove os votos nominais individuais: não são usados e pesam no cache bruto.
                v.pop("votos", None)
            votacoes.extend(votos)
    return {"processos": processos, "votacoes": votacoes}


def coletar_tudo(cliente: Cliente, anos: Iterable[int], com_votacoes: bool = True) -> dict:
    anos = list(anos)
    pacote: dict[str, Any] = {"anos": anos, "camara": None, "senado": None, "erros": []}
    for casa, funcao in (("camara", coletar_camara), ("senado", coletar_senado)):
        try:
            pacote[casa] = funcao(cliente, anos, com_votacoes)
        except Exception as exc:  # noqa: BLE001 - uma casa fora do ar não deve derrubar a outra
            log.warning("Falha ao coletar %s: %s", casa, exc)
            pacote["erros"].append(f"{casa}: {exc}")
    return pacote
