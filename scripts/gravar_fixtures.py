"""Grava uma amostra pequena e real das APIs em tests/fixtures.

Uso: python scripts/gravar_fixtures.py [--ano 2025] [--n-camara 4] [--n-senado 6]

A amostra é recortada (poucas PECs, sem votos nominais, sem paginação) para que
os testes rodem offline e o repositório continue leve.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from painel_legislativo.cliente_http import ClienteHTTP  # noqa: E402
from painel_legislativo.coleta import CAMARA, SENADO  # noqa: E402

DESTINO = RAIZ / "tests" / "fixtures"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2025)
    ap.add_argument("--n-camara", type=int, default=4)
    ap.add_argument("--n-senado", type=int, default=6)
    args = ap.parse_args()

    http = ClienteHTTP(pasta_cache=RAIZ / "data" / "cache")
    shutil.rmtree(DESTINO, ignore_errors=True)
    DESTINO.mkdir(parents=True)
    manifesto: dict[str, str] = {}

    def gravar(nome: str, url: str, params: dict | None, conteudo) -> None:
        (DESTINO / nome).write_text(json.dumps(conteudo, ensure_ascii=False, indent=1), encoding="utf-8")
        manifesto[ClienteHTTP.montar_url(url, params)] = nome

    # --- Câmara: escolhe PECs com e sem votações para cobrir os dois casos.
    params_lista = {"siglaTipo": "PEC", "ano": args.ano, "itens": 100, "ordem": "ASC", "ordenarPor": "id"}
    lista = http.get_json(f"{CAMARA}/proposicoes", params_lista)
    com_vot, sem_vot = [], []
    for item in lista["dados"]:
        vots = http.get_json(f"{CAMARA}/proposicoes/{item['id']}/votacoes")["dados"]
        (com_vot if vots else sem_vot).append(item)
    metade = args.n_camara // 2
    escolhidas = com_vot[:metade] + sem_vot[: args.n_camara - len(com_vot[:metade])]
    gravar("camara_lista.json", f"{CAMARA}/proposicoes", params_lista, {"dados": escolhidas, "links": []})
    for item in escolhidas:
        pid = item["id"]
        for sufixo, nome in (("", "detalhe"), ("/tramitacoes", "tramitacoes"), ("/votacoes", "votacoes")):
            url = f"{CAMARA}/proposicoes/{pid}{sufixo}"
            resp = http.get_json(url)
            resp.pop("links", None)
            if nome == "votacoes":
                resp["dados"] = resp["dados"][:5]
            if nome == "tramitacoes":
                resp["dados"] = sorted(resp["dados"], key=lambda t: t.get("sequencia") or 0)[-8:]
                for t in resp["dados"]:
                    t["despacho"] = (t.get("despacho") or "")[:200]
            gravar(f"camara_{pid}_{nome}.json", url, None, resp)

    # --- Senado: alguns processos + as votações deles.
    p_proc = {"sigla": "PEC", "ano": args.ano}
    processos = http.get_json(f"{SENADO}/processo", p_proc)
    votacoes = http.get_json(f"{SENADO}/votacao", p_proc)
    ids_votados = {v["idProcesso"] for v in votacoes}
    processos.sort(key=lambda p: (p["id"] not in ids_votados, p["id"]))
    amostra = processos[: args.n_senado]
    for p in amostra:
        p["autoria"] = p.get("autoria", "")[:120]
    ids = {p["id"] for p in amostra}
    vots = []
    for v in votacoes:
        if v["idProcesso"] in ids:
            v.pop("votos", None)
            v.get("informeLegislativo", {}).pop("texto", None)
            vots.append(v)
    gravar("senado_processos.json", f"{SENADO}/processo", p_proc, amostra)
    gravar("senado_votacoes.json", f"{SENADO}/votacao", p_proc, vots)

    (DESTINO / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=1), encoding="utf-8")
    (DESTINO / "anos.json").write_text(json.dumps([args.ano]), encoding="utf-8")
    print(f"{len(manifesto)} respostas gravadas em {DESTINO}")


if __name__ == "__main__":
    main()
