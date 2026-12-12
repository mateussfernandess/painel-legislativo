from datetime import date
from pathlib import Path

import pytest

from painel_legislativo import normalizacao
from painel_legislativo.fixtures import pacote_das_fixtures

FIXTURES = Path(__file__).parent / "fixtures"
DATA_REF = date(2026, 12, 12)


@pytest.fixture(scope="session")
def pacote():
    return pacote_das_fixtures(FIXTURES)


@pytest.fixture(scope="session")
def tabelas(pacote):
    return normalizacao.normalizar(pacote)


@pytest.fixture
def pacote_sintetico():
    """Pacote mínimo, escrito à mão, com datas controladas para conferir as métricas."""
    return {
        "camara": {
            "proposicoes": [
                {"id": 1, "numero": 10, "ano": 2024, "ementa": "Proposta sintética A",
                 "dataApresentacao": "2024-01-10T10:00",
                 "statusProposicao": {"dataHora": "2024-01-10T10:00", "descricaoSituacao": "Aguardando Parecer", "siglaOrgao": "CCJC"}},
                {"id": 2, "numero": 11, "ano": 2024, "ementa": "Proposta sintética B",
                 "dataApresentacao": "2024-02-01T10:00",
                 "statusProposicao": {"dataHora": "2024-03-01T00:00", "descricaoSituacao": "Arquivada", "siglaOrgao": "MESA"}},
            ],
            "tramitacoes": {
                "1": [
                    {"dataHora": "2024-01-10T10:00", "sequencia": 1, "siglaOrgao": "MESA", "descricaoTramitacao": "Apresentação"},
                    {"dataHora": "2024-11-30T09:00", "sequencia": 2, "siglaOrgao": "CCJC", "descricaoTramitacao": "Recebimento"},
                ],
                "2": [],
            },
            "votacoes": {"1": [{"id": "1-5", "data": "2024-06-01", "siglaOrgao": "CCJC", "descricao": "Aprovado o Parecer.", "aprovacao": 1}]},
        },
        "senado": {
            "processos": [
                {"id": 900, "codigoMateria": 55, "identificacao": "PEC 7/2024", "ementa": "Proposta sintética C",
                 "dataApresentacao": "2024-03-01", "dataSituacaoAtual": "2024-12-01",
                 "situacaoAtual": "AGUARDANDO DESIGNAÇÃO DO RELATOR", "tramitando": "Sim"},
            ],
            "votacoes": [
                {"codigoSessaoVotacao": 77, "idProcesso": 900, "dataSessao": "2024-12-10",
                 "descricaoVotacao": "Votação sintética", "resultadoVotacao": "R",
                 "totalVotosSim": 20, "totalVotosNao": 50, "totalVotosAbstencao": 1},
            ],
        },
    }
