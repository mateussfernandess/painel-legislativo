"""CLI: python -m painel_legislativo {coletar,processar,painel,tudo,demo}."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import date
from pathlib import Path

from . import armazenamento, coleta, metricas, normalizacao, painel_html
from .cliente_http import ClienteHTTP

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
BRUTO = DATA / "bruto.json"
DB = DATA / "painel.duckdb"
PARQUET = DATA / "parquet"
HTML = RAIZ / "saida" / "painel.html"
FIXTURES = RAIZ / "tests" / "fixtures"


def _anos_padrao() -> list[int]:
    hoje = date.today().year
    return list(range(hoje - 3, hoje + 1))


def _horas_nao_negativas(texto: str) -> float:
    try:
        horas = float(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"número de horas inválido: {texto!r}") from None
    if horas < 0:
        raise argparse.ArgumentTypeError("a validade do cache não pode ser negativa")
    return horas


def cmd_coletar(args) -> None:
    validade = args.validade_cache * 3600 if args.validade_cache is not None else None
    cliente = ClienteHTTP(
        pasta_cache=DATA / "cache",
        intervalo_min=args.intervalo,
        usar_cache=not args.sem_cache,
        validade_cache=validade,
    )
    pacote = coleta.coletar_tudo(cliente, args.anos, com_votacoes=not args.sem_votacoes)
    BRUTO.parent.mkdir(parents=True, exist_ok=True)
    BRUTO.write_text(json.dumps(pacote, ensure_ascii=False), encoding="utf-8")
    logging.info("Pacote bruto salvo em %s (%d requisições de rede)", BRUTO, cliente.requisicoes_rede)
    for erro in pacote["erros"]:
        logging.warning("Coleta parcial: %s", erro)


def _processar(pacote: dict) -> dict:
    tabelas = normalizacao.normalizar(pacote)
    armazenamento.salvar(tabelas, DB, PARQUET)
    logging.info(
        "Tabelas salvas em %s: %s",
        DB,
        ", ".join(f"{k}={len(v)}" for k, v in tabelas.items()),
    )
    return tabelas


def cmd_processar(args) -> None:
    _processar(json.loads(Path(args.bruto).read_text(encoding="utf-8")))


def _data_ref(args) -> date:
    return date.fromisoformat(args.data_ref) if args.data_ref else date.today()


def cmd_painel(args) -> None:
    tabelas = armazenamento.carregar(DB)
    ref = _data_ref(args)
    destino = painel_html.salvar_html(metricas.calcular_tudo(tabelas, ref), ref, args.saida, args.origem)
    logging.info("Painel gerado em %s", destino)


def cmd_tudo(args) -> None:
    cmd_coletar(args)
    _processar(json.loads(BRUTO.read_text(encoding="utf-8")))
    cmd_painel(args)


def cmd_demo(args) -> None:
    """Gera o painel a partir das fixtures gravadas em tests/fixtures (sem rede)."""
    from .fixtures import pacote_das_fixtures

    _processar(pacote_das_fixtures(FIXTURES))
    args.origem = "amostra gravada (tests/fixtures), sem acesso à rede"
    cmd_painel(args)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="painel_legislativo", description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    def opcoes_coleta(p):
        p.add_argument("--anos", type=int, nargs="+", default=_anos_padrao(), help="anos de apresentação das PECs")
        p.add_argument("--intervalo", type=float, default=0.25, help="segundos mínimos entre requisições")
        p.add_argument("--sem-cache", action="store_true", help="ignora o cache local em data/cache")
        p.add_argument(
            "--validade-cache",
            type=_horas_nao_negativas,
            default=None,
            metavar="HORAS",
            help="busca de novo respostas em cache mais antigas que HORAS (padrão: cache não expira)",
        )
        p.add_argument("--sem-votacoes", action="store_true", help="não coleta votações")

    def opcoes_painel(p):
        p.add_argument("--data-ref", help="data de referência AAAA-MM-DD (padrão: hoje)")
        p.add_argument("--saida", default=str(HTML), help="arquivo HTML de saída")
        p.add_argument("--origem", default="APIs de dados abertos da Câmara e do Senado")

    p = sub.add_parser("coletar", help="baixa os dados das APIs para data/bruto.json")
    opcoes_coleta(p)
    p.set_defaults(func=cmd_coletar)
    p = sub.add_parser("processar", help="normaliza o pacote bruto para DuckDB/Parquet")
    p.add_argument("--bruto", default=str(BRUTO))
    p.set_defaults(func=cmd_processar)
    p = sub.add_parser("painel", help="gera o painel HTML a partir do DuckDB")
    opcoes_painel(p)
    p.set_defaults(func=cmd_painel)
    p = sub.add_parser("tudo", help="coletar + processar + painel")
    opcoes_coleta(p)
    opcoes_painel(p)
    p.set_defaults(func=cmd_tudo)
    p = sub.add_parser("demo", help="painel a partir das fixtures, sem rede")
    opcoes_painel(p)
    p.set_defaults(func=cmd_demo)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
