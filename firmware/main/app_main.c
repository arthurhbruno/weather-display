// Fase 3 (PLANO.md §10): as 3 telas reais embutidas no firmware.
//
// - Ao ligar, mostra a tela 1.
// - Down: próxima tela (1 → 2 → 3 → 1). Up: anterior. BOOT: volta para a tela 1.
//   Cada aperto pisca o LED 1x; a tela só é redesenhada quando a página muda.
// - Depois de 2 min sem apertos, dorme sem timer. BOOT ou Down acordam
//   (Up não consegue acordar, PLANO.md §5) e o aperto já conta como navegação.

#include "board.h"
#include "epd_ssd2683.h"
#include "esp_bit_defs.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "esp_timer.h"

static const char *TAG = "note4c";

#define OCIOSO_S 120
#define N_TELAS  3

extern const uint8_t tela1_start[] asm("_binary_tela1_bin_start");
extern const uint8_t tela1_end[] asm("_binary_tela1_bin_end");
extern const uint8_t tela2_start[] asm("_binary_tela2_bin_start");
extern const uint8_t tela2_end[] asm("_binary_tela2_bin_end");
extern const uint8_t tela3_start[] asm("_binary_tela3_bin_start");
extern const uint8_t tela3_end[] asm("_binary_tela3_bin_end");

static const struct {
    const uint8_t *ini, *fim;
} s_telas[N_TELAS] = {
    {tela1_start, tela1_end},
    {tela2_start, tela2_end},
    {tela3_start, tela3_end},
};

// Sobrevivem ao sono profundo
static RTC_DATA_ATTR int s_pagina;      // página pedida (0 = tela 1)
static RTC_DATA_ATTR int s_na_tela = -1; // página que está desenhada (-1 = nenhuma)

static int navegar(int pagina, board_btn_t b)
{
    switch (b) {
    case BOARD_BTN_DOWN: return (pagina + 1) % N_TELAS;
    case BOARD_BTN_UP: return (pagina + N_TELAS - 1) % N_TELAS;
    case BOARD_BTN_BOOT: return 0;
    default: return pagina;
    }
}

static void desenhar(int pagina)
{
    if (pagina == s_na_tela) {
        return;
    }
    const size_t len = (size_t)(s_telas[pagina].fim - s_telas[pagina].ini);
    ESP_LOGI(TAG, "desenhando a tela %d", pagina + 1);
    if (epd_show(s_telas[pagina].ini, len) == ESP_OK) {
        s_na_tela = pagina;
    }
}

void app_main(void)
{
    board_init();  // power hold primeiro
    ESP_ERROR_CHECK(epd_init());

    const uint32_t causas = esp_sleep_get_wakeup_causes();
    if (causas & BIT(ESP_SLEEP_WAKEUP_EXT1)) {
        const uint64_t pinos = esp_sleep_get_ext1_wakeup_status();
        const board_btn_t b = (pinos & (1ULL << BOARD_PIN_BTN_BOOT)) ? BOARD_BTN_BOOT : BOARD_BTN_DOWN;
        s_pagina = navegar(s_pagina, b);
        ESP_LOGI(TAG, "acordou pelo botão %s", board_btn_name(b));
    } else {
        s_pagina = 0;  // ligou agora
        s_na_tela = -1;
    }
    board_led_blink(1, 200);
    desenhar(s_pagina);

    ESP_LOGI(TAG, "Down = próxima, Up = anterior, BOOT = tela 1 (dorme após %d s parado)", OCIOSO_S);
    int64_t limite = esp_timer_get_time() + OCIOSO_S * 1000000LL;
    while (esp_timer_get_time() < limite) {
        const board_btn_t b = board_btn_wait(500, NULL);
        if (b == BOARD_BTN_NONE) {
            continue;
        }
        board_led_blink(1, 200);
        s_pagina = navegar(s_pagina, b);
        ESP_LOGI(TAG, "botão %s → tela %d", board_btn_name(b), s_pagina + 1);
        desenhar(s_pagina);
        limite = esp_timer_get_time() + OCIOSO_S * 1000000LL;
    }

    board_deep_sleep(0);  // só os botões acordam
}
