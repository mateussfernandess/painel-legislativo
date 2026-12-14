from datetime import date

import pytest

from painel_legislativo import __main__ as cli


def test_data_ref_invalida_e_erro_do_argparse(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["painel", "--data-ref", "31/12/2025"])
    assert exc.value.code == 2
    assert "data inválida" in capsys.readouterr().err


def test_data_ref_valida_vira_date():
    assert cli._data_iso("2025-12-31") == date(2025, 12, 31)


def test_painel_sem_banco_da_mensagem_clara(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "DB", tmp_path / "nao_existe.duckdb")
    with pytest.raises(SystemExit) as exc:
        cli.main(["painel", "--saida", str(tmp_path / "p.html")])
    assert "processar" in str(exc.value.code)
    assert not (tmp_path / "p.html").exists()


def test_processar_sem_pacote_bruto_da_mensagem_clara(tmp_path):
    with pytest.raises(SystemExit) as exc:
        cli.main(["processar", "--bruto", str(tmp_path / "bruto.json")])
    assert "coletar" in str(exc.value.code)


def test_demo_continua_gerando_painel(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "DB", tmp_path / "painel.duckdb")
    monkeypatch.setattr(cli, "PARQUET", tmp_path / "parquet")
    saida = tmp_path / "p.html"
    cli.main(["demo", "--data-ref", "2025-06-30", "--saida", str(saida)])
    assert "Painel Legislativo" in saida.read_text(encoding="utf-8")
