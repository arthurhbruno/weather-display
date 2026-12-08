// Fase 2 (PLANO.md §10): teste do hardware básico da Note4C.
//
// - Liga o power hold logo no início.
// - Pisca o LED 2x a cada boot.
// - Mostra no log: motivo do reset/wake, número do ciclo, bateria e carga.
// - Só no boot normal (não ao acordar): desenha o padrão de teste nas 4 cores.
// - Por 30 s, registra os botões (cada aperto pisca o LED 1x).
//   BOOT segurado por 3 s: solta o power hold (na bateria, a placa desliga).
// - Dorme 60 s (acorda pelo timer ou por BOOT/DOWN) e repete.

#include <string.h>

#include "board.h"
#include "epd_ssd2683.h"
#include "esp_bit_defs.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "note4c";

#define JANELA_BOTOES_S 30
#define SONO_S          60
#define SEGURAR_DESLIGA 3000

static RTC_DATA_ATTR uint32_t s_ciclo;  // sobrevive ao sono profundo
static uint8_t s_img[EPD_BUFFER_SIZE];

static void retangulo(int x0, int y0, int x1, int y1, uint8_t cor)  // x1 e y1 exclusivos
{
    for (int y = y0; y < y1; y++) {
        uint8_t *linha = s_img + y * EPD_ROW_BYTES;
        for (int x = x0; x < x1; x++) {
            const int shift = 6 - 2 * (x & 3);
            linha[x >> 2] = (uint8_t)((linha[x >> 2] & ~(3 << shift)) | (cor << shift));
        }
    }
}

// Faixas verticais preto | branco | amarelo | vermelho na parte de cima.
// Embaixo, marcadores para conferir a orientação: quadrado preto à esquerda,
// amarelo com borda preta no meio e vermelho à direita.
static void desenhar_padrao(void)
{
    memset(s_img, EPD_SOLID(EPD_WHITE), sizeof(s_img));
    const uint8_t faixas[4] = {EPD_BLACK, EPD_WHITE, EPD_YELLOW, EPD_RED};
    for (int i = 0; i < 4; i++) {
        retangulo(i * 100, 0, (i + 1) * 100, 180, faixas[i]);
    }
    retangulo(0, 180, 400, 182, EPD_BLACK);
    retangulo(10, 200, 80, 280, EPD_BLACK);
    retangulo(163, 198, 237, 282, EPD_BLACK);
    retangulo(165, 200, 235, 280, EPD_YELLOW);
    retangulo(320, 200, 390, 280, EPD_RED);
}

static const char *motivo_reset(esp_reset_reason_t r)
{
    switch (r) {
    case ESP_RST_POWERON: return "ligado";
    case ESP_RST_EXT: return "reset externo";
    case ESP_RST_SW: return "reset por software";
    case ESP_RST_PANIC: return "PANIC";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    case ESP_RST_DEEPSLEEP: return "acordou do sono profundo";
    case ESP_RST_BROWNOUT: return "BROWNOUT (bateria fraca?)";
    case ESP_RST_USB: return "reset pela USB";
    default: return "outro";
    }
}

static void log_bateria(void)
{
    board_battery_t b;
    if (board_battery_read(&b)) {
        ESP_LOGI(TAG, "bateria: %d mV, %d%% | carregando=%d completa=%d", b.mv, b.percent,
                 b.charging, b.full);
    } else {
        ESP_LOGW(TAG, "bateria: leitura falhou | carregando=%d completa=%d", b.charging, b.full);
    }
}

void app_main(void)
{
    board_init();  // power hold primeiro
    s_ciclo++;

    const uint32_t causas = esp_sleep_get_wakeup_causes();
    const bool acordou = causas & (BIT(ESP_SLEEP_WAKEUP_TIMER) | BIT(ESP_SLEEP_WAKEUP_EXT1));
    if (acordou) {
        // A USB some no sono profundo; dá tempo ao PC de reabrir a porta
        // antes de escrever o motivo do despertar.
        vTaskDelay(pdMS_TO_TICKS(1500));
    }
    ESP_LOGI(TAG, "ciclo %lu | reset: %s", (unsigned long)s_ciclo, motivo_reset(esp_reset_reason()));
    if (causas & BIT(ESP_SLEEP_WAKEUP_TIMER)) {
        ESP_LOGI(TAG, "acordou pelo timer");
    }
    if (causas & BIT(ESP_SLEEP_WAKEUP_EXT1)) {
        const uint64_t pinos = esp_sleep_get_ext1_wakeup_status();
        ESP_LOGI(TAG, "acordou pelo botão %s",
                 (pinos & (1ULL << BOARD_PIN_BTN_BOOT)) ? "BOOT"
                 : (pinos & (1ULL << BOARD_PIN_BTN_DOWN)) ? "DOWN" : "?");
    }

    board_led_blink(2, 150);
    log_bateria();

    if (!acordou) {
        ESP_ERROR_CHECK(epd_init());
        desenhar_padrao();
        ESP_LOGI(TAG, "desenhando o padrão de teste (~20 s)");
        epd_show(s_img, sizeof(s_img));
    }

    ESP_LOGI(TAG, "aperte os botões nos próximos %d s (BOOT por 3 s = desligar)", JANELA_BOTOES_S);
    const int64_t fim = esp_timer_get_time() + JANELA_BOTOES_S * 1000000LL;
    while (esp_timer_get_time() < fim) {
        uint32_t ms = 0;
        const board_btn_t b = board_btn_wait(500, &ms);
        if (b == BOARD_BTN_NONE) {
            continue;
        }
        ESP_LOGI(TAG, "botão %s (%lu ms)", board_btn_name(b), (unsigned long)ms);
        board_led_blink(1, 200);
        if (b == BOARD_BTN_BOOT && ms >= SEGURAR_DESLIGA) {
            board_power_off();
            vTaskDelay(pdMS_TO_TICKS(3000));
            ESP_LOGW(TAG, "ainda ligado: está na USB. Seguindo o teste.");
            break;
        }
    }

    log_bateria();
    board_deep_sleep(SONO_S);
}
