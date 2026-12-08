"""
Tamanhos de texto das telas da Note4C (PLANO.md §1.3).

As telas são desenhadas com dpi 100 em 400x300 px, então tamanho em pt = px * 0.72.
Testado na própria tela (folhas de fontes, fase 5): com DejaVu Sans sem
antialiasing, 9 px é o menor tamanho legível. Negrito fica pior que o normal em
tamanhos pequenos e borrava os títulos grandes: nada de negrito.
Texto vermelho e texto preto sobre fundo amarelo continuam legíveis.

servidor/gerar_telas.py confere essas regras em todo texto das telas.

Também tem o cabeçalho e o rodapé comuns às 3 telas.
"""

import matplotlib.pyplot as plt

PRETO = "#000000"
VERMELHO = "#FF0000"
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def px(n):
    """Altura da fonte em pixels → tamanho em pontos (dpi 100)."""
    return n * 72 / 100


PEQUENO = px(9)    # mínimo: eixos, legendas, notas, horários
MEDIO = px(11)     # valores secundários
TITULO = px(14)    # cabeçalho
GRANDE = px(22)    # valor principal de cada tela

MINIMO_PT = PEQUENO


def cabecalho(fig, titulo, agora):
    """Título à esquerda, dia e hora dos dados à direita, linha embaixo (y > 277 px)."""
    fig.text(0.02, 0.962, titulo, fontsize=TITULO, color=PRETO, va="center")
    fig.text(0.98, 0.962, f"{DIAS[agora.weekday()]} {agora:%d/%m}  {agora:%H:%M}",
             fontsize=MEDIO, color=PRETO, ha="right", va="center")
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.922, 0.922], color=PRETO, lw=0.8,
                              transform=fig.transFigure))


def rodape(fig, aviso=None):
    """Linha, aviso em vermelho à esquerda e a fonte dos dados à direita (y < 17 px)."""
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.055, 0.055], color=PRETO, lw=0.5,
                              transform=fig.transFigure))
    if aviso:
        fig.text(0.02, 0.025, aviso, fontsize=PEQUENO, color=VERMELHO, va="center")
    fig.text(0.98, 0.025, "Dados: Open-Meteo", fontsize=PEQUENO, color=PRETO, ha="right",
             va="center")
