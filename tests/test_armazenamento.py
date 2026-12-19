import pandas as pd

from painel_legislativo import armazenamento


def test_parquet_em_pasta_com_aspas_simples(tabelas, tmp_path):
    # O caminho vai dentro de um literal SQL no COPY; um apóstrofo no nome da pasta
    # (ex.: "D'Ávila") não pode quebrar a gravação.
    pasta = tmp_path / "pasta d'água"
    armazenamento.salvar(tabelas, tmp_path / "p.duckdb", pasta)
    for nome in armazenamento.TABELAS:
        destino = pasta / f"{nome}.parquet"
        assert destino.exists()
        assert len(pd.read_parquet(destino)) == len(tabelas[nome])
