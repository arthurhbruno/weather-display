"""
Protótipo da TELA 3 da Note4C: previsão do tempo das próximas 24 h em Niterói,
em 400x300 px e só com as 4 cores da tela (BWRY).

Layout:
  ┌ cabeçalho: Tempo · Niterói · data · hora ──────────────────┐
  │ ícone + temp agora │ ícones do tempo a cada 3 h            │
  │ descrição          │ temperatura (curva, mín/máx marcados) │
  │ mín / máx          ├───────────────────────────────────────┤
  │ chuva % e mm       │ chance de chuva (barras) + mm         │
  │ nascer / pôr do sol│ eixo de horas comum                   │
  └ "Dados: Open-Meteo" ───────────────────────────────────────┘

Ícones desenhados com formas simples (sol, lua, nuvem, chuva, raio), para
poderem ser refeitos em bitmap no firmware.

Saída: tela3.png (400x300) e tela3_2x.png.
Uso:   python testes/tela3_tempo.py
"""

import json
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Polygon

BRANCO = "#FFFFFF"
PRETO = "#000000"
VERMELHO = "#FF0000"
AMARELO = "#FFFF00"

HORAS = 24
LAT, LON = -22.90, -43.10  # Niterói (terra), ver PLANO.md §3
LIMITE_CHUVA = 60  # %, acima disso a barra fica vermelha

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]

# Códigos WMO → (tipo de ícone, descrição)
def classificar(codigo):
    c = int(codigo)
    if c == 0:
        return "limpo", "Céu limpo"
    if c in (1, 2):
        return "parcial", "Poucas nuvens" if c == 1 else "Parc. nublado"
    if c == 3:
        return "nublado", "Nublado"
    if c in (45, 48):
        return "neblina", "Neblina"
    if 51 <= c <= 57:
        return "garoa", "Garoa"
    if 61 <= c <= 67 or 80 <= c <= 82:
        return "chuva", "Chuva forte" if c in (65, 67, 82) else "Chuva"
    if 71 <= c <= 77 or c in (85, 86):
        return "chuva", "Neve"
    if c >= 95:
        return "trovoada", "Trovoada"
    return "nublado", f"código {c}"


def buscar_tempo():
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "temperature_2m,precipitation_probability,precipitation,"
                  "weather_code,is_day",
        "daily": "sunrise,sunset",
        "timezone": "auto",
        "forecast_hours": HORAS,
        "forecast_days": 2,
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=15) as r:
        dados = json.load(r)
    h = dados["hourly"]
    s = {k: np.array([np.nan if v is None else v for v in h[k]], dtype=float)
         for k in ("temperature_2m", "precipitation_probability", "precipitation",
                   "weather_code", "is_day")}
    s["time"] = [datetime.fromisoformat(t) for t in h["time"]]
    agora = s["time"][0]
    nasc = [datetime.fromisoformat(t) for t in dados["daily"]["sunrise"]]
    por = [datetime.fromisoformat(t) for t in dados["daily"]["sunset"]]
    s["nascer"] = next((t for t in nasc if t > agora), nasc[-1])
    s["por"] = next((t for t in por if t > agora), por[-1])
    s["celula"] = (dados["latitude"], dados["longitude"])
    return s


# ---------------------------------------------------------------- ícones

def _nuvem(ax, dx=0.0, dy=0.0, esc=1.0):
    """Nuvem = união de círculos. Contorno grosso por baixo, miolo branco por cima."""
    partes = [(-0.42, -0.12, 0.30), (-0.05, 0.08, 0.40), (0.38, -0.08, 0.32),
              (0.0, -0.22, 0.30), (-0.25, -0.25, 0.22), (0.25, -0.25, 0.22)]
    for borda in (True, False):
        for x, y, r in partes:
            ax.add_patch(Circle((dx + x * esc, dy + y * esc), r * esc,
                                facecolor=PRETO if borda else BRANCO,
                                edgecolor="none", zorder=2 if borda else 3))
    # O "contorno" é o círculo preto um pouco maior por trás
    for x, y, r in partes:
        ax.add_patch(Circle((dx + x * esc, dy + y * esc), r * esc + 0.07,
                            facecolor=PRETO, edgecolor="none", zorder=1))


def _sol(ax, dx=0.0, dy=0.0, esc=1.0):
    for a in np.radians(np.arange(0, 360, 45)):
        ax.plot([dx + 0.48 * esc * np.cos(a), dx + 0.72 * esc * np.cos(a)],
                [dy + 0.48 * esc * np.sin(a), dy + 0.72 * esc * np.sin(a)],
                color=PRETO, lw=1.0 * esc, solid_capstyle="round", zorder=1)
    ax.add_patch(Circle((dx, dy), 0.38 * esc, facecolor=AMARELO, edgecolor=PRETO,
                        lw=0.8, zorder=1))


