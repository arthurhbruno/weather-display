"""
Conversão de imagens para o formato da tela da Note4C (SSD2683, 400x300, BWRY).

Formato confirmado no firmware de referência (LazyYoun/youn-ink-fourcolor-firmware,
branch 2bp: main/rawdraw/rawdraw.h e custom_lcd_display.cc):

  - 2 bits por pixel: 00 = preto, 01 = branco, 10 = amarelo, 11 = vermelho
  - 4 pixels por byte; o pixel mais à esquerda fica nos bits mais altos (shift 6, 4, 2, 0)
  - linha a linha, de cima para baixo: 100 bytes por linha, 300 linhas = 30.000 bytes
  - o firmware manda esse buffer direto para a tela com o comando 0x10 (DTM1)
"""

import numpy as np

LARGURA, ALTURA = 400, 300
TAMANHO = LARGURA * ALTURA // 4  # 30.000 bytes

# Índice = código de 2 bits da tela
PALETA = np.array([
    (0, 0, 0),        # 00 preto
    (255, 255, 255),  # 01 branco
    (255, 255, 0),    # 10 amarelo
    (255, 0, 0),      # 11 vermelho
], dtype=np.int32)


def quantizar(rgb, limiar_preto=200, limiar_cor=60):
    """RGB (A, L, 3) → códigos 0..3. Sem dithering.

    Pensado para imagens com antialiasing:
      - pixel sem cor (cinza, max-min < limiar_cor) só vira preto ou branco.
        Vira preto se o brilho for < limiar_preto. Um limiar alto puxa as bordas
        para a tinta e mantém pontos e dois-pontos de textos pequenos.
      - pixel com cor vai para a cor mais próxima das 4.
    Sem essa separação, o cinza das bordas de texto preto às vezes vira amarelo.
    """
    rgb = rgb[..., :3].astype(np.int32)
    dist = ((rgb[:, :, None, :] - PALETA[None, None, :, :]) ** 2).sum(axis=-1)
    codigos = dist.argmin(axis=-1).astype(np.uint8)
    neutro = (rgb.max(axis=-1) - rgb.min(axis=-1)) < limiar_cor
    brilho = rgb.mean(axis=-1)
    codigos[neutro] = np.where(brilho[neutro] < limiar_preto, 0, 1)
    return codigos


def empacotar(codigos):
    """Códigos (300, 400) → 30.000 bytes no formato da tela."""
    if codigos.shape != (ALTURA, LARGURA):
        raise ValueError(f"imagem precisa ter {LARGURA}x{ALTURA}, veio "
                         f"{codigos.shape[1]}x{codigos.shape[0]}")
    c = codigos.reshape(ALTURA, LARGURA // 4, 4)
    dados = (c[..., 0] << 6) | (c[..., 1] << 4) | (c[..., 2] << 2) | c[..., 3]
    return dados.astype(np.uint8).tobytes()


def desempacotar(dados):
    """30.000 bytes → códigos (300, 400). Usado para conferir o .bin gerado."""
    if len(dados) != TAMANHO:
        raise ValueError(f"esperado {TAMANHO} bytes, veio {len(dados)}")
    b = np.frombuffer(dados, dtype=np.uint8).reshape(ALTURA, LARGURA // 4)
    c = np.stack([(b >> 6) & 3, (b >> 4) & 3, (b >> 2) & 3, b & 3], axis=-1)
    return c.reshape(ALTURA, LARGURA)


def codigos_para_rgb(codigos):
    """Códigos → imagem RGB, para gerar a prévia de como a tela vai ficar."""
    return PALETA[codigos].astype(np.uint8)
