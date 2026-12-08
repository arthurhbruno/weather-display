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
  └ aviso + "Dados: Open-Meteo" ───────────────────────────────┘

Limites do modelo dentro da baía: ver PLANO.md §2.4.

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

BRANCO = "#FFFFFF"
PRETO = "#000000"
VERMELHO = "#FF0000"
AMARELO = "#FFFF00"

HORAS = 24
MODELO = "meteofrance_wave"  # único com células dentro da baía (PLANO.md §2.4)
LIMITE_ONDA = 2.5  # m, acima disso fica vermelho (ressaca)

OCEANICAS = (-22.975, -43.04)  # Itaipu / Itacoatiara → célula -23.04 / -43.04
BAIA = (-22.82, -43.15)

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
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
    ax.tick_params(colors=PRETO, length=2, width=0.6, labelsize=5.5, pad=1)


def seta(fig_ou_ax, x, y, direcao, tamanho=8, cor=PRETO, **kw):
    """Seta apontando para onde a onda VAI (direção informada = de onde vem)."""
    fig_ou_ax.text(x, y, "↑", rotation=-(direcao + 180), rotation_mode="anchor",
                   ha="center", va="center", fontsize=tamanho, color=cor,
                   family="DejaVu Sans", weight="bold", **kw)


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
    fig.text(0.02, 0.845, "OCEÂNICAS", fontsize=7, weight="bold", color=PRETO)
    fig.text(0.02, 0.805, "Itaipu · Itacoatiara", fontsize=5.5, color=PRETO)
    fig.text(0.02, 0.705, f"{hs[0]:.1f} m", fontsize=14, weight="bold", color=cor)
    fig.text(0.02, 0.635, f"{s['swell_wave_period'][0]:.0f} s  "
             f"{cardeal(s['swell_wave_direction'][0])}", fontsize=9, weight="bold",
             color=PRETO)
    seta(fig, 0.245, 0.655, s["swell_wave_direction"][0], tamanho=11,
         transform=fig.transFigure)
    fig.text(0.02, 0.585, f"swell {sw[0]:.1f} m  vento {s['wind_wave_height'][0]:.1f} m",
             fontsize=5.5, color=PRETO)
    i_max = int(np.nanargmax(hs))
    cor_max = VERMELHO if hs[i_max] >= LIMITE_ONDA else PRETO
    fig.text(0.02, 0.545, f"máx {hs[i_max]:.1f} m às {s['time'][i_max]:%H:%M}",
             fontsize=5.5, color=cor_max)

    # Gráfico
    ax = fig.add_axes([0.40, 0.535, 0.58, 0.235], facecolor=BRANCO)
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
        seta(ax, i, 1.20, s["swell_wave_direction"][i], tamanho=7,
             transform=ax.get_xaxis_transform(), clip_on=False)
        ax.text(i, 1.04, f"{s['swell_wave_period'][i]:.0f}s", fontsize=5,
                ha="center", va="bottom", color=PRETO,
                transform=ax.get_xaxis_transform(), clip_on=False)
    ax.text(1.0, 0.04, "— total  -- swell  (m)", transform=ax.transAxes, fontsize=5,
            ha="right", va="bottom", color=PRETO)


def painel_baia(fig, s, topo, hs_oceanicas):
    x = np.arange(len(s["time"]))
    hs, sw, ww = s["wave_height"], s["swell_wave_height"], s["wind_wave_height"]

    fig.text(0.02, 0.425, "BAÍA", fontsize=7, weight="bold", color=PRETO)
    fig.text(0.115, 0.427, "(aprox.)", fontsize=5.5, color=VERMELHO)
    fig.text(0.02, 0.325, f"{hs[0]:.1f} m", fontsize=12, weight="bold", color=PRETO)
    fig.text(0.02, 0.265, f"{s['swell_wave_period'][0]:.0f} s  "
             f"{cardeal(s['swell_wave_direction'][0])}", fontsize=7.5, weight="bold",
             color=PRETO)
    fig.text(0.02, 0.215, f"swell {sw[0]:.1f} m  vento {ww[0]:.1f} m", fontsize=5.5,
             color=PRETO)
    if hs_oceanicas > 0:
        fig.text(0.02, 0.175, f"≈ {100 * hs[0] / hs_oceanicas:.0f}% das oceânicas",
                 fontsize=5.5, color=PRETO)

    # Mesma escala do gráfico de cima, para comparar dentro e fora da baía
    ax = fig.add_axes([0.40, 0.165, 0.58, 0.235], facecolor=BRANCO)
    ax.axvspan(0, 1, color=AMARELO, lw=0, zorder=0)
    ax.plot(x, sw, color=PRETO, lw=0.8, ls="--", zorder=2)
    ax.plot(x, hs, color=PRETO, lw=1.3, zorder=3)
    ax.set_ylim(0, topo)
    eixo_horas(ax, s["time"])
    estilo_eixo(ax)
    ax.text(1.0, 0.96, "mesma escala das oceânicas", transform=ax.transAxes,
            fontsize=5, ha="right", va="top", color=PRETO)


def montar_tela(oc, bai, escala=1):
    fig = plt.figure(figsize=(4, 3), dpi=100 * escala, facecolor=BRANCO)
    agora = oc["time"][0]

    fig.text(0.02, 0.935, "Ondulação", fontsize=9, weight="bold", color=PRETO)
    fig.text(0.98, 0.935, f"{DIAS[agora.weekday()]} {agora:%d/%m}  {agora:%H:%M}",
             fontsize=7, color=PRETO, ha="right")
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.915, 0.915], color=PRETO, lw=0.8,
                              transform=fig.transFigure))

    topo = max(np.nanmax(oc["wave_height"]), np.nanmax(bai["wave_height"]), 1.0) * 1.25
    painel_oceanicas(fig, oc, topo)
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.475, 0.475], color=PRETO, lw=0.5,
                              transform=fig.transFigure))
    painel_baia(fig, bai, topo, oc["wave_height"][0])

    fig.add_artist(plt.Line2D([0.02, 0.98], [0.06, 0.06], color=PRETO, lw=0.5,
                              transform=fig.transFigure))
    fig.text(0.02, 0.015, "Baía: modelo aproximado (grade ~8 km).", fontsize=5,
             color=VERMELHO)
    fig.text(0.98, 0.015, "Dados: Open-Meteo", fontsize=5, color=PRETO, ha="right")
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
