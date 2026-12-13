# 🏛️ Painel Legislativo

Painel de **Propostas de Emenda à Constituição (PECs)** da Câmara dos Deputados e do Senado Federal:
situação atual, votações recentes e **"tempo parado"** (dias desde a última movimentação registrada).
Tudo construído a partir das APIs públicas de dados abertos, sem chave de API.

![Captura do painel](docs/painel.png)

> O painel é descritivo: mostra datas e situações publicadas pelas próprias Casas. Não expressa
> opinião sobre o mérito das propostas.

## ✨ O que o projeto faz

- **Coleta** PECs, tramitações e votações das APIs da Câmara e do Senado, com cache local em disco,
  intervalo mínimo entre requisições e *retries* com *backoff* (429/5xx).
- **Normaliza** as respostas em três tabelas (`proposicoes`, `tramitacoes`, `votacoes`) e salva em
  **DuckDB** e **Parquet**.
- **Calcula métricas** com SQL: resumo por Casa, PECs por situação, distribuição do tempo parado,
  ranking das PECs mais paradas e votações recentes.
- **Gera um painel HTML estático** (um único arquivo, sem dependências, com tema claro/escuro).
- **Testes offline**: `pytest` usa respostas JSON reais gravadas em `tests/fixtures` (amostra pequena)
  e um conjunto sintético escrito à mão. Nenhum teste acessa a rede.

## 🧭 Arquitetura

```mermaid
flowchart LR
    subgraph APIs["APIs de dados abertos"]
        C["Câmara<br/>/api/v2/proposicoes"]
        S["Senado<br/>/dadosabertos/processo e /votacao"]
    end
    C --> H["ClienteHTTP<br/>cache + rate limit + retries"]
    S --> H
    H --> COL["coleta.py<br/>pacote bruto (data/bruto.json)"]
    F["tests/fixtures<br/>respostas gravadas"] -. "modo demo / testes" .-> COL
    COL --> N["normalizacao.py<br/>proposicoes · tramitacoes · votacoes"]
    N --> DB[("DuckDB + Parquet<br/>data/")]
    DB --> M["metricas.py<br/>SQL no DuckDB"]
    M --> P["painel_html.py<br/>saida/painel.html"]
```

## 📏 Definições

| Termo | Como é calculado |
|---|---|
| **Última movimentação** | Câmara: data da tramitação mais recente (ou do status, se não houver tramitações). Senado: `dataSituacaoAtual` do processo. |
| **Tempo parado** | Dias entre a data de referência (padrão: hoje) e a última movimentação. |
| **Em tramitação** | Senado: campo `tramitando = "Sim"`. Câmara: situação que não indica encerramento (arquivada, transformada em norma, retirada, prejudicada, rejeitada, remetida ao Senado etc.). |
| **Votações** | Câmara: `/proposicoes/{id}/votacoes`. Senado: `/votacao?sigla=PEC&ano=…` (sem os votos nominais). |

## 🚀 Como rodar

Pré-requisito: Python 3.11+ (testado com 3.14).

```bash
# 1. Clonar e entrar na pasta
git clone https://github.com/mateussfernandess/painel-legislativo.git
cd painel-legislativo

# 2. Criar o ambiente virtual e instalar dependências
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt

# 3. Rodar os testes (offline)
pytest

# 4a. Painel de demonstração a partir das fixtures (sem rede)
python -m painel_legislativo demo
# 4b. Pipeline completo com dados reais (padrão: últimos 4 anos)
python -m painel_legislativo tudo --anos 2023 2024 2025 2026

# 5. Abrir saida/painel.html no navegador
```

Comandos individuais:

| Comando | O que faz |
|---|---|
| `coletar [--anos ...] [--intervalo 0.25] [--sem-cache] [--validade-cache HORAS] [--sem-votacoes]` | Baixa os dados para `data/bruto.json` (respostas ficam em cache em `data/cache/`). |
| `processar [--bruto data/bruto.json]` | Normaliza e grava `data/painel.duckdb` e `data/parquet/*.parquet`. |
| `painel [--data-ref AAAA-MM-DD] [--saida saida/painel.html]` | Calcula métricas e gera o HTML. |
| `tudo` | `coletar` + `processar` + `painel`. |
| `demo` | `processar` + `painel` a partir de `tests/fixtures`, sem rede. |

A primeira coleta de 4 anos faz cerca de 230 requisições (alguns minutos, respeitando o intervalo);
as seguintes usam o cache. Por padrão o cache não expira, e a lista do ano corrente ficaria congelada
na data da primeira coleta. Para atualizar só o que envelheceu, use `--validade-cache 24`: respostas com
mais de 24 horas são buscadas de novo, e se a API estiver fora do ar a cópia antiga é usada com um aviso.
Para refazer tudo, apague `data/cache/` ou use `--sem-cache`.

