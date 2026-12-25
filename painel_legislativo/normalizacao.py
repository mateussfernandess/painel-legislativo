"""Transforma o pacote bruto em três tabelas: proposicoes, tramitacoes e votacoes."""

from __future__ import annotations

import re
from datetime import date, datetime

import pandas as pd

SEM_SITUACAO = "Sem situação informada"

# Situações que indicam que a PEC não está mais em tramitação (heurística para a Câmara;
# o Senado informa isso diretamente no campo "tramitando").
_ENCERRADA = re.compile(
    r"arquivad|transformad[oa] em|retirad|prejudicad|rejeitad|promulgad|enviad[oa] ao senado|remetid",
    re.IGNORECASE,
)

COLUNAS_PROPOSICOES = [
    "casa", "id", "identificacao", "numero", "ano", "ementa", "data_apresentacao",
    "situacao", "orgao_atual", "data_ultima_movimentacao", "tramitando", "url",
]
COLUNAS_TRAMITACOES = ["casa", "id_proposicao", "sequencia", "data_hora", "orgao", "descricao", "situacao"]
COLUNAS_VOTACOES = [
    "casa", "id_votacao", "id_proposicao", "data", "orgao", "descricao", "aprovada",
    "votos_sim", "votos_nao", "votos_abstencao",
]


def para_datahora(valor: str | None) -> datetime | None:
    """Aceita '2025-02-06', '2025-02-06T15:42' ou '2025-02-06T15:42:00.123'.

    Frações de segundo são descartadas; texto inválido vira ``None`` em vez de erro.
    """
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor)[:19])
    except ValueError:
        return None


def para_data(valor: str | None) -> date | None:
    """Mesmos formatos de ``para_datahora``, devolvendo só a data."""
    dh = para_datahora(valor)
    return dh.date() if dh else None


def _texto(valor) -> str:
    return " ".join(str(valor).split()) if valor else ""


