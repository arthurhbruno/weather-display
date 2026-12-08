// Sequências de energia, bateria e carga baseadas no firmware de referência
// (LazyYoun/youn-ink-fourcolor-firmware, branch 2bp, MIT):
// boards/zectrix-s3-epaper-4.2/{zectrix-s3-epaper-4.2.cc, board_power_bsp.cc, charge_status.cc}.

#include "board.h"

#include "driver/rtc_io.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "board";

static const gpio_num_t BTN_PINS[BOARD_BTN_COUNT] = {
    [BOARD_BTN_BOOT] = BOARD_PIN_BTN_BOOT,
    [BOARD_BTN_UP] = BOARD_PIN_BTN_UP,
    [BOARD_BTN_DOWN] = BOARD_PIN_BTN_DOWN,
};

static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;

// Saída que continua valendo no sono profundo (os pinos usados são RTC, ≤ 21).
static void set_held(gpio_num_t pin, int level)
{
    gpio_hold_dis(pin);
    gpio_set_level(pin, level);
    gpio_hold_en(pin);
}

static void power_hold_on(void)
{
    gpio_config_t cfg = {
        .pin_bit_mask = 1ULL << BOARD_PIN_POWER_HOLD,
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_hold_dis(BOARD_PIN_POWER_HOLD);
    gpio_set_level(BOARD_PIN_POWER_HOLD, 1);  // nível antes de virar saída: sem pulso em 0
    gpio_config(&cfg);
    set_held(BOARD_PIN_POWER_HOLD, 1);
}

static void wait_power_key_release(void)
{
    // O DOWN também é a tecla de ligar. Como o firmware de referência, espera ela
    // ser solta para o aperto de ligar não contar como clique (limite de 3 s).
    int64_t limite = esp_timer_get_time() + 3000000;
    while (!gpio_get_level(BOARD_PIN_BTN_DOWN) && esp_timer_get_time() < limite) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

static void adc_init(void)
{
    adc_oneshot_unit_init_cfg_t unit = {.unit_id = ADC_UNIT_1};
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit, &s_adc));
    adc_oneshot_chan_cfg_t chan = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12};
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, ADC_CHANNEL_3, &chan));
    adc_cali_curve_fitting_config_t cali = {
        .unit_id = ADC_UNIT_1,
        .chan = ADC_CHANNEL_3,
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_12,
    };
    if (adc_cali_create_scheme_curve_fitting(&cali, &s_cali) != ESP_OK) {
        ESP_LOGW(TAG, "sem calibração do ADC: leitura da bateria desativada");
        s_cali = NULL;
    }
}

