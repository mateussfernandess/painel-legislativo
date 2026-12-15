"""Métricas do painel, calculadas com SQL (DuckDB) sobre as tabelas normalizadas.

"Tempo parado" = dias entre a data de referência e a última movimentação
registrada da PEC (última tramitação na Câmara; data da situação atual no Senado).
"""

from __future__ import annotations

from datetime import date

import duckdb
import pandas as pd

FAIXAS = [
    (0, 30, "até 30 dias"),
    (31, 90, "31 a 90 dias"),
    (91, 180, "91 a 180 dias"),
    (181, 365, "181 dias a 1 ano"),
    (366, 730, "1 a 2 anos"),
    (731, None, "mais de 2 anos"),
]
# Faixas que só aparecem quando há PECs nelas.
FAIXA_SEM_DATA = "sem data de movimentação"
FAIXA_APOS_REF = "movimentação após a data de referência"


def _con(tabelas: dict[str, pd.DataFrame]) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    for nome, df in tabelas.items():
        con.register(nome, df)
    return con


def com_tempo_parado(tabelas: dict[str, pd.DataFrame], data_ref: date) -> pd.DataFrame:
    sql = """
        SELECT *, date_diff('day', CAST(data_ultima_movimentacao AS DATE), CAST(? AS DATE)) AS dias_parado
        FROM proposicoes
    """
    with _con(tabelas) as con:
        return con.execute(sql, [data_ref]).df()


def resumo(tabelas: dict[str, pd.DataFrame], data_ref: date) -> pd.DataFrame:
    df = com_tempo_parado(tabelas, data_ref)
    sql = """
        SELECT casa,
               count(*) AS total_pecs,
               count(*) FILTER (WHERE tramitando) AS em_tramitacao,
               CAST(median(dias_parado) FILTER (WHERE tramitando) AS INTEGER) AS mediana_dias_parado,
               max(dias_parado) FILTER (WHERE tramitando) AS max_dias_parado
        FROM df GROUP BY casa ORDER BY casa
    """
    with _con({"df": df}) as con:
        return con.execute(sql).df()


def por_situacao(tabelas: dict[str, pd.DataFrame], limite: int = 12) -> pd.DataFrame:
    sql = """
        SELECT casa, situacao, count(*) AS pecs
        FROM proposicoes GROUP BY casa, situacao
        QUALIFY row_number() OVER (PARTITION BY casa ORDER BY count(*) DESC, situacao) <= ?
        ORDER BY casa, pecs DESC, situacao
    """
    with _con(tabelas) as con:
        return con.execute(sql, [limite]).df()


def ranking_paradas(tabelas: dict[str, pd.DataFrame], data_ref: date, n: int = 15) -> pd.DataFrame:
    df = com_tempo_parado(tabelas, data_ref)
    sql = """
        SELECT casa, identificacao, ementa, situacao, data_ultima_movimentacao, dias_parado, url
        FROM df WHERE tramitando
        ORDER BY dias_parado DESC, casa, identificacao LIMIT ?
    """
    with _con({"df": df}) as con:
        return con.execute(sql, [n]).df()


def faixas_tempo_parado(tabelas: dict[str, pd.DataFrame], data_ref: date) -> pd.DataFrame:
    df = com_tempo_parado(tabelas, data_ref)
    df = df[df["tramitando"]]
    linhas = []
    for ini, fim, rotulo in FAIXAS:
        mask = df["dias_parado"] >= ini
        if fim is not None:
            mask &= df["dias_parado"] <= fim
        linhas.append({"faixa": rotulo, "pecs": int(mask.sum())})
    # Sem estas faixas, PECs sem data (ou com data após a referência) sumiam do gráfico,
    # e a soma das barras ficava menor que o "Em tramitação" dos cartões.
    extras = [
        (FAIXA_SEM_DATA, df["dias_parado"].isna()),
        (FAIXA_APOS_REF, df["dias_parado"] < 0),
    ]
    for rotulo, mask in extras:
        if mask.any():
            linhas.append({"faixa": rotulo, "pecs": int(mask.sum())})
    return pd.DataFrame(linhas)


def votacoes_recentes(tabelas: dict[str, pd.DataFrame], n: int = 15) -> pd.DataFrame:
    sql = """
        SELECT v.data, v.casa, coalesce(p.identificacao, 'id ' || v.id_proposicao) AS identificacao,
               v.orgao, v.descricao, v.aprovada, v.votos_sim, v.votos_nao, v.votos_abstencao
        FROM votacoes v
        LEFT JOIN proposicoes p ON p.casa = v.casa AND p.id = v.id_proposicao
        ORDER BY v.data DESC, v.casa, v.id_votacao DESC LIMIT ?
    """
    with _con(tabelas) as con:
        return con.execute(sql, [n]).df()


def calcular_tudo(tabelas: dict[str, pd.DataFrame], data_ref: date) -> dict[str, pd.DataFrame]:
    return {
        "resumo": resumo(tabelas, data_ref),
        "por_situacao": por_situacao(tabelas),
        "ranking_paradas": ranking_paradas(tabelas, data_ref),
        "faixas": faixas_tempo_parado(tabelas, data_ref),
        "votacoes_recentes": votacoes_recentes(tabelas),
    }
