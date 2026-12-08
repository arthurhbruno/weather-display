"""
Gera as 3 telas da Note4C no formato da tela (caminho A do PLANO.md §1.1).

Para cada tela:
  1. busca os dados no Open-Meteo e desenha com os protótipos de testes/;
  2. renderiza em 400x300;
  3. reduz para as 4 cores e converte para 2 bpp (servidor/epd.py)
     → saida/telaN.bin (30.000 bytes);
  4. decodifica o .bin de volta → saida/telaN_previa.png, que é exatamente o
     que a tela vai mostrar.

Também grava saida/meta.json com a hora da geração e o tamanho e o hash de cada
tela. O aparelho pode comparar o hash e não redesenhar uma tela que não mudou.

Uso:  python servidor/gerar_telas.py [pasta_de_saida]
"""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "testes"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import epd  # noqa: E402

# O antialiasing fica LIGADO de propósito. Desligado, textos de 5–6 pt perdem pontos
# e dois-pontos ("18:27" vira "18 27"). As bordas suavizadas são resolvidas
# depois em epd.quantizar(), que manda o cinza para preto ou branco.


def tela1():
    from rosa_ventos import buscar_vento
    from mare import buscar_mare
    from tela1_mare_vento import montar_tela
    tempos_v, vel, dirc, rajada, _ = buscar_vento()
    tempos_m, nivel, _ = buscar_mare()
    fig, _ = montar_tela(tempos_v, vel, dirc, rajada, tempos_m, nivel, escala=1)
    return fig


def tela2():
    from tela2_ondulacao import BAIA, OCEANICAS, buscar_ondas, montar_tela
    return montar_tela(buscar_ondas(*OCEANICAS), buscar_ondas(*BAIA), escala=1)


def tela3():
    from tela3_tempo import buscar_tempo, montar_tela
    return montar_tela(buscar_tempo(), escala=1)


TELAS = {"tela1": tela1, "tela2": tela2, "tela3": tela3}


def renderizar(fig):
    fig.canvas.draw()
    rgba = np.asarray(fig.canvas.buffer_rgba())
    plt.close(fig)
    return rgba


def main():
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "saida"
    saida.mkdir(parents=True, exist_ok=True)
    meta = {"gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "formato": "SSD2683 2bpp 400x300: 00=preto 01=branco 10=amarelo 11=vermelho",
            "telas": {}}
    falhas = 0

    for nome, gerar in TELAS.items():
        try:
            rgba = renderizar(gerar())
        except Exception as e:  # uma tela com erro não derruba as outras
            print(f"{nome}: ERRO {e!r}")
            falhas += 1
            continue

        rgb = rgba[..., :3].astype(np.int32)
        puros = (np.abs(rgb[:, :, None, :] - epd.PALETA[None, None]).sum(-1) == 0).any(-1)
        codigos = epd.quantizar(rgba)
        dados = epd.empacotar(codigos)

        # Confere o caminho de volta: o .bin tem que reproduzir os mesmos pixels
        assert (epd.desempacotar(dados) == codigos).all()

        (saida / f"{nome}.bin").write_bytes(dados)
        plt.imsave(saida / f"{nome}_previa.png", epd.codigos_para_rgb(codigos))

        contagem = np.bincount(codigos.ravel(), minlength=4)
        meta["telas"][nome] = {
            "arquivo": f"{nome}.bin",
            "bytes": len(dados),
            "sha256": hashlib.sha256(dados).hexdigest(),
        }
        print(f"{nome}: {len(dados)} bytes, {100 * (~puros).mean():.1f}% dos pixels eram "
              f"bordas suavizadas | preto {contagem[0]} branco {contagem[1]} "
              f"amarelo {contagem[2]} vermelho {contagem[3]}")

    (saida / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                     encoding="utf-8")
    print(f"Saída em {saida}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