def _int_ou_none(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def normalizar_camara(bruto: dict) -> tuple[list[dict], list[dict], list[dict]]:
    props, trams, vots = [], [], []
    for p in bruto.get("proposicoes", []):
        pid = str(p["id"])
        status = p.get("statusProposicao") or {}
        tram_brutas = bruto.get("tramitacoes", {}).get(pid, [])
        datas = [para_data(t.get("dataHora")) for t in tram_brutas] + [para_data(status.get("dataHora"))]
        datas = [d for d in datas if d]
        situacao = _texto(status.get("descricaoSituacao")) or SEM_SITUACAO
        props.append({
            "casa": "Câmara",
            "id": pid,
            "identificacao": f"PEC {p.get('numero')}/{p.get('ano')}",
            "numero": _int_ou_none(p.get("numero")),
            "ano": _int_ou_none(p.get("ano")),
            "ementa": _texto(p.get("ementa")),
            "data_apresentacao": para_data(p.get("dataApresentacao")),
            "situacao": situacao,
            "orgao_atual": status.get("siglaOrgao") or "",
            "data_ultima_movimentacao": max(datas) if datas else para_data(p.get("dataApresentacao")),
            "tramitando": not _ENCERRADA.search(situacao),
            "url": f"https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao={pid}",
        })
        for t in tram_brutas:
            trams.append({
                "casa": "Câmara",
                "id_proposicao": pid,
                "sequencia": _int_ou_none(t.get("sequencia")),
                # Converte aqui: pd.to_datetime numa coluna de textos deduz o formato pelo
                # primeiro valor e quebra se outro vier com segundos ou for inválido.
                "data_hora": para_datahora(t.get("dataHora")),
                "orgao": t.get("siglaOrgao") or "",
                "descricao": _texto(t.get("descricaoTramitacao")),
                "situacao": _texto(t.get("descricaoSituacao")),
            })
        for v in bruto.get("votacoes", {}).get(pid, []):
            aprov = v.get("aprovacao")
            vots.append({
                "casa": "Câmara",
                "id_votacao": str(v.get("id")),
                "id_proposicao": pid,
                "data": para_data(v.get("data")),
                "orgao": v.get("siglaOrgao") or "",
                "descricao": _texto(v.get("descricao")),
                "aprovada": None if aprov is None else bool(aprov),
                "votos_sim": None, "votos_nao": None, "votos_abstencao": None,
            })
    return props, trams, vots


def normalizar_senado(bruto: dict) -> tuple[list[dict], list[dict]]:
    props, vots = [], []
    for p in bruto.get("processos", []):
        pid = str(p["id"])
        props.append({
            "casa": "Senado",
            "id": pid,
            "identificacao": p.get("identificacao") or "",
            "numero": _int_ou_none(str(p.get("identificacao", "")).split(" ")[-1].split("/")[0]),
            "ano": _int_ou_none(str(p.get("identificacao", "")).split("/")[-1]),
            "ementa": _texto(p.get("ementa")),
            "data_apresentacao": para_data(p.get("dataApresentacao")),
            "situacao": _texto(p.get("situacaoAtual")) or SEM_SITUACAO,
            "orgao_atual": p.get("casaIdentificadora") or "",
            "data_ultima_movimentacao": para_data(p.get("dataSituacaoAtual"))
            or para_data(p.get("dataApresentacao")),
            "tramitando": str(p.get("tramitando", "")).strip().lower() == "sim",
            "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{p.get('codigoMateria')}",
        })
    resultado = {"A": True, "R": False}
    for v in bruto.get("votacoes", []):
        informe = v.get("informeLegislativo") or {}
        vots.append({
            "casa": "Senado",
            "id_votacao": str(v.get("codigoSessaoVotacao")),
            "id_proposicao": str(v.get("idProcesso")),
            "data": para_data(v.get("dataSessao")),
            "orgao": informe.get("siglaColegiado") or "PLEN",
            "descricao": _texto(v.get("descricaoVotacao")),
            "aprovada": resultado.get(v.get("resultadoVotacao")),
            "votos_sim": _int_ou_none(v.get("totalVotosSim")),
            "votos_nao": _int_ou_none(v.get("totalVotosNao")),
            "votos_abstencao": _int_ou_none(v.get("totalVotosAbstencao")),
        })
    return props, vots


def normalizar(pacote: dict) -> dict[str, pd.DataFrame]:
    props, trams, vots = [], [], []
    if pacote.get("camara"):
        p, t, v = normalizar_camara(pacote["camara"])
        props += p; trams += t; vots += v  # noqa: E702
    if pacote.get("senado"):
        p, v = normalizar_senado(pacote["senado"])
        props += p; vots += v  # noqa: E702

    proposicoes = pd.DataFrame(props, columns=COLUNAS_PROPOSICOES).drop_duplicates(["casa", "id"])
    tramitacoes = pd.DataFrame(trams, columns=COLUNAS_TRAMITACOES)
    votacoes = pd.DataFrame(vots, columns=COLUNAS_VOTACOES).drop_duplicates(["casa", "id_votacao"])
    for df, cols in (
        (proposicoes, ["data_apresentacao", "data_ultima_movimentacao"]),
        (votacoes, ["data"]),
    ):
        for c in cols:
            df[c] = pd.to_datetime(df[c])
    tramitacoes["data_hora"] = pd.to_datetime(tramitacoes["data_hora"])
    for c in ("votos_sim", "votos_nao", "votos_abstencao"):
        votacoes[c] = votacoes[c].astype("Int64")
    votacoes["aprovada"] = votacoes["aprovada"].astype("boolean")
    proposicoes["tramitando"] = proposicoes["tramitando"].astype(bool)
    for c in ("numero", "ano"):
        proposicoes[c] = proposicoes[c].astype("Int64")
    return {"proposicoes": proposicoes, "tramitacoes": tramitacoes, "votacoes": votacoes}