def _lua(ax, dx=0.0, dy=0.0, esc=1.0):
    lua = Circle((dx, dy), 0.45 * esc, facecolor=AMARELO, edgecolor=PRETO, lw=0.8,
                 zorder=1)
    ax.add_patch(lua)
    sombra = Circle((dx + 0.25 * esc, dy + 0.18 * esc), 0.40 * esc, facecolor=BRANCO,
                    edgecolor=PRETO, lw=0.8, zorder=1)
    ax.add_patch(sombra)
    sombra.set_clip_path(lua)


def desenhar_icone(fig, ret, tipo, dia=True):
    """Desenha o ícone num quadrado [x, y, l, a] em coordenadas da figura."""
    ax = fig.add_axes(ret)
    ax.set_xlim(-1, 1)
    ax.set_ylim(-1, 1)
    ax.set_aspect("equal")
    ax.axis("off")
    astro = _sol if dia else _lua
    if tipo == "limpo":
        astro(ax, esc=1.2)
    elif tipo == "parcial":
        astro(ax, 0.30, 0.35, esc=0.85)
        _nuvem(ax, -0.1, -0.2, esc=0.95)
    elif tipo == "nublado":
        _nuvem(ax, 0, 0.05, esc=1.15)
    elif tipo == "neblina":
        for y in (0.35, 0.0, -0.35):
            ax.plot([-0.8, 0.8], [y, y], color=PRETO, lw=1.5, solid_capstyle="round")
    else:  # garoa, chuva, trovoada: nuvem em cima + algo embaixo
        _nuvem(ax, 0, 0.3, esc=1.0)
        if tipo == "garoa":
            for x in (-0.4, 0.0, 0.4):
                ax.plot(x, -0.6, marker="o", ms=1.5, color=PRETO)
        elif tipo == "chuva":
            for x in (-0.4, 0.0, 0.4):
                ax.plot([x + 0.1, x - 0.1], [-0.35, -0.85], color=PRETO, lw=1.1,
                        solid_capstyle="round")
        else:
            ax.add_patch(Polygon([(0.05, -0.2), (-0.3, -0.6), (0.0, -0.6),
                                  (-0.15, -0.95), (0.3, -0.45), (0.0, -0.45)],
                                 facecolor=VERMELHO, edgecolor=PRETO, lw=0.5, zorder=5))
    return ax


# ---------------------------------------------------------------- tela

def estilo_eixo(ax):
    for s in ax.spines.values():
        s.set_color(PRETO)
        s.set_linewidth(0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=PRETO, length=2, width=0.6, labelsize=5.5, pad=1)


