// Wi-Fi (station) e download por HTTPS.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

// Conecta na rede guardada na NVS (namespace "wifi", chaves "ssid"/"password",
// "ssid1"/"password1"..., o mesmo formato do firmware de referência e do futuro
// portal). Precisa de nvs_flash_init() antes. Espera o IP até timeout_ms.
esp_err_t net_wifi_connect(uint32_t timeout_ms);

// Acerta o relógio do sistema por SNTP (precisa da conexão). O relógio continua
// contando durante o deep sleep.
esp_err_t net_sync_time(uint32_t timeout_ms);

// Desliga o rádio. Pode ser chamada mesmo se a conexão falhou.
void net_wifi_disconnect(void);

// Recebe os dados do download em pedaços. Retornar erro interrompe o download.
typedef esp_err_t (*net_sink_t)(const uint8_t *data, size_t len, void *ctx);

// GET por HTTPS (certificados do bundle do ESP-IDF). Só aceita status 200.
// Em *total, o número de bytes recebidos.
esp_err_t net_http_get(const char *url, net_sink_t sink, void *ctx, size_t *total);
