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
from estilo import MINIMO_PT  # noqa: E402

# Renderização para a tela de 4 cores (testada na Note4C na fase 3):
#  - sem antialiasing: a tela não mostra cinza, e cortar as bordas suavizadas para
#    preto ou branco deixava os traços das letras com espessura irregular;
#  - hinting nativo da fonte com hinting_factor 1: encaixa as letras na grade de
#    pixels nos dois eixos, o que deixa o texto pequeno nítido e com espaçamento
#    regular. O force_autohint deixava o espaçamento entre letras irregular.
# Sem antialiasing, linhas pontilhadas finas (":") viram linhas contínuas. Nas telas,
# usar um pontilhado espaçado, como (0, (1, 4)).
RENDER = {
    "text.antialiased": False,
    "lines.antialiased": False,
    "patch.antialiased": False,
    "text.hinting": "no_autohint",
    "text.hinting_factor": 1,
}
# Sem antialiasing quase não há cinza; o que houver vira preto só se for escuro.
LIMIAR_PRETO = 128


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


def conferir_texto(fig):
    """Todo texto visível com pelo menos 9 px e sem negrito (testes/estilo.py)."""
    erros = []
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text().strip():
            continue
        peso = t.get_fontweight()
        negrito = peso not in ("normal", "regular", "book") and \
            not (isinstance(peso, (int, float)) and peso <= 400)
        if t.get_fontsize() < MINIMO_PT - 1e-6 or negrito:
            erros.append(f"{t.get_text()!r} ({t.get_fontsize():.1f} pt, {peso})")
    if erros:
        raise ValueError("texto pequeno demais ou em negrito: " + ", ".join(erros))


def renderizar(fig):
    fig.canvas.draw()
    conferir_texto(fig)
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
            with matplotlib.rc_context(RENDER):
                rgba = renderizar(gerar())
        except Exception as e:  # uma tela com erro não derruba as outras
            print(f"{nome}: ERRO {e!r}")
            falhas += 1
            continue

        rgb = rgba[..., :3].astype(np.int32)
        puros = (np.abs(rgb[:, :, None, :] - epd.PALETA[None, None]).sum(-1) == 0).any(-1)
        codigos = epd.quantizar(rgba, limiar_preto=LIMIAR_PRETO)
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