def eixo_horas(ax, tempos, rotulos=True):
    ax.set_xlim(-0.5, HORAS - 0.5)
    ticks = [i for i, t in enumerate(tempos) if t.hour % 3 == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{tempos[i].hour:02d}" for i in ticks] if rotulos else [])
    return ticks


AX_X, AX_L = 0.40, 0.58  # posição horizontal comum dos gráficos


def montar_tela(s, escala=1):
    fig = plt.figure(figsize=(4, 3), dpi=100 * escala, facecolor=BRANCO)
    t = s["time"]
    agora = t[0]
    temp, prob, mm = s["temperature_2m"], s["precipitation_probability"], s["precipitation"]
    tipo0, desc0 = classificar(s["weather_code"][0])

    # Cabeçalho
    fig.text(0.02, 0.935, "Tempo", fontsize=9, weight="bold", color=PRETO)
    fig.text(0.17, 0.94, "Niterói", fontsize=6, color=PRETO)
    fig.text(0.98, 0.935, f"{DIAS[agora.weekday()]} {agora:%d/%m}  {agora:%H:%M}",
             fontsize=7, color=PRETO, ha="right")
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.915, 0.915], color=PRETO, lw=0.8,
                              transform=fig.transFigure))

    # Coluna esquerda: agora
    desenhar_icone(fig, [0.02, 0.64, 0.15, 0.20], tipo0, dia=bool(s["is_day"][0]))
    fig.text(0.19, 0.69, f"{temp[0]:.0f}°", fontsize=17, weight="bold", color=PRETO)
    fig.text(0.03, 0.57, desc0, fontsize=7, weight="bold", color=PRETO)
    i_min, i_max = int(np.nanargmin(temp)), int(np.nanargmax(temp))
    fig.text(0.03, 0.50, f"mín {temp[i_min]:.0f}°  máx {temp[i_max]:.0f}°",
             fontsize=6.5, color=PRETO)
    p_max = np.nanmax(prob)
    cor_chuva = VERMELHO if p_max >= LIMITE_CHUVA else PRETO
    fig.text(0.03, 0.43, f"chuva até {p_max:.0f}%", fontsize=6.5, color=cor_chuva,
             weight="bold")
    fig.text(0.03, 0.375, f"total {np.nansum(mm):.1f} mm em 24 h", fontsize=5.5,
             color=PRETO)
    desenhar_icone(fig, [0.025, 0.215, 0.05, 0.065], "limpo", dia=True)
    fig.text(0.085, 0.235, f"nasce {s['nascer']:%H:%M}", fontsize=5.5, color=PRETO)
    desenhar_icone(fig, [0.025, 0.145, 0.05, 0.065], "limpo", dia=False)
    fig.text(0.085, 0.165, f"põe   {s['por']:%H:%M}", fontsize=5.5, color=PRETO)

    # Ícones a cada 3 h, acima do gráfico de temperatura
    ticks = [i for i, ti in enumerate(t) if ti.hour % 3 == 0]
    for i in ticks:
        xf = AX_X + AX_L * (i + 0.5) / HORAS
        tipo, _ = classificar(s["weather_code"][i])
        desenhar_icone(fig, [xf - 0.03, 0.80, 0.06, 0.08], tipo, dia=bool(s["is_day"][i]))

    # Temperatura
    ax = fig.add_axes([AX_X, 0.50, AX_L, 0.28], facecolor=BRANCO)
    x = np.arange(len(t))
    ax.axvspan(-0.5, 0.5, color=AMARELO, lw=0, zorder=0)
    try:
        from scipy.interpolate import CubicSpline
        xs = np.linspace(0, len(t) - 1, 300)
        ax.plot(xs, CubicSpline(x, temp)(xs), color=PRETO, lw=1.3, zorder=3)
    except ImportError:
        ax.plot(x, temp, color=PRETO, lw=1.3, zorder=3)
    faixa = max(np.nanmax(temp) - np.nanmin(temp), 4)
    ax.set_ylim(np.nanmin(temp) - 0.35 * faixa, np.nanmax(temp) + 0.35 * faixa)
    for i, va, dy in ((i_max, "bottom", 0.08), (i_min, "top", -0.08)):
        ax.plot(i, temp[i], "o", ms=3, mfc=BRANCO, mec=PRETO, mew=0.8, zorder=4)
        ha = "left" if i < 2 else "right" if i > HORAS - 3 else "center"
        ax.text(i, temp[i] + dy * faixa, f"{temp[i]:.0f}°", fontsize=6, weight="bold",
                ha=ha, va=va, color=PRETO, zorder=5)
    # Nascer e pôr do sol como marcas no eixo
    for marco in (s["nascer"], s["por"]):
        xm = (marco - agora).total_seconds() / 3600
        if 0 <= xm <= HORAS - 1:
            ax.axvline(xm, color=PRETO, lw=0.5, ls=":", zorder=1)
    eixo_horas(ax, t, rotulos=False)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0f}°"))
    ax.locator_params(axis="y", nbins=4)
    estilo_eixo(ax)

    # Chuva
    ax2 = fig.add_axes([AX_X, 0.16, AX_L, 0.27], facecolor=BRANCO)
    ax2.axvspan(-0.5, 0.5, color=AMARELO, lw=0, zorder=0)
    cores = [VERMELHO if p >= LIMITE_CHUVA else BRANCO for p in prob]
    ax2.bar(x, prob, width=0.8, color=cores, edgecolor=PRETO, linewidth=0.5, zorder=2)
    ax2.axhline(LIMITE_CHUVA, color=VERMELHO, lw=0.5, ls="--", zorder=1)
    # Chuva em mm somada em blocos de 3 h, escrita acima das barras
    for i in ticks:
        soma = np.nansum(mm[i:i + 3])
        if soma >= 0.1:
            ax2.text(i + 1, 106, f"{soma:.1f}" if soma < 10 else f"{soma:.0f}",
                     fontsize=5, ha="center", va="bottom", color=PRETO)
    ax2.set_ylim(0, 122)
    ax2.set_yticks([0, 50, 100])
    ax2.set_yticklabels(["0", "50", "100%"])
    eixo_horas(ax2, t)
    estilo_eixo(ax2)
    ax2.text(0.0, 1.03, "CHUVA  barras = chance %   números = mm em 3 h",
             transform=ax2.transAxes, fontsize=5, ha="left", va="bottom", color=PRETO)

    fig.add_artist(plt.Line2D([0.02, 0.98], [0.06, 0.06], color=PRETO, lw=0.5,
                              transform=fig.transFigure))
    fig.text(0.98, 0.015, "Dados: Open-Meteo", fontsize=5, color=PRETO, ha="right")
    return fig


def main():
    s = buscar_tempo()
    print(f"Célula usada: {s['celula'][0]:.3f}, {s['celula'][1]:.3f}")
    for i, ti in enumerate(s["time"]):
        tipo, desc = classificar(s["weather_code"][i])
        print(f"  {ti:%d/%m %H:%M}  {s['temperature_2m'][i]:5.1f}°  "
              f"{s['precipitation_probability'][i]:3.0f}%  {s['precipitation'][i]:4.1f} mm  "
              f"{'dia ' if s['is_day'][i] else 'noite'}  {desc}")
    print(f"Nascer {s['nascer']:%d/%m %H:%M}, pôr {s['por']:%d/%m %H:%M}")

    saida = Path(__file__).with_name("tela3.png")
    montar_tela(s, escala=1).savefig(saida, facecolor=BRANCO)
    montar_tela(s, escala=2).savefig(saida.with_name("tela3_2x.png"), facecolor=BRANCO)
    print(f"Salvo: {saida} (400x300) e tela3_2x.png")


if __name__ == "__main__":
    main()
