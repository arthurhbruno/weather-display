"""
Teste: rosa dos ventos das próximas 24 h na Baía de Guanabara (Open-Meteo),
usando só as 4 cores da tela da Note4C (preto / branco / vermelho / amarelo).

Saída: rosa_ventos.png em 400x300 px (tamanho real da tela) e uma prévia 2x.

Uso:  python testes/rosa_ventos.py
"""

import json
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

# Centro da Baía de Guanabara
LAT, LON = -22.82, -43.15

# Paleta BWRY da tela (valores RGB puros, o driver mapeia para os 4 pigmentos)
BRANCO = "#FFFFFF"
PRETO = "#000000"
VERMELHO = "#FF0000"
AMARELO = "#FFFF00"

# Faixas de intensidade (kn). Segue o PLANO.md: vermelho = acima do limite (20 kn).
FAIXAS = [
    (0, 10, AMARELO, "< 10 kn"),
    (10, 20, PRETO, "10–20 kn"),
    (20, np.inf, VERMELHO, "≥ 20 kn"),
]

N_SETORES = 16
ROTULOS = ["N", "", "NE", "", "E", "", "SE", "", "S", "", "SW", "", "W", "", "NW", ""]


def buscar_vento():
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "wind_speed_10m,wind_direction_10m,wind_gusts_10m",
        "wind_speed_unit": "kn",
        "timezone": "auto",
        "forecast_hours": 24,
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as r:
        dados = json.load(r)
    h = dados["hourly"]
    return (
        h["time"],
        np.array(h["wind_speed_10m"], dtype=float),
        np.array(h["wind_direction_10m"], dtype=float),
        np.array(h["wind_gusts_10m"], dtype=float),
        dados,
    )


def setor(direcao):
    """Índice do setor (0 = N) com o setor centrado na direção."""
    largura = 360 / N_SETORES
    return (((direcao + largura / 2) % 360) // largura).astype(int)


def plotar(tempos, vel, dirc, rajada, escala=1):
    largura_rad = 2 * np.pi / N_SETORES
    angulos = np.arange(N_SETORES) * largura_rad
    idx = setor(dirc)

    fig = plt.figure(figsize=(4, 3), dpi=100 * escala, facecolor=BRANCO)
    ax = fig.add_axes([0.02, 0.08, 0.62, 0.84], projection="polar", facecolor=BRANCO)
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)  # sentido horário, como na bússola

    base = np.zeros(N_SETORES)
    for vmin, vmax, cor, _ in FAIXAS:
        mask = (vel >= vmin) & (vel < vmax)
        contagem = np.bincount(idx[mask], minlength=N_SETORES).astype(float)
        if contagem.any():
            ax.bar(
                angulos, contagem, width=largura_rad * 0.9, bottom=base,
                color=cor, edgecolor=PRETO, linewidth=0.6, align="center",
            )
        base += contagem

    ax.set_xticks(angulos)
    ax.set_xticklabels(ROTULOS, fontsize=7, color=PRETO)
    rmax = max(base.max(), 1)
    ax.set_ylim(0, rmax * 1.05)
    ax.set_yticks(np.linspace(0, rmax, 3)[1:])
    ax.set_yticklabels([f"{int(t)}h" for t in np.linspace(0, rmax, 3)[1:]], fontsize=5)
    ax.tick_params(colors=PRETO, pad=0)
    ax.grid(color=PRETO, linewidth=0.3, linestyle=":")
    ax.spines["polar"].set_color(PRETO)
    ax.spines["polar"].set_linewidth(0.6)

    # Painel lateral: legenda + resumo
    fig.text(0.67, 0.90, "VENTO 24h", fontsize=9, weight="bold", color=PRETO)
    fig.text(0.67, 0.84, "Baía de Guanabara", fontsize=6, color=PRETO)
    y = 0.72
    for _, _, cor, rotulo in FAIXAS:
        fig.patches.append(plt.Rectangle((0.67, y - 0.01), 0.04, 0.045, color=cor,
                                         ec=PRETO, lw=0.6, transform=fig.transFigure))
        fig.text(0.73, y, rotulo, fontsize=6.5, color=PRETO, va="bottom")
        y -= 0.08

    i_max = int(np.argmax(vel))
    resumo = (
        f"média  {vel.mean():4.1f} kn\n"
        f"máx    {vel.max():4.1f} kn\n"
        f"  às {tempos[i_max][11:16]}"
    )
    fig.text(0.67, 0.25, resumo, fontsize=6.5, family="monospace", color=PRETO, va="bottom")
    # Rajada em vermelho quando passa do limite de alerta (PLANO.md §4)
    cor_raj = VERMELHO if rajada.max() >= 20 else PRETO
    fig.text(0.67, 0.17, f"rajada {rajada.max():4.1f} kn", fontsize=6.5,
             family="monospace", color=cor_raj, va="bottom", weight="bold")
    fig.text(0.67, 0.05, "Dados: Open-Meteo", fontsize=5, color=PRETO)
    fig.text(0.02, 0.02, f"{tempos[0][:10]} {tempos[0][11:16]} → {tempos[-1][11:16]}",
             fontsize=5, color=PRETO)
    return fig


def main():
    tempos, vel, dirc, rajada, dados = buscar_vento()
    print(f"Célula usada: {dados['latitude']:.3f}, {dados['longitude']:.3f} "
          f"({dados['timezone']})")
    for t, v, d, g in zip(tempos, vel, dirc, rajada):
        print(f"{t}  {v:5.1f} kn  {d:5.0f}°  rajada {g:5.1f} kn")

    saida = Path(__file__).with_name("rosa_ventos.png")
    plotar(tempos, vel, dirc, rajada, escala=1).savefig(saida, facecolor=BRANCO)
    plotar(tempos, vel, dirc, rajada, escala=2).savefig(
        saida.with_name("rosa_ventos_2x.png"), facecolor=BRANCO)
    print(f"Salvo: {saida} (400x300) e rosa_ventos_2x.png")


if __name__ == "__main__":
    main()
