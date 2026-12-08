#include "net.h"

#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "esp_crt_bundle.h"
#include "esp_event.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "nvs.h"

static const char *TAG = "net";

#define BIT_IP    BIT0
#define BIT_FALHA BIT1
#define MAX_TENTATIVAS 5
#define MAX_REDES 10

static EventGroupHandle_t s_ev;
static bool s_iniciado;
static volatile bool s_ativo;  // false durante o desligamento: não reconecta
static int s_tentativas;

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        if (!s_ativo) {
            return;
        }
        const wifi_event_sta_disconnected_t *d = data;
        ESP_LOGW(TAG, "sem conexão (motivo %d), tentativa %d de %d", d->reason, s_tentativas + 1,
                 MAX_TENTATIVAS);
        if (++s_tentativas < MAX_TENTATIVAS) {
            esp_wifi_connect();
        } else {
            xEventGroupSetBits(s_ev, BIT_FALHA);
        }
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        const ip_event_got_ip_t *e = data;
        ESP_LOGI(TAG, "IP " IPSTR, IP2STR(&e->ip_info.ip));
        xEventGroupSetBits(s_ev, BIT_IP);
    }
}

// Primeira rede completa (ssid + senha) guardada na NVS.
static bool ler_rede(wifi_config_t *cfg)
{
    nvs_handle_t h;
    if (nvs_open("wifi", NVS_READONLY, &h) != ESP_OK) {
        return false;
    }
    bool achou = false;
    for (int i = 0; i < MAX_REDES && !achou; i++) {
        char k_ssid[12], k_senha[12];
        if (i == 0) {
            strcpy(k_ssid, "ssid");
            strcpy(k_senha, "password");
        } else {
            snprintf(k_ssid, sizeof(k_ssid), "ssid%d", i);
            snprintf(k_senha, sizeof(k_senha), "password%d", i);
        }
        size_t n1 = sizeof(cfg->sta.ssid), n2 = sizeof(cfg->sta.password);
        achou = nvs_get_str(h, k_ssid, (char *)cfg->sta.ssid, &n1) == ESP_OK &&
                nvs_get_str(h, k_senha, (char *)cfg->sta.password, &n2) == ESP_OK &&
                cfg->sta.ssid[0] != '\0';
    }
    nvs_close(h);
    return achou;
}

static esp_err_t iniciar(void)
{
    if (s_iniciado) {
        return ESP_OK;
    }
    s_ev = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));  // não grava na flash
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    s_iniciado = true;
    return ESP_OK;
}

esp_err_t net_wifi_connect(uint32_t timeout_ms)
{
    wifi_config_t cfg = {0};
    if (!ler_rede(&cfg)) {
        ESP_LOGE(TAG, "nenhuma rede Wi-Fi guardada na NVS");
        return ESP_ERR_NOT_FOUND;
    }
    iniciar();
    cfg.sta.threshold.authmode = WIFI_AUTH_OPEN;
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &cfg));
    ESP_LOGI(TAG, "conectando em \"%s\"", (const char *)cfg.sta.ssid);

    xEventGroupClearBits(s_ev, BIT_IP | BIT_FALHA);
    s_tentativas = 0;
    s_ativo = true;
    ESP_ERROR_CHECK(esp_wifi_start());
    const EventBits_t b = xEventGroupWaitBits(s_ev, BIT_IP | BIT_FALHA, pdFALSE, pdFALSE,
                                              pdMS_TO_TICKS(timeout_ms));
    if (b & BIT_IP) {
        return ESP_OK;
    }
    ESP_LOGE(TAG, "não conectou (%s)", (b & BIT_FALHA) ? "falhou" : "tempo esgotado");
    return ESP_FAIL;
}

esp_err_t net_sync_time(uint32_t timeout_ms)
{
    esp_sntp_config_t cfg = ESP_NETIF_SNTP_DEFAULT_CONFIG("pool.ntp.org");
    esp_err_t err = esp_netif_sntp_init(&cfg);
    if (err == ESP_OK) {
        err = esp_netif_sntp_sync_wait(pdMS_TO_TICKS(timeout_ms));
        esp_netif_sntp_deinit();
    }
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "SNTP: %s", esp_err_to_name(err));
    }
    return err;
}

void net_wifi_disconnect(void)
{
    if (!s_iniciado) {
        return;
    }
    s_ativo = false;
    esp_wifi_disconnect();
    esp_wifi_stop();
}

esp_err_t net_http_get(const char *url, net_sink_t sink, void *ctx, size_t *total)
{
    *total = 0;
    esp_http_client_config_t cfg = {
        .url = url,
        .crt_bundle_attach = esp_crt_bundle_attach,
        .timeout_ms = 15000,
        .buffer_size = 2048,
    };
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (c == NULL) {
        return ESP_FAIL;
    }
    esp_err_t err = esp_http_client_open(c, 0);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "%s: não abriu (%s)", url, esp_err_to_name(err));
        goto fim;
    }
    esp_http_client_fetch_headers(c);
    const int status = esp_http_client_get_status_code(c);
    if (status != 200) {
        ESP_LOGE(TAG, "%s: HTTP %d", url, status);
        err = ESP_FAIL;
        goto fim;
    }
    static uint8_t buf[2048];
    for (;;) {
        const int n = esp_http_client_read(c, (char *)buf, sizeof(buf));
        if (n < 0) {
            ESP_LOGE(TAG, "%s: erro de leitura", url);
            err = ESP_FAIL;
            break;
        }
        if (n == 0) {
            if (!esp_http_client_is_complete_data_received(c)) {
                ESP_LOGE(TAG, "%s: download incompleto", url);
                err = ESP_FAIL;
            }
            break;
        }
        if ((err = sink(buf, (size_t)n, ctx)) != ESP_OK) {
            break;
        }
        *total += (size_t)n;
    }
fim:
    esp_http_client_close(c);
    esp_http_client_cleanup(c);
    return err;
}
