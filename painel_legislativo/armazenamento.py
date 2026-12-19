"""Persistência das tabelas normalizadas em DuckDB e Parquet."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

TABELAS = ("proposicoes", "tramitacoes", "votacoes")


def salvar(tabelas: dict[str, pd.DataFrame], caminho_db: Path | str, pasta_parquet: Path | str | None = None) -> None:
    caminho_db = Path(caminho_db)
    caminho_db.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(caminho_db)) as con:
        for nome in TABELAS:
            con.register("_df", tabelas[nome])
            con.execute(f"CREATE OR REPLACE TABLE {nome} AS SELECT * FROM _df")
            con.unregister("_df")
            if pasta_parquet:
                pasta = Path(pasta_parquet)
                pasta.mkdir(parents=True, exist_ok=True)
                # O COPY não aceita parâmetro no destino: o caminho entra como literal SQL,
                # então um apóstrofo na pasta (ex.: "D'Ávila") precisa virar ''.
                destino = (pasta / f"{nome}.parquet").as_posix().replace("'", "''")
                con.execute(f"COPY {nome} TO '{destino}' (FORMAT PARQUET)")


def carregar(caminho_db: Path | str) -> dict[str, pd.DataFrame]:
    with duckdb.connect(str(caminho_db), read_only=True) as con:
        return {nome: con.execute(f"SELECT * FROM {nome}").df() for nome in TABELAS}
