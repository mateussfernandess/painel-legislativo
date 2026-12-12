import json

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


def test_configura_retries_e_cabecalhos(tmp_path):
    cliente = ClienteHTTP(pasta_cache=tmp_path, tentativas=3)
    adaptador = cliente.sessao.get_adapter("https://dadosabertos.camara.leg.br")
    assert adaptador.max_retries.total == 3
    assert 429 in adaptador.max_retries.status_forcelist
    assert cliente.sessao.headers["Accept"] == "application/json"
