import argparse
import json
import os

import pytest
import requests

from painel_legislativo.cliente_http import ClienteHTTP


class RespostaFalsa:
    def __init__(self, conteudo, status=200):
        self.content = json.dumps(conteudo).encode("utf-8")
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


class SessaoFalsa(requests.Session):
    def __init__(self, respostas):
        super().__init__()
        self.respostas = list(respostas)
        self.urls = []

    def get(self, url, timeout=None):  # noqa: D401 - assinatura simplificada
        self.urls.append(url)
        return self.respostas.pop(0)


def test_montar_url_ordena_parametros():
    assert ClienteHTTP.montar_url("https://x/api", {"b": 2, "a": "PEC"}) == "https://x/api?a=PEC&b=2"


def test_cache_evita_segunda_requisicao(tmp_path):
    sessao = SessaoFalsa([RespostaFalsa({"dados": ["ok"]})])
    cliente = ClienteHTTP(pasta_cache=tmp_path, intervalo_min=0, sessao=sessao)
    assert cliente.get_json("https://x/api", {"a": 1}) == {"dados": ["ok"]}
    assert cliente.get_json("https://x/api", {"a": 1}) == {"dados": ["ok"]}
    assert cliente.requisicoes_rede == 1
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_erro_http_propaga_e_nao_grava_cache(tmp_path):
    sessao = SessaoFalsa([RespostaFalsa({}, status=404)])
    cliente = ClienteHTTP(pasta_cache=tmp_path, intervalo_min=0, sessao=sessao)
    with pytest.raises(requests.HTTPError):
        cliente.get_json("https://x/inexistente")
    assert not list(tmp_path.glob("*.json"))


def _envelhecer(pasta, segundos):
    for arquivo in pasta.glob("*.json"):
        st = arquivo.stat()
        os.utime(arquivo, (st.st_atime - segundos, st.st_mtime - segundos))


def test_cache_sem_validade_nunca_expira(tmp_path):
    sessao = SessaoFalsa([RespostaFalsa({"dados": ["v1"]})])
    cliente = ClienteHTTP(pasta_cache=tmp_path, intervalo_min=0, sessao=sessao)
    cliente.get_json("https://x/api")
    _envelhecer(tmp_path, 365 * 24 * 3600)
    assert cliente.get_json("https://x/api") == {"dados": ["v1"]}
    assert cliente.requisicoes_rede == 1


def test_cache_dentro_da_validade_nao_vai_a_rede(tmp_path):
    sessao = SessaoFalsa([RespostaFalsa({"dados": ["v1"]})])
    cliente = ClienteHTTP(pasta_cache=tmp_path, intervalo_min=0, sessao=sessao, validade_cache=3600)
    cliente.get_json("https://x/api")
    _envelhecer(tmp_path, 60)
    assert cliente.get_json("https://x/api") == {"dados": ["v1"]}
    assert cliente.requisicoes_rede == 1


def test_cache_expirado_busca_de_novo_e_regrava(tmp_path):
    sessao = SessaoFalsa([RespostaFalsa({"dados": ["v1"]}), RespostaFalsa({"dados": ["v1", "v2"]})])
    cliente = ClienteHTTP(pasta_cache=tmp_path, intervalo_min=0, sessao=sessao, validade_cache=3600)
    cliente.get_json("https://x/api")
    _envelhecer(tmp_path, 2 * 3600)
    assert cliente.get_json("https://x/api") == {"dados": ["v1", "v2"]}
    # a cópia nova vale de novo: terceira chamada não vai à rede
    assert cliente.get_json("https://x/api") == {"dados": ["v1", "v2"]}
    assert cliente.requisicoes_rede == 2


def test_cache_expirado_com_falha_de_rede_usa_copia_antiga(tmp_path, caplog):
    sessao = SessaoFalsa([RespostaFalsa({"dados": ["v1"]}), RespostaFalsa({}, status=503)])
    cliente = ClienteHTTP(pasta_cache=tmp_path, intervalo_min=0, sessao=sessao, validade_cache=3600)
    cliente.get_json("https://x/api")
    _envelhecer(tmp_path, 2 * 3600)
    assert cliente.get_json("https://x/api") == {"dados": ["v1"]}
    assert "cópia antiga" in caplog.text


def test_validade_negativa_e_rejeitada(tmp_path):
    with pytest.raises(ValueError):
        ClienteHTTP(pasta_cache=tmp_path, validade_cache=-1)


def test_cli_validade_cache_em_horas():
    from painel_legislativo.__main__ import _horas_nao_negativas

    assert _horas_nao_negativas("24") == 24.0
    for invalido in ("-1", "abc"):
        with pytest.raises(argparse.ArgumentTypeError):
            _horas_nao_negativas(invalido)


def test_configura_retries_e_cabecalhos(tmp_path):
    cliente = ClienteHTTP(pasta_cache=tmp_path, tentativas=3)
    adaptador = cliente.sessao.get_adapter("https://dadosabertos.camara.leg.br")
    assert adaptador.max_retries.total == 3
    assert 429 in adaptador.max_retries.status_forcelist
    assert cliente.sessao.headers["Accept"] == "application/json"
