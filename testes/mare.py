"""
Teste: gráfico de maré das próximas 24 h na Baía de Guanabara (Open-Meteo Marine),
usando só as 4 cores da tela da Note4C (preto / branco / vermelho / amarelo).

Preamar e baixa-mar são achadas como no PLANO.md §2.3: máximos/mínimos locais da
série horária, refinados com uma parábola pelos 3 pontos vizinhos.

Saída: mare.png em 400x300 px (tamanho real da tela) e uma prévia 2x.

Uso:  python testes/mare.py
"""

import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

# Centro da Baía de Guanabara (mesmo ponto da rosa dos ventos)
LAT, LON = -22.82, -43.15

BRANCO = "#FFFFFF"
PRETO = "#000000"
VERMELHO = "#FF0000"
AMARELO = "#FFFF00"

HORAS = 24
MARGEM = 2  # horas extras de cada lado, para achar extremos nas bordas da janela


def buscar_mare():
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "sea_level_height_msl",
        "timezone": "auto",
        "past_hours": MARGEM,
        "forecast_hours": HORAS + MARGEM,
        "cell_selection": "sea",
    }
    url = "https://marine-api.open-meteo.com/v1/marine?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as r:
        dados = json.load(r)
    h = dados["hourly"]
    tempos = [datetime.fromisoformat(t) for t in h["time"]]
    nivel = np.array([np.nan if v is None else v for v in h["sea_level_height_msl"]],
                     dtype=float)
    return tempos, nivel, dados


def extremos(nivel):
    """Lista de (x_fracionário, altura, 'alta'|'baixa') refinados por parábola."""
    res = []
    for i in range(1, len(nivel) - 1):
        a, b, c = nivel[i - 1], nivel[i], nivel[i + 1]
        if np.isnan([a, b, c]).any():
            continue
        if b > a and b >= c:
            tipo = "alta"
        elif b < a and b <= c:
            tipo = "baixa"
        else:
            continue
        den = a - 2 * b + c
        dx = 0.5 * (a - c) / den if den != 0 else 0.0
        res.append((i + dx, b - 0.25 * (a - c) * dx, tipo))
    return res


def plotar(tempos, nivel, escala=1):
    t0 = tempos[0]
    x = np.array([(t - t0).total_seconds() / 3600 for t in tempos])
    # Janela visível: da hora atual (índice MARGEM) até +24 h
    xi, xf = x[MARGEM], x[MARGEM] + HORAS
    ext = [e for e in extremos(nivel) if xi <= e[0] <= xf]

    fig = plt.figure(figsize=(4, 3), dpi=100 * escala, facecolor=BRANCO)
    ax = fig.add_axes([0.11, 0.30, 0.86, 0.56], facecolor=BRANCO)

    # Curva suavizada (interpolação cúbica só para o desenho)
    xs = np.linspace(x[0], x[-1], 400)
    ys = np.interp(xs, x, nivel)
    try:
        from scipy.interpolate import CubicSpline
        ys = CubicSpline(x, nivel)(xs)
    except ImportError:
        pass

    # Faixa amarela na hora atual (PLANO.md §4)
    ax.axvspan(xi, xi + 1, color=AMARELO, lw=0, zorder=0)
    ax.axhline(0, color=PRETO, lw=0.4, ls=":", zorder=1)
    ax.plot(xs, ys, color=PRETO, lw=1.4, zorder=3)

    amp = np.nanmax(np.abs(nivel)) or 0.1
    for xe, ye, tipo in ext:
        ax.plot(xe, ye, marker="^" if tipo == "alta" else "v", ms=6,
                mfc=AMARELO, mec=PRETO, mew=0.8, zorder=4)
        hora = (t0 + timedelta(hours=xe)).strftime("%H:%M")
        dy = 0.28 * amp if tipo == "alta" else -0.28 * amp
        # Perto das bordas, alinha o rótulo para dentro do gráfico
        ha = "left" if xe - xi < 1.5 else "right" if xf - xe < 1.5 else "center"
        ax.text(xe, ye + dy, f"{hora}\n{ye:+.2f}", fontsize=5.5, color=PRETO,
                ha=ha, va="bottom" if tipo == "alta" else "top",
                family="monospace", zorder=5)

    ax.set_xlim(xi, xf)
    ax.set_ylim(-amp * 1.75, amp * 1.75)
    # Marcas a cada 3 h, em horas cheias locais
    ticks = [v for v in x if xi <= v <= xf and tempos[int(v)].hour % 3 == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{tempos[int(v)].hour:02d}" for v in ticks], fontsize=6)
    ax.tick_params(axis="y", labelsize=6)
    ax.tick_params(colors=PRETO, length=2, width=0.6)
    ax.set_ylabel("m (NMM)", fontsize=6, color=PRETO, labelpad=1)
    for s in ax.spines.values():
        s.set_color(PRETO)
        s.set_linewidth(0.6)
    ax.spines[["top", "right"]].set_visible(False)

    fig.text(0.03, 0.92, "MARÉ 24h", fontsize=9, weight="bold", color=PRETO)
    fig.text(0.30, 0.925, "Baía de Guanabara", fontsize=6, color=PRETO)
    agora = tempos[MARGEM]
    fig.text(0.97, 0.925, agora.strftime("%d/%m %H:%M"), fontsize=6, color=PRETO,
             ha="right")

    # Lista dos extremos embaixo do gráfico
    linha = "   ".join(
        f"{'▲' if t == 'alta' else '▼'} {(t0 + timedelta(hours=xe)).strftime('%H:%M')} {ye:+.2f}m"
        for xe, ye, t in ext
    )
    fig.text(0.03, 0.15, linha, fontsize=6, family="DejaVu Sans Mono", color=PRETO)
    fig.text(0.03, 0.04, "Aproximado (grade ~8 km). Não serve para navegação.",
             fontsize=5, color=VERMELHO)
    fig.text(0.97, 0.04, "Dados: Open-Meteo", fontsize=5, color=PRETO, ha="right")
    return fig, ext, t0


def main():
    tempos, nivel, dados = buscar_mare()
    print(f"Célula usada: {dados['latitude']:.3f}, {dados['longitude']:.3f} "
          f"({dados['timezone']})")
    for t, v in zip(tempos, nivel):
        print(f"{t:%Y-%m-%d %H:%M}  {v:+.2f} m")

    saida = Path(__file__).with_name("mare.png")
    fig, ext, t0 = plotar(tempos, nivel, escala=1)
    fig.savefig(saida, facecolor=BRANCO)
    plotar(tempos, nivel, escala=2)[0].savefig(saida.with_name("mare_2x.png"),
                                               facecolor=BRANCO)
    print("\nExtremos:")
    for xe, ye, tipo in ext:
        print(f"  {'preamar ' if tipo == 'alta' else 'baixa-mar'} "
              f"{t0 + timedelta(hours=xe):%d/%m %H:%M}  {ye:+.2f} m")
    print(f"Salvo: {saida} (400x300) e mare_2x.png")


if __name__ == "__main__":
    main()
