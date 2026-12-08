"""
Protótipo da TELA 2 da Note4C: ondulação das próximas 24 h fora da baía
(praias oceânicas de Niterói) e dentro da Baía de Guanabara, em 400x300 px e
só com as 4 cores da tela (BWRY).

Layout:
  ┌ cabeçalho: ONDULAÇÃO · data · hora ────────────────────────┐
  │ OCEÂNICAS agora  │ setas de direção + período a cada 3 h   │
  │ altura, período  │ altura total (curva) + swell (tracejado)│
  ├──────────────────┼─────────────────────────────────────────┤
  │ BAÍA (aprox.)    │ altura total (curva) + mar de vento     │
  │ mar de vento     │ (barras), mesmo eixo de horas           │
  └ "Dados: Open-Meteo" ───────────────────────────────────────┘

Limites do modelo dentro da baía: ver PLANO.md §2.4.
Texto com no mínimo 9 px e sem negrito (estilo.py).

Saída: tela2.png (400x300) e tela2_2x.png.
Uso:   python testes/tela2_ondulacao.py
"""

import json
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from estilo import GRANDE, MEDIO, PEQUENO, cabecalho, px, rodape

BRANCO = "#FFFFFF"
PRETO = "#000000"
VERMELHO = "#FF0000"
AMARELO = "#FFFF00"

HORAS = 24
MODELO = "meteofrance_wave"  # único com células dentro da baía (PLANO.md §2.4)
LIMITE_ONDA = 2.5  # m, acima disso fica vermelho (ressaca)

OCEANICAS = (-22.975, -43.04)  # Itaipu / Itacoatiara → célula -23.04 / -43.04
BAIA = (-22.82, -43.15)

PONTOS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
          "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
VARIAVEIS = ["wave_height", "wave_period", "wave_direction",
             "swell_wave_height", "swell_wave_period", "swell_wave_direction",
             "wind_wave_height"]


