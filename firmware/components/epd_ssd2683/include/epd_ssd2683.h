// Tela e-ink 4,2" 400x300 BWRY com controlador SSD2683 (Zectrix Note4C).
//
// Formato do buffer (igual ao servidor/epd.py e ao firmware de referência):
//   2 bits por pixel: 00 preto, 01 branco, 10 amarelo, 11 vermelho;
//   4 pixels por byte, o da esquerda nos bits mais altos;
//   linha a linha, de cima para baixo: 100 bytes x 300 linhas = 30.000 bytes.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#define EPD_WIDTH       400
#define EPD_HEIGHT      300
#define EPD_ROW_BYTES   (EPD_WIDTH / 4)
#define EPD_BUFFER_SIZE (EPD_ROW_BYTES * EPD_HEIGHT)  // 30.000

#define EPD_BLACK  0
#define EPD_WHITE  1
#define EPD_YELLOW 2
#define EPD_RED    3

// Byte com 4 pixels da mesma cor (preto 0x00, branco 0x55, amarelo 0xAA, vermelho 0xFF)
#define EPD_SOLID(c) ((uint8_t)(((c) << 6) | ((c) << 4) | ((c) << 2) | (c)))

// Configura SPI e pinos. Chamar uma vez.
esp_err_t epd_init(void);

// Liga o painel, envia a imagem, atualiza e desliga o painel de novo.
// Bloqueia durante a atualização (~20 s). len precisa ser EPD_BUFFER_SIZE.
esp_err_t epd_show(const uint8_t *buf, size_t len);
