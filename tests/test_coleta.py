from painel_legislativo.coleta import CAMARA, coletar_tudo, listar_pecs_camara
from painel_legislativo.fixtures import ClienteFixtures

from .conftest import FIXTURES


def test_coleta_usa_apenas_respostas_gravadas(pacote):
    assert pacote["erros"] == []
    assert len(pacote["camara"]["proposicoes"]) == 4
    assert len(pacote["senado"]["processos"]) == 6
    assert set(pacote["camara"]["tramitacoes"]) == {str(p["id"]) for p in pacote["camara"]["proposicoes"]}


def test_paginacao_segue_link_next():
    class Paginado:
        def __init__(self):
            self.urls = []

        def get_json(self, url, params=None):
            self.urls.append(url)
            if params:  # primeira página
                return {"dados": [{"id": 1}], "links": [{"rel": "next", "href": f"{CAMARA}/proposicoes?pagina=2"}]}
            return {"dados": [{"id": 2}], "links": [{"rel": "self", "href": url}]}

    cliente = Paginado()
    assert [p["id"] for p in listar_pecs_camara(cliente, 2025)] == [1, 2]
    assert cliente.urls[-1].endswith("pagina=2")


def test_lista_camara_filtra_por_ano_e_para_sem_link_next():
    class UmaPagina:
        def __init__(self):
            self.chamadas = []

        def get_json(self, url, params=None):
            self.chamadas.append((url, params))
            return {"dados": [{"id": i} for i in range(23)],
                    "links": [{"rel": "self", "href": url}, {"rel": "last", "href": url}]}

    cliente = UmaPagina()
    assert len(listar_pecs_camara(cliente, 2023)) == 23
    assert len(cliente.chamadas) == 1
    url, params = cliente.chamadas[0]
    assert url == f"{CAMARA}/proposicoes"
    assert params["siglaTipo"] == "PEC" and params["ano"] == 2023
    assert params["itens"] == 100  # máximo permitido pela API por página


def test_falha_em_uma_casa_nao_derruba_a_outra():
    cliente = ClienteFixtures(FIXTURES)
    original = cliente.get_json

    def get_json(url, params=None):
        if "senado" in url:
            raise ConnectionError("fora do ar")
        return original(url, params)

    cliente.get_json = get_json
    pacote = coletar_tudo(cliente, cliente.anos)
    assert pacote["camara"] is not None
    assert pacote["senado"] is None
    assert pacote["erros"] and pacote["erros"][0].startswith("senado")
