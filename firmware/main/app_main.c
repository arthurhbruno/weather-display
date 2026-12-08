// Fase 5 (PLANO.md §10): navegação, sono e atualização automática.
//
// Acorda por:
//  - timer: atualiza nos horários da agenda (06:20, 12:20, 18:20) ou nas novas
//    tentativas, e volta para a tela 1 depois de 5 min sem uso;
//  - BOOT ou Down: navega a partir do cache, sem Wi-Fi (Up não acorda, §5).
// Acordado, os botões funcionam por 30 s depois do último aperto:
//  Down = próxima, Up = anterior, BOOT = tela 1, BOOT 2 s = atualizar agora.
// Apertos durante o desenho não se perdem: no fim, desenha a última página pedida.
// Telas mais velhas do que deviam (sem internet, servidor parado) ganham uma
// moldura vermelha.

#include <string.h>
#include <time.h>

#include "agenda.h"
#include "atualizar.h"
#include "board.h"
#include "cache.h"
#include "epd_ssd2683.h"
#include "esp_bit_defs.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"

static const char *TAG = "note4c";

#define JANELA_S         30          // acordado depois do último aperto
#define VOLTA_TELA1_S    (5 * 60)    // volta para a tela 1 depois disso sem uso
#define SEGURAR_ATUALIZA 2000        // ms com BOOT apertado para atualizar
#define ESPERA_DESENHO_US 1000000    // espera depois do último aperto antes de desenhar
#define BATERIA_MIN_MV   3450        // abaixo disso (fora do carregador) não liga o Wi-Fi
#define MAX_ATRASOS      4           // novas tentativas se o servidor atrasar
#define ATRASO_S         (15 * 60)
#define JANELA_TENTATIVAS_S (75 * 60) // depois disso sem telas novas: desatualizado

// Estado que sobrevive ao deep sleep
static RTC_DATA_ATTR int s_pagina;              // página pedida (0 = tela 1)
static RTC_DATA_ATTR int s_na_tela = -1;        // página desenhada (-1 = nenhuma)
static RTC_DATA_ATTR bool s_moldura_na_tela;    // a moldura vermelha está desenhada?
static RTC_DATA_ATTR time_t s_proxima;          // próxima atualização (0 = agora)
static RTC_DATA_ATTR int s_falhas;              // falhas seguidas de rede
static RTC_DATA_ATTR int s_atrasos;             // tentativas extras por atraso do servidor

static uint8_t s_img[EPD_BUFFER_SIZE];

// ---------------------------------------------------------------- relógio

static void log_hora(const char *texto, time_t t)
{
    if (!agenda_hora_valida(t)) {
        ESP_LOGI(TAG, "%s: daqui a %lld s (hora ainda desconhecida)", texto,
                 (long long)(t - time(NULL)));
        return;
    }
    struct tm tm;
    char buf[24];
    localtime_r(&t, &tm);
    strftime(buf, sizeof(buf), "%d/%m %H:%M", &tm);
    ESP_LOGI(TAG, "%s: %s", texto, buf);
}

static bool desatualizado(void)
{
    const time_t agora = time(NULL);
    const time_t gerado = (time_t)cache_gerado();
    if (!agenda_hora_valida(agora) || gerado == 0) {
        return false;
    }
    return !agenda_gerado_serve(gerado, agenda_ultima(agora - JANELA_TENTATIVAS_S));
}

// ---------------------------------------------------------------- desenho
// Numa tarefa separada, para os botões continuarem funcionando durante os ~16 s.

static TaskHandle_t s_tarefa;
static volatile uint32_t s_pedidos, s_atendidos;

static void moldura_vermelha(void)
{
    // 4 px = 1 byte; 0xFF = 4 pixels vermelhos
    for (int y = 0; y < EPD_HEIGHT; y++) {
        uint8_t *linha = s_img + y * EPD_ROW_BYTES;
        if (y < 4 || y >= EPD_HEIGHT - 4) {
            memset(linha, 0xFF, EPD_ROW_BYTES);
        } else {
            linha[0] = linha[EPD_ROW_BYTES - 1] = 0xFF;
        }
    }
}

