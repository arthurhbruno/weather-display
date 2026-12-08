"""
Busca na API do Open-Meteo com novas tentativas.

O Open-Meteo às vezes responde 503 ou demora por alguns segundos. Sem novas
tentativas, uma falha dessas derruba a geração no GitHub Actions e as telas
ficam velhas até a próxima execução, 6 h depois.
"""

import json
import time
import urllib.error
import urllib.request

ESPERAS_S = (10, 20, 40, 60)  # entre as tentativas: 5 tentativas em até ~2 min


def _vale_tentar_de_novo(erro):
    if isinstance(erro, urllib.error.HTTPError):
        return erro.code == 429 or erro.code >= 500  # erro do nosso pedido (4xx) não muda
    return True  # sem conexão, tempo esgotado, resposta cortada


def baixar_json(url, timeout=15):
    for tentativa, espera in enumerate((*ESPERAS_S, None), start=1):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
            if espera is None or not _vale_tentar_de_novo(e):
                raise
            print(f"Open-Meteo: tentativa {tentativa} falhou ({e!r}), "
                  f"tentando de novo em {espera} s")
            time.sleep(espera)