Consultas ad hoc no banco gerado:

```bash
python -c "import duckdb; print(duckdb.connect('data/painel.duckdb').sql('SELECT casa, count(*) FROM proposicoes GROUP BY casa'))"
```

## 🗂️ Estrutura de pastas

```text
painel-legislativo/
├── painel_legislativo/
│   ├── __main__.py        # CLI (coletar, processar, painel, tudo, demo)
│   ├── cliente_http.py    # requests + cache em disco + rate limit + retries
│   ├── coleta.py          # chamadas às APIs da Câmara e do Senado
│   ├── normalizacao.py    # pacote bruto -> DataFrames padronizados
│   ├── armazenamento.py   # DuckDB e Parquet
│   ├── metricas.py        # métricas em SQL (DuckDB)
│   ├── painel_html.py     # painel HTML estático
│   └── fixtures.py        # cliente falso que lê respostas gravadas
├── scripts/
│   └── gravar_fixtures.py # regrava a amostra de respostas reais
├── tests/
│   ├── fixtures/          # respostas JSON reais, recortadas (~90 KB)
│   └── test_*.py
├── docs/painel.png        # captura do painel
├── data/                  # cache, bruto, DuckDB, Parquet (ignorado pelo git)
├── saida/                 # HTML gerado (ignorado pelo git)
├── requirements.txt
└── LICENSE
```

## 🧪 Testes

```bash
pytest
```

Cobrem: montagem de URL, cache e validade do cache do cliente HTTP (com sessão falsa), configuração de *retries*,
paginação da Câmara, tolerância a falha de uma das Casas, normalização (datas, situação, tramitando,
placar), métricas com valores conferidos à mão, ida e volta DuckDB/Parquet e geração do HTML.

## ⚠️ Limitações conhecidas

- O "tempo parado" depende da qualidade das datas publicadas. No Senado, `dataSituacaoAtual` muda só
  quando a situação muda; movimentações sem troca de situação não entram.
- A regra de "em tramitação" na Câmara é uma heurística por texto da situação.
- PECs que tramitam nas duas Casas aparecem uma vez em cada (não há vínculo entre os identificadores).
- O placar das votações do Senado nem sempre vem preenchido na API (`totalVotosSim` nulo).
- O filtro por ano usa o ano de apresentação da PEC.
- **Contagem de PECs da Câmara por ano.** Para 2023 a API devolve só 23 PECs, numa única página
  (números 2, 3, 5, 6, 7, 9, 23, 25, 26, 27, 34, 38, 44, 45, 47, 48, 50, 57, 62, 63, 64, 66 e 72).
  Verificado em 12/12/2026 direto na API (`GET /proposicoes?siglaTipo=PEC&ano=2023&itens=100`):
  - não é paginação: a resposta não traz link `next`, e `listar_pecs_camara` já segue `next` quando existe
    (com o tamanho padrão de 15 itens a API devolve 2 páginas, 15 + 8, com as mesmas 23 PECs);
  - não é o corte padrão de "tramitação nos últimos 30 dias": com `ano=2023` e `dataInicio`/`dataFim`
    em fevereiro de 2023 o resultado é o mesmo conjunto de 23;
  - os números que faltam não aparecem nem consultados um a um (`numero=1`, `4`, `8`, `10`, `40` com
    `ano=2023` retornam lista vazia).

  Ou seja, o painel reflete o que a API publica. A lacuna nos números parece estar na própria base
  (ou em PECs registradas com outro ano), não na coleta. Ainda falta conferir contra o arquivo em lote
  `arquivos/proposicoes/json/proposicoes-2023.json` (mais de 10 MB). Consultas com
  `dataApresentacaoInicio`/`dataApresentacaoFim` cobrindo o ano inteiro retornaram `400`.

## 🔭 Próximos passos

- Vincular a mesma PEC entre Câmara e Senado e mostrar a linha do tempo completa.
- Coletar a lista de tramitações do Senado para calcular o tempo parado por evento.
- Coleta incremental (apenas o que mudou desde a última execução).
- Filtros interativos no HTML (Casa, ano, situação) e exportação CSV.
- Agendar a atualização (GitHub Actions) e publicar o painel no GitHub Pages.

## 📚 Fontes

- [Dados Abertos da Câmara dos Deputados](https://dadosabertos.camara.leg.br/swagger/api.html)
- [Dados Abertos do Senado Federal](https://legis.senado.leg.br/dadosabertos/docs/)

## 📄 Licença

[MIT](LICENSE) © 2026 Mateus Fernandes