static void tarefa_tela(void *arg)
{
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        const uint32_t pedido = s_pedidos;
        for (;;) {
            const int pagina = s_pagina;
            const bool moldura = desatualizado();
            if (pagina == s_na_tela && moldura == s_moldura_na_tela) {
                break;
            }
            if (cache_ler(pagina, s_img, sizeof(s_img)) != ESP_OK) {
                ESP_LOGW(TAG, "tela %d não está no cache", pagina + 1);
                break;
            }
            if (moldura) {
                moldura_vermelha();
            }
            ESP_LOGI(TAG, "desenhando a tela %d%s", pagina + 1, moldura ? " (desatualizada)" : "");
            if (epd_show(s_img, sizeof(s_img)) != ESP_OK) {
                s_na_tela = -1;
                break;
            }
            s_na_tela = pagina;
            s_moldura_na_tela = moldura;
        }
        s_atendidos = pedido;
    }
}

static void pedir_desenho(void)
{
    s_pedidos++;
    xTaskNotifyGive(s_tarefa);
}

static void esperar_desenho(void)
{
    while (s_atendidos != s_pedidos) {
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

// ---------------------------------------------------------------- atualização

static void programar(const atualizacao_t *r)
{
    const time_t agora = time(NULL);
    if (!r->ok) {
        s_falhas++;
        if (s_falhas == 1) {
            s_proxima = agora + 5 * 60;
        } else if (s_falhas == 2) {
            s_proxima = agora + 15 * 60;
        } else {
            s_falhas = 0;  // no próximo horário, recomeça 5 min → 15 min
            s_proxima = agenda_proxima(agora);
        }
    } else {
        s_falhas = 0;
        if (!agenda_gerado_serve(r->gerado, agenda_ultima(agora)) && s_atrasos < MAX_ATRASOS) {
            s_atrasos++;
            ESP_LOGW(TAG, "o servidor ainda não gerou as telas deste horário (tentativa extra %d de %d)",
                     s_atrasos, MAX_ATRASOS);
            s_proxima = agora + ATRASO_S;
        } else {
            s_atrasos = 0;
            s_proxima = agenda_proxima(agora);
        }
    }
    log_hora("próxima atualização", s_proxima);
}

static void ciclo_atualizacao(bool manual)
{
    board_battery_t b;
    if (board_battery_read(&b) && !b.charging && b.mv < BATERIA_MIN_MV) {
        ESP_LOGW(TAG, "bateria fraca (%d mV): sem Wi-Fi até recarregar", b.mv);
        s_proxima = agenda_proxima(time(NULL));
        return;
    }
    if (manual) {
        board_led(true);  // aceso enquanto atualiza
    }
    const atualizacao_t r = atualizar();
    if (manual) {
        board_led(false);
    }
    if (r.mudaram > 0) {
        s_na_tela = -1;  // redesenha mesmo se a página não mudou
    }
    programar(&r);
}

// ---------------------------------------------------------------- botões e sono

static int navegar(int pagina, board_btn_t b)
{
    switch (b) {
    case BOARD_BTN_DOWN: return (pagina + 1) % CACHE_TELAS;
    case BOARD_BTN_UP: return (pagina + CACHE_TELAS - 1) % CACHE_TELAS;
    case BOARD_BTN_BOOT: return 0;
    default: return pagina;
    }
}

// desenhar_em: quando começar o desenho da página pedida (0 = nada pendente).
// O desenho só começa ESPERA_DESENHO_US depois do último aperto, para que apertos
// rápidos (Down, Down) levem direto à página final sem desenhar as do meio.
static void janela_de_botoes(int64_t desenhar_em)
{
    int64_t agora = esp_timer_get_time();
    int64_t limite = agora + JANELA_S * 1000000LL;
    int64_t apagar_led = 0;
    // Não dorme no meio de um desenho nem com um desenho pendente
    while (agora < limite || s_atendidos != s_pedidos || desenhar_em) {
        uint32_t ms = 0;
        const board_btn_t b = board_btn_wait(50, &ms);
        agora = esp_timer_get_time();
        if (apagar_led && agora >= apagar_led) {
            board_led(false);
            apagar_led = 0;
        }
        if (desenhar_em && agora >= desenhar_em) {
            pedir_desenho();
            desenhar_em = 0;
        }
        if (b == BOARD_BTN_NONE) {
            continue;
        }
        if (b == BOARD_BTN_BOOT && ms >= SEGURAR_ATUALIZA) {
            ESP_LOGI(TAG, "BOOT segurado: atualizando");
            esperar_desenho();  // o desenho lê o cache que a atualização grava
            ciclo_atualizacao(true);
            s_pagina = 0;
            desenhar_em = 1;  // já
        } else {
            board_led(true);  // pisca sem parar de ler os botões
            apagar_led = agora + 150000;
            s_pagina = navegar(s_pagina, b);
            ESP_LOGI(TAG, "botão %s → tela %d", board_btn_name(b), s_pagina + 1);
            desenhar_em = agora + ESPERA_DESENHO_US;
        }
        agora = esp_timer_get_time();
        limite = agora + JANELA_S * 1000000LL;
    }
    board_led(false);
}

static void dormir(void)
{
    const time_t agora = time(NULL);
    int64_t s = s_proxima - agora;
    if (s < 60) {
        s = 60;
    }
    if (s_pagina != 0 && s > VOLTA_TELA1_S) {
        s = VOLTA_TELA1_S;
        ESP_LOGI(TAG, "volta para a tela 1 em %d min", VOLTA_TELA1_S / 60);
    }
    board_deep_sleep((uint32_t)s);
}

void app_main(void)
{
    board_init();  // power hold primeiro
    esp_err_t err = nvs_flash_init();
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "NVS: %s", esp_err_to_name(err));  // não apaga: guarda o Wi-Fi
    }
    agenda_init();
    ESP_ERROR_CHECK(epd_init());
    cache_init();
    xTaskCreate(tarefa_tela, "tela", 4096, NULL, 5, &s_tarefa);

    const uint32_t causas = esp_sleep_get_wakeup_causes();
    const time_t agora = time(NULL);
    bool esperar_botoes = true;
    int64_t desenhar_em = 0;

    if (causas & BIT(ESP_SLEEP_WAKEUP_EXT1)) {
        const uint64_t pinos = esp_sleep_get_ext1_wakeup_status();
        const board_btn_t b = (pinos & (1ULL << BOARD_PIN_BTN_BOOT)) ? BOARD_BTN_BOOT : BOARD_BTN_DOWN;
        s_pagina = navegar(s_pagina, b);
        ESP_LOGI(TAG, "acordou pelo botão %s → tela %d", board_btn_name(b), s_pagina + 1);
        board_led_blink(1, 150);
        desenhar_em = esp_timer_get_time() + ESPERA_DESENHO_US;  // pode vir outro aperto
    } else {
        if (causas & BIT(ESP_SLEEP_WAKEUP_TIMER)) {
            log_hora("acordou pelo timer", agora);
            esperar_botoes = false;  // ninguém apertou nada
        } else {
            ESP_LOGI(TAG, "ligou");
            s_na_tela = -1;
            s_proxima = 0;
            s_falhas = s_atrasos = 0;
            board_led_blink(1, 150);
        }
        s_pagina = 0;  // timer: volta para a tela 1
        if (s_proxima == 0 || agora >= s_proxima - 60) {
            ciclo_atualizacao(false);
        }
        pedir_desenho();
    }

    if (esperar_botoes) {
        janela_de_botoes(desenhar_em);
    }
    esperar_desenho();
    dormir();
}
