from datetime import date

import pandas as pd

from painel_legislativo import armazenamento, metricas, normalizacao, painel_html

from .conftest import DATA_REF


def test_tempo_parado_e_ranking_sintetico(pacote_sintetico):
    t = normalizacao.normalizar(pacote_sintetico)
    ref = date(2024, 12, 31)
    ranking = metricas.ranking_paradas(t, ref)
    assert list(ranking["identificacao"]) == ["PEC 10/2024", "PEC 7/2024"]  # a arquivada fica de fora
    assert list(ranking["dias_parado"]) == [31, 30]
    faixas = metricas.faixas_tempo_parado(t, ref).set_index("faixa")["pecs"]
    assert faixas["até 30 dias"] == 1 and faixas["31 a 90 dias"] == 1 and faixas.sum() == 2


def test_faixas_somam_todas_em_tramitacao(pacote_sintetico):
    t = normalizacao.normalizar(pacote_sintetico)
    ref = date(2024, 12, 31)
    padrao = metricas.faixas_tempo_parado(t, ref)
    assert metricas.FAIXA_SEM_DATA not in set(padrao["faixa"])  # só aparece quando há PECs nela
    assert metricas.FAIXA_APOS_REF not in set(padrao["faixa"])

    props = t["proposicoes"].copy()
    ativas = props.index[props["tramitando"]]
    props.loc[ativas[0], "data_ultima_movimentacao"] = pd.NaT
    props.loc[ativas[1], "data_ultima_movimentacao"] = pd.Timestamp("2025-01-10")
    t = {**t, "proposicoes": props}
    faixas = metricas.faixas_tempo_parado(t, ref).set_index("faixa")["pecs"]
    assert faixas[metricas.FAIXA_SEM_DATA] == 1 and faixas[metricas.FAIXA_APOS_REF] == 1
    assert faixas.sum() == metricas.resumo(t, ref)["em_tramitacao"].sum() == len(ativas)


def test_resumo_por_casa(pacote_sintetico):
    r = metricas.resumo(normalizacao.normalizar(pacote_sintetico), date(2024, 12, 31)).set_index("casa")
    assert r.loc["Câmara", "total_pecs"] == 2
    assert r.loc["Câmara", "em_tramitacao"] == 1
    assert r.loc["Senado", "mediana_dias_parado"] == 30


def test_metricas_sobre_fixtures(tabelas):
    m = metricas.calcular_tudo(tabelas, DATA_REF)
    assert m["resumo"]["total_pecs"].sum() == len(tabelas["proposicoes"])
    assert m["por_situacao"]["pecs"].sum() == len(tabelas["proposicoes"])
    dias = list(m["ranking_paradas"]["dias_parado"])
    assert dias == sorted(dias, reverse=True) and min(dias) >= 0
    datas = list(m["votacoes_recentes"]["data"])
    assert datas == sorted(datas, reverse=True)


def test_duckdb_parquet_ida_e_volta(tabelas, tmp_path):
    armazenamento.salvar(tabelas, tmp_path / "p.duckdb", tmp_path / "pq")
    lido = armazenamento.carregar(tmp_path / "p.duckdb")
    assert {k: len(v) for k, v in lido.items()} == {k: len(v) for k, v in tabelas.items()}
    assert (tmp_path / "pq" / "proposicoes.parquet").exists()


def test_painel_html(tabelas, tmp_path):
    m = metricas.calcular_tudo(tabelas, DATA_REF)
    destino = painel_html.salvar_html(m, DATA_REF, tmp_path / "painel.html", "fixtures <teste>")
    html = destino.read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert "Tempo parado" in html and "Votações recentes" in html
    assert "fixtures &lt;teste&gt;" in html  # conteúdo escapado
    primeira = m["ranking_paradas"].iloc[0]["identificacao"]
    assert primeira in html
