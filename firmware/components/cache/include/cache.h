// Cache das telas na flash: cada tela (30.000 bytes) tem um espaço de 32 KB nos
// últimos 128 KB da partição "assets". O SHA-256 publicado no meta.json fica na
// NVS (namespace "cache") e só é gravado depois que o download termina inteiro,
// então uma tela pela metade nunca passa por válida.
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#define CACHE_TELAS 3

esp_err_t cache_init(void);

// A tela tem conteúdo válido com este hash (64 caracteres hex)?
bool cache_igual(int tela, const char *sha);
bool cache_valida(int tela);

// Download: cache_comecar() invalida e apaga o espaço; cache_escrever() grava em
// sequência; cache_concluir() confere o tamanho e guarda o hash.
esp_err_t cache_comecar(int tela);
esp_err_t cache_escrever(int tela, const uint8_t *dados, size_t len);
esp_err_t cache_concluir(int tela, const char *sha);

// Hora em que o servidor gerou as telas do cache (segundos desde 1970, UTC),
// guardada na NVS. 0 se desconhecida.
int64_t cache_gerado(void);
esp_err_t cache_gravar_gerado(int64_t gerado);

// Lê a tela inteira (30.000 bytes) para buf.
esp_err_t cache_ler(int tela, uint8_t *buf, size_t len);
