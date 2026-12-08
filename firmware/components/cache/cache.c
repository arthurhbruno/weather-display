#include "cache.h"

#include <stdio.h>
#include <string.h>

#include "esp_log.h"
#include "esp_partition.h"
#include "nvs.h"

static const char *TAG = "cache";

#define TAM_TELA  30000
#define TAM_SLOT  0x8000  // 32 KB, múltiplo do setor de 4 KB
#define AREA      0x20000 // últimos 128 KB da partição assets
#define TAM_SHA   64

static const esp_partition_t *s_part;
static size_t s_escrito[CACHE_TELAS];

static size_t inicio(int tela)
{
    return s_part->size - AREA + (size_t)tela * TAM_SLOT;
}

static void chave(int tela, char *k)
{
    snprintf(k, 8, "sha%d", tela);
}

esp_err_t cache_init(void)
{
    s_part = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "assets");
    if (s_part == NULL) {
        ESP_LOGE(TAG, "partição assets não encontrada");
        return ESP_ERR_NOT_FOUND;
    }
    return ESP_OK;
}

static bool ler_sha(int tela, char *sha)
{
    nvs_handle_t h;
    if (nvs_open("cache", NVS_READONLY, &h) != ESP_OK) {
        return false;
    }
    char k[8];
    chave(tela, k);
    size_t n = TAM_SHA + 1;
    const bool ok = nvs_get_str(h, k, sha, &n) == ESP_OK;
    nvs_close(h);
    return ok;
}

bool cache_valida(int tela)
{
    char sha[TAM_SHA + 1];
    return s_part && ler_sha(tela, sha);
}

bool cache_igual(int tela, const char *novo)
{
    char sha[TAM_SHA + 1];
    return s_part && ler_sha(tela, sha) && strncmp(sha, novo, TAM_SHA) == 0;
}

static esp_err_t gravar_sha(int tela, const char *sha)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open("cache", NVS_READWRITE, &h);
    if (err != ESP_OK) {
        return err;
    }
    char k[8];
    chave(tela, k);
    if (sha) {
        char s[TAM_SHA + 1];
        memcpy(s, sha, TAM_SHA);
        s[TAM_SHA] = '\0';
        err = nvs_set_str(h, k, s);
    } else {
        err = nvs_erase_key(h, k);
        if (err == ESP_ERR_NVS_NOT_FOUND) {
            err = ESP_OK;
        }
    }
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    return err;
}

esp_err_t cache_comecar(int tela)
{
    if (!s_part) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t err = gravar_sha(tela, NULL);
    if (err == ESP_OK) {
        err = esp_partition_erase_range(s_part, inicio(tela), TAM_SLOT);
    }
    s_escrito[tela] = 0;
    return err;
}

esp_err_t cache_escrever(int tela, const uint8_t *dados, size_t len)
{
    if (s_escrito[tela] + len > TAM_TELA) {
        ESP_LOGE(TAG, "tela %d maior que %d bytes", tela + 1, TAM_TELA);
        return ESP_ERR_INVALID_SIZE;
    }
    esp_err_t err = esp_partition_write(s_part, inicio(tela) + s_escrito[tela], dados, len);
    if (err == ESP_OK) {
        s_escrito[tela] += len;
    }
    return err;
}

esp_err_t cache_concluir(int tela, const char *sha)
{
    if (s_escrito[tela] != TAM_TELA) {
        ESP_LOGE(TAG, "tela %d com %u bytes, esperado %d", tela + 1, (unsigned)s_escrito[tela],
                 TAM_TELA);
        return ESP_ERR_INVALID_SIZE;
    }
    return gravar_sha(tela, sha);
}

int64_t cache_gerado(void)
{
    nvs_handle_t h;
    int64_t v = 0;
    if (nvs_open("cache", NVS_READONLY, &h) == ESP_OK) {
        nvs_get_i64(h, "gerado", &v);
        nvs_close(h);
    }
    return v;
}

esp_err_t cache_gravar_gerado(int64_t gerado)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open("cache", NVS_READWRITE, &h);
    if (err != ESP_OK) {
        return err;
    }
    int64_t atual = 0;
    if (nvs_get_i64(h, "gerado", &atual) != ESP_OK || atual != gerado) {
        err = nvs_set_i64(h, "gerado", gerado);
        if (err == ESP_OK) {
            err = nvs_commit(h);
        }
    }
    nvs_close(h);
    return err;
}

esp_err_t cache_ler(int tela, uint8_t *buf, size_t len)
{
    if (!cache_valida(tela)) {
        return ESP_ERR_NOT_FOUND;
    }
    if (len != TAM_TELA) {
        return ESP_ERR_INVALID_SIZE;
    }
    return esp_partition_read(s_part, inicio(tela), buf, len);
}
