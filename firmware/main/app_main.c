// Fase 4 (PLANO.md §10): telas baixadas do GitHub Pages.
//
// - Ao ligar: conecta no Wi-Fi guardado na NVS, baixa o meta.json e só as telas
//   cujo SHA-256 mudou, grava no cache (flash) e mostra a tela 1.
// - Down: próxima tela (1 → 2 → 3 → 1). Up: anterior. BOOT: volta para a tela 1.
//   BOOT segurado por 2 s: atualiza agora.
// - Depois de 2 min sem apertos, dorme sem timer. BOOT ou Down acordam
//   (Up não consegue acordar, PLANO.md §5) e o aperto já conta como navegação.

#include <stdio.h>
#include <string.h>

#include "board.h"
#include "cache.h"
#include "epd_ssd2683.h"
#include "esp_bit_defs.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "net.h"
#include "nvs_flash.h"

static const char *TAG = "note4c";

#define URL_BASE       "https://arthurhbruno.github.io/weather-display/"
#define OCIOSO_S       120
#define SEGURAR_ATUALIZA 2000
#define WIFI_TIMEOUT_MS  20000

static RTC_DATA_ATTR int s_pagina;        // página pedida (0 = tela 1)
static RTC_DATA_ATTR int s_na_tela = -1;  // página que está desenhada (-1 = nenhuma)
static uint8_t s_img[EPD_BUFFER_SIZE];

// ---------------------------------------------------------------- atualização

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

// Retorna quantas telas mudaram no cache.
static int atualizar(void)
{
    const int64_t t0 = esp_timer_get_time();
    int mudaram = 0;
    if (net_wifi_connect(WIFI_TIMEOUT_MS) != ESP_OK) {
        goto fim;
    }

    static meta_t meta;
    meta.n = 0;
    size_t total;
    if (net_http_get(URL_BASE "meta.json", receber_meta, &meta, &total) != ESP_OK) {
        goto fim;
    }
    char gerado[40];
    if (campo(meta.texto, NULL, "gerado_em", gerado, sizeof(gerado))) {
        ESP_LOGI(TAG, "telas geradas em %s", gerado);
    }

    for (int i = 0; i < CACHE_TELAS; i++) {
        char nome[8], sha[65], url[96];
        snprintf(nome, sizeof(nome), "\"tela%d\"", i + 1);
        if (!campo(meta.texto, nome, "sha256", sha, sizeof(sha)) || strlen(sha) != 64) {
            ESP_LOGE(TAG, "tela %d: sem sha256 no meta.json", i + 1);
            continue;
        }
        if (cache_igual(i, sha)) {
            ESP_LOGI(TAG, "tela %d: igual à do cache", i + 1);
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
            mudaram++;
        } else {
            ESP_LOGE(TAG, "tela %d: falhou (%s)", i + 1, esp_err_to_name(err));
        }
    }

fim:
    net_wifi_disconnect();
    ESP_LOGI(TAG, "atualização: %d tela(s) nova(s) em %d ms", mudaram,
             (int)((esp_timer_get_time() - t0) / 1000));
    return mudaram;
}

// ---------------------------------------------------------------- telas

static int navegar(int pagina, board_btn_t b)
{
    switch (b) {
    case BOARD_BTN_DOWN: return (pagina + 1) % CACHE_TELAS;
    case BOARD_BTN_UP: return (pagina + CACHE_TELAS - 1) % CACHE_TELAS;
    case BOARD_BTN_BOOT: return 0;
    default: return pagina;
    }
}

static void desenhar(int pagina)
{
    if (pagina == s_na_tela) {
        return;
    }
    if (cache_ler(pagina, s_img, sizeof(s_img)) != ESP_OK) {
        ESP_LOGW(TAG, "tela %d não está no cache", pagina + 1);
        return;
    }
    ESP_LOGI(TAG, "desenhando a tela %d", pagina + 1);
    if (epd_show(s_img, sizeof(s_img)) == ESP_OK) {
        s_na_tela = pagina;
    }
}

void app_main(void)
{
    board_init();  // power hold primeiro
    esp_err_t err = nvs_flash_init();
    if (err != ESP_OK) {
        // Não apaga a NVS: ela guarda a rede Wi-Fi.
        ESP_LOGE(TAG, "NVS: %s", esp_err_to_name(err));
    }
    ESP_ERROR_CHECK(epd_init());
    cache_init();

    if (esp_sleep_get_wakeup_causes() & BIT(ESP_SLEEP_WAKEUP_EXT1)) {
        const uint64_t pinos = esp_sleep_get_ext1_wakeup_status();
        const board_btn_t b = (pinos & (1ULL << BOARD_PIN_BTN_BOOT)) ? BOARD_BTN_BOOT : BOARD_BTN_DOWN;
        s_pagina = navegar(s_pagina, b);
        ESP_LOGI(TAG, "acordou pelo botão %s", board_btn_name(b));
        board_led_blink(1, 200);
    } else {
        s_pagina = 0;  // ligou agora
        s_na_tela = -1;
        board_led_blink(1, 200);
        atualizar();
    }
    desenhar(s_pagina);

    ESP_LOGI(TAG, "Down = próxima, Up = anterior, BOOT = tela 1, BOOT 2 s = atualizar "
                  "(dorme após %d s parado)", OCIOSO_S);
    int64_t limite = esp_timer_get_time() + OCIOSO_S * 1000000LL;
    while (esp_timer_get_time() < limite) {
        uint32_t ms = 0;
        const board_btn_t b = board_btn_wait(500, &ms);
        if (b == BOARD_BTN_NONE) {
            continue;
        }
        board_led_blink(1, 200);
        if (b == BOARD_BTN_BOOT && ms >= SEGURAR_ATUALIZA) {
            ESP_LOGI(TAG, "BOOT segurado: atualizando");
            if (atualizar() > 0) {
                s_na_tela = -1;  // redesenha mesmo se a página não mudou
            }
            s_pagina = 0;
        } else {
            s_pagina = navegar(s_pagina, b);
            ESP_LOGI(TAG, "botão %s → tela %d", board_btn_name(b), s_pagina + 1);
        }
        desenhar(s_pagina);
        limite = esp_timer_get_time() + OCIOSO_S * 1000000LL;
    }

    board_deep_sleep(0);  // só os botões acordam
}
