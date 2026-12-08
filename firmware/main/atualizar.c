#include "atualizar.h"

#include <stdio.h>
#include <string.h>

#include "agenda.h"
#include "cache.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "net.h"

static const char *TAG = "atualizar";

#define URL_BASE        "https://arthurhbruno.github.io/weather-display/"
#define WIFI_TIMEOUT_MS 20000
#define SNTP_TIMEOUT_MS 5000
#define LIMITE_TOTAL_MS 60000  // não insiste mais que isso com o Wi-Fi ligado

typedef struct {
    char texto[2048];
    size_t n;
} meta_t;

static esp_err_t receber_meta(const uint8_t *d, size_t len, void *ctx)
{
    meta_t *m = ctx;
    if (m->n + len >= sizeof(m->texto)) {
        return ESP_ERR_INVALID_SIZE;
    }
    memcpy(m->texto + m->n, d, len);
    m->n += len;
    m->texto[m->n] = '\0';
    return ESP_OK;
}

static esp_err_t receber_tela(const uint8_t *d, size_t len, void *ctx)
{
    return cache_escrever(*(int *)ctx, d, len);
}

// Valor de texto de "campo" que aparece depois de "depois_de" (ou do começo).
// Basta para o meta.json gerado pelo servidor; não é um parser JSON geral.
static bool campo(const char *json, const char *depois_de, const char *nome, char *out, size_t tam)
{
    const char *p = json;
    if (depois_de && (p = strstr(json, depois_de)) == NULL) {
        return false;
    }
    char chave[32];
    snprintf(chave, sizeof(chave), "\"%s\"", nome);
    if ((p = strstr(p, chave)) == NULL || (p = strchr(p + strlen(chave), '"')) == NULL) {
        return false;
    }
    p++;
    const char *fim = strchr(p, '"');
    if (fim == NULL || (size_t)(fim - p) >= tam) {
        return false;
    }
    memcpy(out, p, fim - p);
    out[fim - p] = '\0';
    return true;
}

static int64_t ms_desde(int64_t t0)
{
    return (esp_timer_get_time() - t0) / 1000;
}

atualizacao_t atualizar(void)
{
    atualizacao_t r = {0};
    const int64_t t0 = esp_timer_get_time();
    if (net_wifi_connect(WIFI_TIMEOUT_MS) != ESP_OK) {
        goto fim;
    }
    net_sync_time(SNTP_TIMEOUT_MS);

    static meta_t meta;
    meta.n = 0;
    size_t total;
    if (net_http_get(URL_BASE "meta.json", receber_meta, &meta, &total) != ESP_OK) {
        goto fim;
    }
    char gerado[40];
    if (campo(meta.texto, NULL, "gerado_em", gerado, sizeof(gerado))) {
        r.gerado = agenda_iso_para_epoch(gerado);
        ESP_LOGI(TAG, "telas geradas em %s", gerado);
    }

    r.ok = true;
    for (int i = 0; i < CACHE_TELAS; i++) {
        char nome[8], sha[65], url[96];
        snprintf(nome, sizeof(nome), "\"tela%d\"", i + 1);
        if (!campo(meta.texto, nome, "sha256", sha, sizeof(sha)) || strlen(sha) != 64) {
            ESP_LOGE(TAG, "tela %d: sem sha256 no meta.json", i + 1);
            r.ok = false;
            continue;
        }
        if (cache_igual(i, sha)) {
            ESP_LOGI(TAG, "tela %d: igual à do cache", i + 1);
            continue;
        }
        if (ms_desde(t0) > LIMITE_TOTAL_MS) {
            ESP_LOGE(TAG, "tela %d: tempo total esgotado", i + 1);
            r.ok = false;
            continue;
        }
        snprintf(url, sizeof(url), URL_BASE "tela%d.bin", i + 1);
        int tela = i;
        esp_err_t err = cache_comecar(i);
        if (err == ESP_OK) {
            err = net_http_get(url, receber_tela, &tela, &total);
        }
        if (err == ESP_OK) {
            err = cache_concluir(i, sha);
        }
        if (err == ESP_OK) {
            ESP_LOGI(TAG, "tela %d: baixada (%u bytes)", i + 1, (unsigned)total);
            r.mudaram++;
        } else {
            ESP_LOGE(TAG, "tela %d: falhou (%s)", i + 1, esp_err_to_name(err));
            r.ok = false;
        }
    }
    if (r.ok && r.gerado) {
        cache_gravar_gerado(r.gerado);
    }

fim:
    net_wifi_disconnect();
    ESP_LOGI(TAG, "%s: %d tela(s) nova(s) em %lld ms", r.ok ? "ok" : "FALHOU", r.mudaram,
             (long long)ms_desde(t0));
    return r;
}
