"""Cliente HTTP com cache em disco, rate limit simples e retries.

As APIs de dados abertos da Câmara e do Senado são públicas e não exigem chave.
O cache evita repetir requisições durante o desenvolvimento e permite rodar o
pipeline offline depois da primeira coleta.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "painel-legislativo/0.1 (projeto de portfolio; dados abertos)"


class ClienteHTTP:
    """GET de JSON com cache local (um arquivo por URL) e intervalo mínimo entre chamadas."""

    def __init__(
        self,
        pasta_cache: Path | str = "data/cache",
        intervalo_min: float = 0.25,
        timeout: float = 30.0,
        tentativas: int = 4,
        usar_cache: bool = True,
        sessao: requests.Session | None = None,
    ) -> None:
        self.pasta_cache = Path(pasta_cache)
        self.intervalo_min = intervalo_min
        self.timeout = timeout
        self.usar_cache = usar_cache
        self._ultima_chamada = 0.0
        self.requisicoes_rede = 0
        self.sessao = sessao or requests.Session()
        retry = Retry(
            total=tentativas,
            backoff_factor=1.0,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
            respect_retry_after_header=True,
        )
        self.sessao.mount("https://", HTTPAdapter(max_retries=retry))
        self.sessao.headers.update({"Accept": "application/json", "User-Agent": USER_AGENT})

    @staticmethod
    def montar_url(url: str, params: dict[str, Any] | None = None) -> str:
        if not params:
            return url
        return f"{url}?{urlencode(sorted(params.items()), doseq=True)}"

    def _caminho_cache(self, url_completa: str) -> Path:
        chave = hashlib.sha1(url_completa.encode("utf-8")).hexdigest()
        return self.pasta_cache / f"{chave}.json"

    def _respeitar_intervalo(self) -> None:
        espera = self.intervalo_min - (time.monotonic() - self._ultima_chamada)
        if espera > 0:
            time.sleep(espera)
        self._ultima_chamada = time.monotonic()

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        url_completa = self.montar_url(url, params)
        caminho = self._caminho_cache(url_completa)
        if self.usar_cache and caminho.exists():
            return json.loads(caminho.read_text(encoding="utf-8"))["conteudo"]

        self._respeitar_intervalo()
        resposta = self.sessao.get(url_completa, timeout=self.timeout)
        self.requisicoes_rede += 1
        resposta.raise_for_status()
        # Decodifica os bytes como UTF-8 (o Senado nem sempre declara o charset).
        conteudo = json.loads(resposta.content.decode("utf-8")) if resposta.content else None

        if self.usar_cache:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(
                json.dumps({"url": url_completa, "conteudo": conteudo}, ensure_ascii=False),
                encoding="utf-8",
            )
        return conteudo
