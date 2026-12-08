"""
Testes do formato 2 bpp contra o que o firmware de referência espera.

Uso:  python servidor/test_epd.py
"""

import numpy as np

import epd


def test_ordem_dos_bits():
    # Pixels 0..3 da primeira linha: vermelho, preto, amarelo, branco
    # → 11 00 10 01 = 0xC9 (pixel mais à esquerda nos bits mais altos)
    c = np.ones((epd.ALTURA, epd.LARGURA), dtype=np.uint8)
    c[0, :4] = [3, 0, 2, 1]
    dados = epd.empacotar(c)
    assert dados[0] == 0xC9, hex(dados[0])
    assert dados[1] == 0x55


def test_tela_branca_igual_ao_firmware():
    # O firmware preenche o buffer branco com 0x55 (rawdraw: WHITE = 01)
    c = np.ones((epd.ALTURA, epd.LARGURA), dtype=np.uint8)
    assert epd.empacotar(c) == bytes([0x55]) * epd.TAMANHO


def test_cores_solidas_iguais_ao_firmware():
    # custom_lcd_display.cc: preto 0x00, branco 0x55, amarelo 0xAA, vermelho 0xFF
    for codigo, byte in ((0, 0x00), (1, 0x55), (2, 0xAA), (3, 0xFF)):
        c = np.full((epd.ALTURA, epd.LARGURA), codigo, dtype=np.uint8)
        assert epd.empacotar(c) == bytes([byte]) * epd.TAMANHO


def test_linha_e_coluna():
    # Pixel (x=5, y=2) → byte 2*100 + 5//4 = 201, posição 1 dentro do byte (shift 4)
    c = np.ones((epd.ALTURA, epd.LARGURA), dtype=np.uint8)
    c[2, 5] = 0
    dados = epd.empacotar(c)
    assert dados[201] == 0b01_00_01_01
    assert sum(b != 0x55 for b in dados) == 1


def test_ida_e_volta():
    rng = np.random.default_rng(1)
    c = rng.integers(0, 4, (epd.ALTURA, epd.LARGURA), dtype=np.uint8)
    assert (epd.desempacotar(epd.empacotar(c)) == c).all()


def test_quantizar():
    img = np.array([[[0, 0, 0], [255, 255, 255], [255, 255, 0], [255, 0, 0],
                     [120, 120, 120],   # cinza de borda de texto → preto
                     [235, 235, 235],   # quase branco → branco
                     [250, 240, 40],    # amarelo levemente suavizado → amarelo
                     [230, 60, 60]]],   # vermelho suavizado → vermelho
                   dtype=np.uint8)
    assert epd.quantizar(img).tolist() == [[0, 1, 2, 3, 0, 1, 2, 3]]


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print(f"ok  {nome}")