void board_init(void)
{
    power_hold_on();

    gpio_config_t led = {.pin_bit_mask = 1ULL << BOARD_PIN_LED, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&led);
    set_held(BOARD_PIN_LED, 1);  // apagado

    gpio_config_t btn = {
        .pin_bit_mask = (1ULL << BOARD_PIN_BTN_BOOT) | (1ULL << BOARD_PIN_BTN_UP) |
                        (1ULL << BOARD_PIN_BTN_DOWN),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    gpio_config(&btn);

    gpio_config_t chg = {
        .pin_bit_mask = (1ULL << BOARD_PIN_CHRG_L) | (1ULL << BOARD_PIN_STDBY_H),
        .mode = GPIO_MODE_INPUT,
    };
    gpio_config(&chg);

    wait_power_key_release();
    adc_init();
}

void board_power_off(void)
{
    ESP_LOGI(TAG, "soltando o power hold");
    set_held(BOARD_PIN_POWER_HOLD, 0);
}

void board_led(bool on)
{
    set_held(BOARD_PIN_LED, on ? 0 : 1);
}

void board_led_blink(int times, int ms)
{
    for (int i = 0; i < times; i++) {
        board_led(true);
        vTaskDelay(pdMS_TO_TICKS(ms));
        board_led(false);
        if (i + 1 < times) {
            vTaskDelay(pdMS_TO_TICKS(ms));
        }
    }
}

bool board_btn_is_down(board_btn_t b)
{
    return b >= 0 && b < BOARD_BTN_COUNT && gpio_get_level(BTN_PINS[b]) == 0;
}

const char *board_btn_name(board_btn_t b)
{
    switch (b) {
    case BOARD_BTN_BOOT: return "BOOT";
    case BOARD_BTN_UP: return "UP";
    case BOARD_BTN_DOWN: return "DOWN";
    default: return "-";
    }
}

board_btn_t board_btn_wait(uint32_t timeout_ms, uint32_t *held_ms)
{
    const int64_t fim = esp_timer_get_time() + (int64_t)timeout_ms * 1000;
    bool antes[BOARD_BTN_COUNT];
    for (int b = 0; b < BOARD_BTN_COUNT; b++) {
        antes[b] = board_btn_is_down(b);  // botão já apertado não conta
    }
    while (esp_timer_get_time() < fim) {
        for (int b = 0; b < BOARD_BTN_COUNT; b++) {
            bool agora = board_btn_is_down(b);
            if (agora && !antes[b]) {
                vTaskDelay(pdMS_TO_TICKS(30));  // debounce
                if (!board_btn_is_down(b)) {
                    continue;
                }
                int64_t t0 = esp_timer_get_time();
                while (board_btn_is_down(b)) {
                    vTaskDelay(pdMS_TO_TICKS(10));
                }
                if (held_ms) {
                    *held_ms = (uint32_t)((esp_timer_get_time() - t0) / 1000) + 30;
                }
                return b;
            }
            antes[b] = agora;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    return BOARD_BTN_NONE;
}

bool board_battery_read(board_battery_t *out)
{
    out->charging = gpio_get_level(BOARD_PIN_CHRG_L) == 0;
    out->full = gpio_get_level(BOARD_PIN_STDBY_H) == 1;
    out->mv = 0;
    out->percent = 0;
    if (!s_cali) {
        return false;
    }
    int soma = 0;
    for (int i = 0; i < 10; i++) {
        int raw = 0, mv = 0;
        if (adc_oneshot_read(s_adc, ADC_CHANNEL_3, &raw) != ESP_OK ||
            adc_cali_raw_to_voltage(s_cali, raw, &mv) != ESP_OK) {
            return false;
        }
        soma += mv * 2;  // divisor resistivo 1:2
    }
    const int v = soma / 10;
    // Curva de descarga do firmware de referência (v em mV)
    int p = (-1 * v * v + 9016 * v - 19189000) / 10000;
    out->mv = v;
    out->percent = p > 100 ? 100 : (p < 0 ? 0 : p);
    return true;
}

void board_deep_sleep(uint32_t seconds)
{
    // Botão ainda apertado acordaria o chip na hora
    int64_t limite = esp_timer_get_time() + 5000000;
    while ((board_btn_is_down(BOARD_BTN_BOOT) || board_btn_is_down(BOARD_BTN_DOWN)) &&
           esp_timer_get_time() < limite) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }

    board_led(false);
    const gpio_num_t wake[] = {BOARD_PIN_BTN_BOOT, BOARD_PIN_BTN_DOWN};
    for (int i = 0; i < 2; i++) {
        rtc_gpio_pullup_en(wake[i]);
        rtc_gpio_pulldown_dis(wake[i]);
    }
    esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);  // mantém os pull-ups
    ESP_ERROR_CHECK(esp_sleep_enable_ext1_wakeup_io(
        (1ULL << BOARD_PIN_BTN_BOOT) | (1ULL << BOARD_PIN_BTN_DOWN), ESP_EXT1_WAKEUP_ANY_LOW));
    if (seconds > 0) {
        esp_sleep_enable_timer_wakeup((uint64_t)seconds * 1000000ULL);
    }
    if (seconds > 0) {
        ESP_LOGI(TAG, "sono profundo por %lu s (ou até BOOT/DOWN)", (unsigned long)seconds);
    } else {
        ESP_LOGI(TAG, "sono profundo até BOOT/DOWN");
    }
    vTaskDelay(pdMS_TO_TICKS(300));  // deixa o log sair pela USB antes de ela sumir
    esp_deep_sleep_start();
}
