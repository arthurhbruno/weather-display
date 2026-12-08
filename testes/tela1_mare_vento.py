"""
Protótipo da TELA 1 (principal) da Note4C: vento + maré das próximas 24 h na
Baía de Guanabara, em 400x300 px e só com as 4 cores da tela (BWRY).

Layout:
  ┌ cabeçalho: local · data · hora da atualização ─────────────┐
  │ rosa dos ventos  │ vento hora a hora (barras + rajada)     │
  │ vento agora      │ maré (curva + preamar/baixa-mar)        │
  │ legenda          │ eixo de horas comum                     │
  ├ lista de preamar / baixa-mar ──────────────────────────────┤
  └ avisos + "Dados: Open-Meteo" ──────────────────────────────┘

Reaproveita a busca de dados de rosa_ventos.py e mare.py.

Saída: tela1.png (400x300) e tela1_2x.png.
Uso:   python testes/tela1_mare_vento.py
"""

from datetime import timedelta
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from mare import MARGEM, buscar_mare, extremos
from rosa_ventos import FAIXAS, N_SETORES, buscar_vento, setor

BRANCO = "#FFFFFF"
PRETO = "#000000"
VERMELHO = "#FF0000"
AMARELO = "#FFFF00"

LIMITE_RAJADA = 20  # kn, acima disso fica vermelho (PLANO.md §4)
HORAS = 24
# Pontilhado espaçado (~1 px aceso a cada 4). Sem antialiasing, o ":" padrão em linha
# fina vira uma linha contínua e grossa na tela.
PONTILHADO = (0, (1, 4))
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
PONTOS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
          "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def cardeal(graus):
    return PONTOS[int(((graus + 11.25) % 360) // 22.5)]


def cor_faixa(v):
    for vmin, vmax, cor, _ in FAIXAS:
        if vmin <= v < vmax:
            return cor
    return FAIXAS[-1][2]


def estilo_eixo(ax):
    for s in ax.spines.values():
        s.set_color(PRETO)
        s.set_linewidth(0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=PRETO, length=2, width=0.6, labelsize=5.5, pad=1)


def desenhar_rosa(fig, vel, dirc):
    ax = fig.add_axes([0.045, 0.48, 0.27, 0.36], projection="polar", facecolor=BRANCO)
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    largura = 2 * np.pi / N_SETORES
    angulos = np.arange(N_SETORES) * largura
    idx = setor(dirc)
    base = np.zeros(N_SETORES)
    for vmin, vmax, cor, _ in FAIXAS:
        m = (vel >= vmin) & (vel < vmax)
        cont = np.bincount(idx[m], minlength=N_SETORES).astype(float)
        if cont.any():
            ax.bar(angulos, cont, width=largura * 0.9, bottom=base, color=cor,
                   edgecolor=PRETO, linewidth=0.5, align="center")
        base += cont
    ax.set_xticks(np.radians([0, 90, 180, 270]))
    ax.set_xticklabels(["N", "E", "S", "W"], fontsize=6, color=PRETO)
    ax.set_ylim(0, max(base.max(), 1) * 1.05)
    ax.set_yticks([])
    ax.tick_params(pad=-3)
    ax.grid(color=PRETO, linewidth=0.5, linestyle=PONTILHADO)
    ax.spines["polar"].set_color(PRETO)
    ax.spines["polar"].set_linewidth(0.6)


def desenhar_vento(fig, vel, rajada):
    ax = fig.add_axes([0.40, 0.60, 0.58, 0.25], facecolor=BRANCO)
    x = np.arange(HORAS) + 0.5
    ax.bar(x, vel[:HORAS], width=0.8, color=[cor_faixa(v) for v in vel[:HORAS]],
           edgecolor=PRETO, linewidth=0.4, zorder=2)
    cores_raj = [VERMELHO if g >= LIMITE_RAJADA else PRETO for g in rajada[:HORAS]]
    ax.scatter(x, rajada[:HORAS], marker="_", s=12, c=cores_raj, linewidths=1.0, zorder=3)
    topo = max(rajada.max(), LIMITE_RAJADA) * 1.1
    ax.axhline(LIMITE_RAJADA, color=VERMELHO, lw=0.5, ls="--", zorder=1)
    ax.set_xlim(0, HORAS)
    ax.set_ylim(0, topo)
    ax.set_yticks([0, 10, 20] + ([30] if topo > 33 else []))
    ax.set_xticks(range(0, HORAS + 1, 3))
    ax.set_xticklabels([])
    estilo_eixo(ax)
    ax.text(0.01, 1.02, "VENTO kn   ▮ média   – rajada", transform=ax.transAxes,
            fontsize=5.5, color=PRETO, va="bottom", family="DejaVu Sans")


def desenhar_mare(fig, tempos, nivel):
    t_agora = tempos[MARGEM]
    x = np.array([(t - t_agora).total_seconds() / 3600 for t in tempos])
    ax = fig.add_axes([0.40, 0.20, 0.58, 0.31], facecolor=BRANCO)

    xs = np.linspace(x[0], x[-1], 400)
    try:
        from scipy.interpolate import CubicSpline
        ys = CubicSpline(x, nivel)(xs)
    except ImportError:
        ys = np.interp(xs, x, nivel)

    ax.axvspan(0, 1, color=AMARELO, lw=0, zorder=0)  # hora atual
    ax.axhline(0, color=PRETO, lw=0.5, ls=PONTILHADO, zorder=1)
    ax.plot(xs, ys, color=PRETO, lw=1.2, zorder=3)

    # extremos(): índices da série completa → converte para horas desde agora
    ext = [(xe - MARGEM, ye, tipo) for xe, ye, tipo in extremos(nivel)
           if 0 <= xe - MARGEM <= HORAS]
    for xe, ye, tipo in ext:
        ax.plot(xe, ye, marker="^" if tipo == "alta" else "v", ms=4.5,
                mfc=AMARELO, mec=PRETO, mew=0.7, zorder=4)

    amp = np.nanmax(np.abs(nivel)) or 0.1
    ax.set_xlim(0, HORAS)
    ax.set_ylim(-amp * 1.3, amp * 1.3)
    ticks = list(range(0, HORAS + 1, 3))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{(t_agora + timedelta(hours=h)).hour:02d}" for h in ticks])
    estilo_eixo(ax)
    ax.text(0.01, 1.02, "MARÉ m", transform=ax.transAxes, fontsize=5.5,
            color=PRETO, va="bottom")
    return [(t_agora + timedelta(hours=xe), ye, tipo) for xe, ye, tipo in ext]


def montar_tela(tempos_v, vel, dirc, rajada, tempos_m, nivel, escala=1):
    fig = plt.figure(figsize=(4, 3), dpi=100 * escala, facecolor=BRANCO)
    agora = tempos_m[MARGEM]

    # Cabeçalho
    fig.text(0.02, 0.935, "Baía de Guanabara", fontsize=9, weight="bold", color=PRETO)
    fig.text(0.98, 0.935, f"{DIAS[agora.weekday()]} {agora:%d/%m}  {agora:%H:%M}",
             fontsize=7, color=PRETO, ha="right")
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.915, 0.915], color=PRETO, lw=0.8,
                              transform=fig.transFigure))

    # Coluna esquerda: rosa + vento agora + legenda
    desenhar_rosa(fig, vel, dirc)
    fig.text(0.03, 0.37, f"{vel[0]:.0f} kn {cardeal(dirc[0])}", fontsize=10,
             weight="bold", color=PRETO)
    cor_raj = VERMELHO if rajada[0] >= LIMITE_RAJADA else PRETO
    fig.text(0.03, 0.31, f"rajada {rajada[0]:.0f} kn", fontsize=6.5, color=cor_raj,
             weight="bold")
    i_max = int(np.argmax(rajada))
    cor_max = VERMELHO if rajada[i_max] >= LIMITE_RAJADA else PRETO
    fig.text(0.03, 0.255, f"máx {rajada[i_max]:.0f} kn às {tempos_v[i_max][11:16]}",
             fontsize=5.5, color=cor_max)
    y = 0.19
    for _, _, cor, rotulo in FAIXAS:
        fig.patches.append(plt.Rectangle((0.03, y), 0.025, 0.03, facecolor=cor,
                                         edgecolor=PRETO, lw=0.5,
                                         transform=fig.transFigure))
        fig.text(0.065, y + 0.003, rotulo, fontsize=5.5, color=PRETO)
        y -= 0.045

    # Coluna direita: vento e maré com o mesmo eixo de horas
    desenhar_vento(fig, vel, rajada)
    ext = desenhar_mare(fig, tempos_m, nivel)

    # Lista de preamar / baixa-mar
    linha = " ".join(f"{'▲' if t == 'alta' else '▼'}{h:%H:%M} {ye:+.2f}"
                     for h, ye, t in ext)
    fig.text(0.69, 0.085, linha, fontsize=5, family="DejaVu Sans Mono", color=PRETO,
             ha="center")

    fig.add_artist(plt.Line2D([0.02, 0.98], [0.06, 0.06], color=PRETO, lw=0.5,
                              transform=fig.transFigure))
    fig.text(0.02, 0.015, "Maré aproximada. Não serve para navegação.", fontsize=5,
             color=VERMELHO)
    fig.text(0.98, 0.015, "Dados: Open-Meteo", fontsize=5, color=PRETO, ha="right")
    return fig, ext


def main():
    tempos_v, vel, dirc, rajada, _ = buscar_vento()
    tempos_m, nivel, _ = buscar_mare()

    saida = Path(__file__).with_name("tela1.png")
    fig, ext = montar_tela(tempos_v, vel, dirc, rajada, tempos_m, nivel, escala=1)
    fig.savefig(saida, facecolor=BRANCO)
    montar_tela(tempos_v, vel, dirc, rajada, tempos_m, nivel, escala=2)[0].savefig(
        saida.with_name("tela1_2x.png"), facecolor=BRANCO)

    print(f"Vento agora: {vel[0]:.1f} kn {cardeal(dirc[0])} ({dirc[0]:.0f}°), "
          f"rajada {rajada[0]:.1f} kn")
    for h, ye, t in ext:
        print(f"  {'preamar  ' if t == 'alta' else 'baixa-mar'} {h:%d/%m %H:%M}  {ye:+.2f} m")
    print(f"Salvo: {saida} (400x300) e tela1_2x.png")


if __name__ == "__main__":
    main()
