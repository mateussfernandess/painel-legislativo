"""Gera o painel como um único arquivo HTML estático (sem dependências externas)."""

from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path

import pandas as pd

CSS = """
:root{--surface:#ffffff;--bg:#f6f7f9;--text:#191919;--muted:#666666;--grid:#e3e5e8;--bar:#257de0;--bar-hover:#1b64be}
@media (prefers-color-scheme: dark){:root{--surface:#191919;--bg:#111111;--text:#efefef;--muted:#9c9c9c;--grid:#333333;--bar:#338ced;--bar-hover:#6aabf1}}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--text);line-height:1.45}
main{max-width:1100px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.15rem;margin:0 0 12px}
.sub{color:var(--muted);margin:0 0 24px;font-size:.92rem}
.card{background:var(--surface);border:1px solid var(--grid);border-radius:10px;padding:18px;margin-bottom:18px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:18px}
.tile{background:var(--surface);border:1px solid var(--grid);border-radius:10px;padding:14px 16px}
.tile .rot{color:var(--muted);font-size:.82rem}.tile .val{font-size:1.7rem;font-weight:650;font-variant-numeric:tabular-nums}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px}
.barras{display:grid;grid-template-columns:minmax(120px,40%) 1fr auto;gap:6px 10px;align-items:center;font-size:.86rem}
.barras .rot{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trilho{height:14px;position:relative}
.barra{height:14px;background:var(--bar);border-radius:0 4px 4px 0;min-width:2px}
.barra:hover{background:var(--bar-hover)}
.num{font-variant-numeric:tabular-nums;color:var(--text);text-align:right;min-width:2.5em}
table{width:100%;border-collapse:collapse;font-size:.85rem}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{color:var(--muted);font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
a{color:var(--bar)}.nw{white-space:nowrap}.ementa{color:var(--muted);font-size:.8rem}
footer{color:var(--muted);font-size:.8rem;margin-top:24px}
"""


def _fmt_data(valor) -> str:
    if valor is None or pd.isna(valor):
        return "-"
    return pd.Timestamp(valor).strftime("%d/%m/%Y")


def _fmt_int(valor) -> str:
    if valor is None or pd.isna(valor):
        return "-"
    return f"{int(valor):,}".replace(",", ".")


def _barras(df: pd.DataFrame, col_rotulo: str, col_valor: str, unidade: str = "PECs") -> str:
    if df.empty:
        return "<p class='sub'>Sem dados.</p>"
    maximo = max(int(df[col_valor].max()), 1)
    linhas = []
    for _, r in df.iterrows():
        rot, val = escape(str(r[col_rotulo])), int(r[col_valor])
        largura = 100 * val / maximo
        linhas.append(
            f"<div class='rot' title='{rot}'>{rot}</div>"
            f"<div class='trilho'><div class='barra' style='width:{largura:.1f}%' title='{rot}: {val} {unidade}'></div></div>"
            f"<div class='num'>{val}</div>"
        )
    return f"<div class='barras'>{''.join(linhas)}</div>"


def _aprovada(valor) -> str:
    if valor is None or pd.isna(valor):
        return "-"
    return "Aprovada" if bool(valor) else "Rejeitada"


def gerar_html(metricas: dict[str, pd.DataFrame], data_ref: date, origem: str) -> str:
    resumo = metricas["resumo"]
    tiles = [
        ("PECs no painel", _fmt_int(resumo["total_pecs"].sum())),
        ("Em tramitação", _fmt_int(resumo["em_tramitacao"].sum())),
    ]
    for _, r in resumo.iterrows():
        tiles.append((f"Mediana de dias parado ({r['casa']})", _fmt_int(r["mediana_dias_parado"])))
    tiles_html = "".join(
        f"<div class='tile'><div class='rot'>{escape(rot)}</div><div class='val'>{val}</div></div>" for rot, val in tiles
    )

    situacoes = "".join(
        f"<div class='card'><h2>PECs por situação: {escape(casa)}</h2>{_barras(grupo, 'situacao', 'pecs')}</div>"
        for casa, grupo in metricas["por_situacao"].groupby("casa", sort=True)
    )

    linhas_rank = "".join(
        "<tr>"
        f"<td>{escape(r['casa'])}</td>"
        f"<td><a href='{escape(r['url'])}' target='_blank' rel='noopener'>{escape(r['identificacao'])}</a>"
        f"<div class='ementa'>{escape(r['ementa'][:180])}{'…' if len(r['ementa']) > 180 else ''}</div></td>"
        f"<td>{escape(r['situacao'])}</td>"
        f"<td class='n'>{_fmt_data(r['data_ultima_movimentacao'])}</td>"
        f"<td class='n'>{_fmt_int(r['dias_parado'])}</td>"
        "</tr>"
        for _, r in metricas["ranking_paradas"].iterrows()
    )

    linhas_vot = "".join(
        "<tr>"
        f"<td class='n'>{_fmt_data(r['data'])}</td><td>{escape(r['casa'])}</td>"
        f"<td class='nw'>{escape(r['identificacao'])}</td><td>{escape(r['orgao'])}</td>"
        f"<td>{escape(r['descricao'][:220])}</td><td>{_aprovada(r['aprovada'])}</td>"
        "</tr>"
        for _, r in metricas["votacoes_recentes"].iterrows()
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel Legislativo: PECs, votações e tempo parado</title><style>{CSS}</style></head>
<body><main>
<h1>Painel Legislativo</h1>
<p class="sub">Propostas de Emenda à Constituição na Câmara dos Deputados e no Senado Federal.
Data de referência: {data_ref.strftime('%d/%m/%Y')} · Origem dos dados: {escape(origem)}</p>
<div class="tiles">{tiles_html}</div>
<div class="card"><h2>Tempo parado das PECs em tramitação</h2>
<p class="sub">Dias desde a última movimentação registrada, por faixa.</p>
{_barras(metricas['faixas'], 'faixa', 'pecs')}</div>
<div class="grid2">{situacoes}</div>
<div class="card"><h2>Ranking: PECs em tramitação há mais tempo sem movimentação</h2>
<table><thead><tr><th>Casa</th><th>PEC</th><th>Situação</th><th>Última movimentação</th><th>Dias parado</th></tr></thead>
<tbody>{linhas_rank}</tbody></table></div>
<div class="card"><h2>Votações recentes</h2>
<table><thead><tr><th>Data</th><th>Casa</th><th>PEC</th><th>Órgão</th><th>Descrição</th><th>Resultado</th></tr></thead>
<tbody>{linhas_vot}</tbody></table></div>
<footer>Fontes: API de Dados Abertos da Câmara dos Deputados e API de Dados Abertos do Senado Federal.
"Tempo parado" é uma métrica descritiva calculada a partir das datas publicadas pelas APIs; não expressa juízo sobre o mérito das propostas.</footer>
</main></body></html>
"""


def salvar_html(metricas: dict[str, pd.DataFrame], data_ref: date, destino: Path | str, origem: str) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(gerar_html(metricas, data_ref, origem), encoding="utf-8")
    return destino
