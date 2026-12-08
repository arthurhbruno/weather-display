// Placa Zectrix Note4C: energia, LED, botões, bateria e sono profundo.
// Pinagem: PLANO.md §0.1, conferida no config.h do firmware de referência.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "driver/gpio.h"

#define BOARD_PIN_POWER_HOLD GPIO_NUM_17  // 1 = mantém a placa ligada na bateria
#define BOARD_PIN_LED        GPIO_NUM_3   // LED verde, ativo em 0
#define BOARD_PIN_BTN_BOOT   GPIO_NUM_0   // ativo em 0; acorda do sono profundo
#define BOARD_PIN_BTN_UP     GPIO_NUM_39  // ativo em 0; NÃO acorda (não é pino RTC)
#define BOARD_PIN_BTN_DOWN   GPIO_NUM_18  // ativo em 0; também é a tecla de ligar; acorda
#define BOARD_PIN_CHRG_L     GPIO_NUM_2   // 0 = carregando
#define BOARD_PIN_STDBY_H    GPIO_NUM_1   // 1 = carga completa
#define BOARD_PIN_VBAT_ADC   GPIO_NUM_4   // ADC1 canal 3, divisor 1:2

typedef enum {
    BOARD_BTN_NONE = -1,
    BOARD_BTN_BOOT = 0,
    BOARD_BTN_UP,
    BOARD_BTN_DOWN,
    BOARD_BTN_COUNT,
} board_btn_t;

typedef struct {
    int mv;         // tensão da bateria em mV
    int percent;    // 0..100 (curva do firmware de referência)
    bool charging;  // CHRG_L em 0
    bool full;      // STDBY_H em 1
} board_battery_t;

// Chamar logo no início do app_main: liga o power hold antes de qualquer outra coisa.
void board_init(void);

// Solta o power hold. Na bateria, a placa desliga; na USB, continua ligada.
void board_power_off(void);

void board_led(bool on);
void board_led_blink(int times, int ms);

bool board_btn_is_down(board_btn_t b);
const char *board_btn_name(board_btn_t b);

// Espera um aperto (borda de descida, com debounce) por até timeout_ms.
// Devolve o botão e, em *held_ms, quanto tempo ele ficou apertado.
board_btn_t board_btn_wait(uint32_t timeout_ms, uint32_t *held_ms);

bool board_battery_read(board_battery_t *out);

// Sono profundo: acorda pelo timer ou por BOOT/DOWN (ext1). Não retorna.
void board_deep_sleep(uint32_t seconds) __attribute__((noreturn));