def cardeal(graus):
    return PONTOS[int(((graus + 11.25) % 360) // 22.5)]


def buscar_ondas(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(VARIAVEIS),
        "models": MODELO,
        "timezone": "auto",
        "forecast_hours": HORAS,
        "cell_selection": "sea",
    }
    url = "https://marine-api.open-meteo.com/v1/marine?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as r:
        dados = json.load(r)
    h = dados["hourly"]
    serie = {v: np.array([np.nan if x is None else x for x in h[v]], dtype=float)
             for v in VARIAVEIS}
    serie["time"] = [datetime.fromisoformat(t) for t in h["time"]]
    serie["celula"] = (dados["latitude"], dados["longitude"])
    return serie


def estilo_eixo(ax):
    for s in ax.spines.values():
        s.set_color(PRETO)
        s.set_linewidth(0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=PRETO, length=2, width=0.6, labelsize=PEQUENO, pad=1)
    ax.locator_params(axis="y", nbins=3)


def seta(fig_ou_ax, x, y, direcao, tamanho=px(12), cor=PRETO, **kw):
    """Seta apontando para onde a onda VAI (direção informada = de onde vem)."""
    fig_ou_ax.text(x, y, "↑", rotation=-(direcao + 180), rotation_mode="anchor",
                   ha="center", va="center", fontsize=tamanho, color=cor,
                   family="DejaVu Sans", **kw)


def eixo_horas(ax, tempos, rotulos=True):
    ax.set_xlim(0, HORAS - 1)
    ticks = [i for i, t in enumerate(tempos) if t.hour % 3 == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{tempos[i].hour:02d}" for i in ticks] if rotulos else [])


def painel_oceanicas(fig, s, topo):
    x = np.arange(len(s["time"]))
    hs, sw = s["wave_height"], s["swell_wave_height"]

    # Bloco "agora"
    cor = VERMELHO if hs[0] >= LIMITE_ONDA else PRETO
    fig.text(0.02, 0.88, "OCEÂNICAS", fontsize=MEDIO, color=PRETO, va="center")
    fig.text(0.02, 0.835, "Itaipu · Itacoatiara", fontsize=PEQUENO, color=PRETO,
             va="center")
    fig.text(0.02, 0.76, f"{hs[0]:.1f} m", fontsize=GRANDE, color=cor, va="center")
    fig.text(0.02, 0.68, f"{s['swell_wave_period'][0]:.0f} s  "
             f"{cardeal(s['swell_wave_direction'][0])}", fontsize=px(14), color=PRETO,
             va="center")
    seta(fig, 0.25, 0.68, s["swell_wave_direction"][0], tamanho=px(18),
         transform=fig.transFigure)
    fig.text(0.02, 0.62, f"swell {sw[0]:.1f} m  vento {s['wind_wave_height'][0]:.1f} m",
             fontsize=PEQUENO, color=PRETO, va="center")
    i_max = int(np.nanargmax(hs))
    cor_max = VERMELHO if hs[i_max] >= LIMITE_ONDA else PRETO
    fig.text(0.02, 0.573, f"máx {hs[i_max]:.1f} m às {s['time'][i_max]:%H:%M}",
             fontsize=PEQUENO, color=cor_max, va="center")

    # Gráfico
    ax = fig.add_axes([0.40, 0.533, 0.58, 0.253], facecolor=BRANCO)
    ax.axvspan(0, 1, color=AMARELO, lw=0, zorder=0)
    if topo > LIMITE_ONDA:
        ax.axhline(LIMITE_ONDA, color=VERMELHO, lw=0.5, ls="--", zorder=1)
    ax.plot(x, sw, color=PRETO, lw=0.8, ls="--", zorder=2)
    ax.plot(x, hs, color=PRETO, lw=1.3, zorder=3)
    acima = np.where(hs >= LIMITE_ONDA, hs, np.nan)
    ax.plot(x, acima, color=VERMELHO, lw=1.6, zorder=4)
    ax.set_ylim(0, topo)
    eixo_horas(ax, s["time"], rotulos=False)
    estilo_eixo(ax)

    # Setas de direção + período do swell a cada 3 h, acima do gráfico
    for i in range(0, len(x), 3):
        seta(ax, i, 1.24, s["swell_wave_direction"][i],
             transform=ax.get_xaxis_transform(), clip_on=False)
        ax.text(i, 1.03, f"{s['swell_wave_period'][i]:.0f}s", fontsize=PEQUENO,
                ha="center", va="bottom", color=PRETO,
                transform=ax.get_xaxis_transform(), clip_on=False)


def painel_baia(fig, s, topo, hs_oceanicas):
    x = np.arange(len(s["time"]))
    hs, sw, ww = s["wave_height"], s["swell_wave_height"], s["wind_wave_height"]

    fig.text(0.02, 0.447, "BAÍA", fontsize=MEDIO, color=PRETO, va="center")
    fig.text(0.115, 0.447, "(aproximado)", fontsize=PEQUENO, color=VERMELHO, va="center")
    fig.text(0.02, 0.373, f"{hs[0]:.1f} m", fontsize=GRANDE, color=PRETO, va="center")
    fig.text(0.02, 0.293, f"{s['swell_wave_period'][0]:.0f} s  "
             f"{cardeal(s['swell_wave_direction'][0])}", fontsize=px(14), color=PRETO,
             va="center")
    fig.text(0.02, 0.233, f"swell {sw[0]:.1f} m  vento {ww[0]:.1f} m", fontsize=PEQUENO,
             color=PRETO, va="center")
    if hs_oceanicas > 0:
        fig.text(0.02, 0.187, f"≈ {100 * hs[0] / hs_oceanicas:.0f}% das oceânicas",
                 fontsize=PEQUENO, color=PRETO, va="center")

    # Mesma escala do gráfico de cima, para comparar dentro e fora da baía.
    # Na baía as ondas são baixas: a legenda cabe na parte de cima do gráfico.
    ax = fig.add_axes([0.40, 0.153, 0.58, 0.253], facecolor=BRANCO)
    ax.axvspan(0, 1, color=AMARELO, lw=0, zorder=0)
    ax.plot(x, sw, color=PRETO, lw=0.8, ls="--", zorder=2)
    ax.plot(x, hs, color=PRETO, lw=1.3, zorder=3)
    ax.set_ylim(0, topo)
    eixo_horas(ax, s["time"])
    estilo_eixo(ax)
    ax.text(0.99, 0.97, "— total   -- swell   (m)\nmesma escala de cima",
            transform=ax.transAxes, fontsize=PEQUENO, ha="right", va="top", color=PRETO,
            linespacing=1.1)


def montar_tela(oc, bai, escala=1):
    fig = plt.figure(figsize=(4, 3), dpi=100 * escala, facecolor=BRANCO)
    agora = oc["time"][0]

    cabecalho(fig, "Ondulação", agora)

    topo = max(np.nanmax(oc["wave_height"]), np.nanmax(bai["wave_height"]), 1.0) * 1.25
    painel_oceanicas(fig, oc, topo)
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.49, 0.49], color=PRETO, lw=0.5,
                              transform=fig.transFigure))
    painel_baia(fig, bai, topo, oc["wave_height"][0])

    rodape(fig)
    return fig


def main():
    oc = buscar_ondas(*OCEANICAS)
    bai = buscar_ondas(*BAIA)
    for nome, s in (("Oceânicas", oc), ("Baía", bai)):
        print(f"{nome}: célula {s['celula'][0]:.3f}, {s['celula'][1]:.3f}")
        for i in range(0, HORAS, 3):
            print(f"  {s['time'][i]:%d/%m %H:%M}  total {s['wave_height'][i]:.2f} m  "
                  f"swell {s['swell_wave_height'][i]:.2f} m "
                  f"{s['swell_wave_period'][i]:.1f} s {s['swell_wave_direction'][i]:.0f}°  "
                  f"vento {s['wind_wave_height'][i]:.2f} m")

    saida = Path(__file__).with_name("tela2.png")
    montar_tela(oc, bai, escala=1).savefig(saida, facecolor=BRANCO)
    montar_tela(oc, bai, escala=2).savefig(saida.with_name("tela2_2x.png"),
                                           facecolor=BRANCO)
    print(f"Salvo: {saida} (400x300) e tela2_2x.png")


if __name__ == "__main__":
    main()
