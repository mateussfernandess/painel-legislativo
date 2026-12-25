import pandas as pd

from painel_legislativo import normalizacao
from painel_legislativo.normalizacao import para_data


def test_para_data_aceita_formatos_das_apis():
    assert str(para_data("2025-02-06T15:42")) == "2025-02-06"
    assert str(para_data("2026-12-09T23:37:54.113")) == "2026-12-09"
    assert str(para_data("2025-01-10")) == "2025-01-10"
    assert para_data(None) is None
    assert para_data("lixo") is None


def test_tabelas_das_fixtures_tem_colunas_esperadas(tabelas):
    assert list(tabelas["proposicoes"].columns) == normalizacao.COLUNAS_PROPOSICOES
    assert list(tabelas["votacoes"].columns) == normalizacao.COLUNAS_VOTACOES
    props = tabelas["proposicoes"]
    assert set(props["casa"]) == {"Câmara", "Senado"}
    assert props["identificacao"].str.match(r"^PEC \d+/\d{4}$").all()
    assert props["data_ultima_movimentacao"].notna().all()
    assert not props.duplicated(["casa", "id"]).any()


def test_ultima_movimentacao_camara_e_a_tramitacao_mais_recente(pacote_sintetico):
    t = normalizacao.normalizar(pacote_sintetico)
    p = t["proposicoes"].set_index(["casa", "id"])
    assert p.loc[("Câmara", "1"), "data_ultima_movimentacao"] == pd.Timestamp("2024-11-30")
    # sem tramitações: usa a data do status
    assert p.loc[("Câmara", "2"), "data_ultima_movimentacao"] == pd.Timestamp("2024-03-01")


def test_tramitando(pacote_sintetico):
    p = normalizacao.normalizar(pacote_sintetico)["proposicoes"].set_index("id")
    assert bool(p.loc["1", "tramitando"]) is True
    assert bool(p.loc["2", "tramitando"]) is False  # Arquivada
    assert bool(p.loc["900", "tramitando"]) is True


def test_votacoes_senado_resultado_e_placar(pacote_sintetico):
    v = normalizacao.normalizar(pacote_sintetico)["votacoes"].set_index("id_votacao")
    assert bool(v.loc["77", "aprovada"]) is False
    assert v.loc["77", "votos_nao"] == 50
    assert bool(v.loc["1-5", "aprovada"]) is True


def test_tramitacoes_com_formatos_de_data_misturados(pacote_sintetico):
    # A Câmara costuma mandar "AAAA-MM-DDTHH:MM", mas um valor com segundos, com fração
    # ou inválido no meio não pode derrubar a normalização inteira.
    pacote_sintetico["camara"]["tramitacoes"]["1"] += [
        {"dataHora": "2024-12-02T08:15:30", "sequencia": 3, "siglaOrgao": "CCJC", "descricaoTramitacao": "Com segundos"},
        {"dataHora": "2024-12-03T09:00:00.123", "sequencia": 4, "siglaOrgao": "CCJC", "descricaoTramitacao": "Com fração"},
        {"dataHora": "lixo", "sequencia": 5, "siglaOrgao": "CCJC", "descricaoTramitacao": "Data inválida"},
    ]
    t = normalizacao.normalizar(pacote_sintetico)
    trams = t["tramitacoes"].set_index("sequencia")["data_hora"]
    assert trams.loc[1] == pd.Timestamp("2024-01-10 10:00")
    assert trams.loc[3] == pd.Timestamp("2024-12-02 08:15:30")
    assert trams.loc[4] == pd.Timestamp("2024-12-03 09:00:00")
    assert pd.isna(trams.loc[5])
    p = t["proposicoes"].set_index(["casa", "id"])
    assert p.loc[("Câmara", "1"), "data_ultima_movimentacao"] == pd.Timestamp("2024-12-03")


def test_pacote_parcial_sem_senado(pacote_sintetico):
    pacote_sintetico["senado"] = None
    t = normalizacao.normalizar(pacote_sintetico)
    assert set(t["proposicoes"]["casa"]) == {"Câmara"}
