// Driver mínimo do SSD2683 (4 cores) para a Note4C.
//
// Pinos e sequência de comandos (reset, 0xE9, 0x10, 0x04, 0x12, 0x02, 0x07)
// baseados no firmware de referência LazyYoun/youn-ink-fourcolor-firmware,
// branch 2bp, boards/zectrix-s3-epaper-4.2/custom_lcd_display.cc.
// Copyright (c) 2025 Shenzhen Xinzhi Future Technology Co., Ltd. e
// Project Contributors, licença MIT (ver LICENSE.referencia nesta pasta).

#include "epd_ssd2683.h"

#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define PIN_PWR  GPIO_NUM_6   // alimentação do painel, 1 = ligado
#define PIN_BUSY GPIO_NUM_8   // 0 = ocupado
#define PIN_RST  GPIO_NUM_9
#define PIN_DC   GPIO_NUM_10  // 0 = comando, 1 = dado
#define PIN_CS   GPIO_NUM_11
#define PIN_SCK  GPIO_NUM_12
#define PIN_MOSI GPIO_NUM_13

#define SPI_HOST_EPD SPI3_HOST
#define CHUNK        4000      // bytes por transação SPI (30.000 = 7,5 blocos)
#define BUSY_MAX_MS  60000

static const char *TAG = "epd";
static spi_device_handle_t s_spi;

static void pwr(int on)
{
    gpio_hold_dis(PIN_PWR);
    gpio_set_level(PIN_PWR, on);
    gpio_hold_en(PIN_PWR);  // mantém desligado durante o sono profundo
}

static esp_err_t wait_busy(const char *etapa)
{
    const int64_t t0 = esp_timer_get_time();
    while (gpio_get_level(PIN_BUSY) == 0) {
        if (esp_timer_get_time() - t0 > (int64_t)BUSY_MAX_MS * 1000) {
            ESP_LOGE(TAG, "%s: BUSY travado por mais de %d s", etapa, BUSY_MAX_MS / 1000);
            return ESP_ERR_TIMEOUT;
        }
        vTaskDelay(pdMS_TO_TICKS(20));
    }
    const int ms = (int)((esp_timer_get_time() - t0) / 1000);
    if (ms > 100) {
        ESP_LOGI(TAG, "%s: %d ms", etapa, ms);
    }
    return ESP_OK;
}

static void spi_write(const uint8_t *data, size_t len)
{
    spi_transaction_t t = {.length = len * 8, .tx_buffer = data};
    ESP_ERROR_CHECK(spi_device_polling_transmit(s_spi, &t));
}

static void cmd(uint8_t c)
{
    gpio_set_level(PIN_DC, 0);
    gpio_set_level(PIN_CS, 0);
    spi_write(&c, 1);
    gpio_set_level(PIN_CS, 1);
}

static void data(const uint8_t *d, size_t len)
{
    gpio_set_level(PIN_DC, 1);
    gpio_set_level(PIN_CS, 0);
    while (len > 0) {
        size_t n = len > CHUNK ? CHUNK : len;
        spi_write(d, n);
        d += n;
        len -= n;
    }
    gpio_set_level(PIN_CS, 1);
}

static void data1(uint8_t d)
{
    data(&d, 1);
}

esp_err_t epd_init(void)
{
    gpio_config_t out = {
        .pin_bit_mask = (1ULL << PIN_PWR) | (1ULL << PIN_RST) | (1ULL << PIN_DC) | (1ULL << PIN_CS),
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_hold_dis(PIN_PWR);
    ESP_ERROR_CHECK(gpio_config(&out));
    gpio_config_t in = {
        .pin_bit_mask = 1ULL << PIN_BUSY,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&in));
    gpio_set_level(PIN_CS, 1);
    gpio_set_level(PIN_RST, 1);
    pwr(0);

    spi_bus_config_t bus = {
        .mosi_io_num = PIN_MOSI,
        .miso_io_num = -1,
        .sclk_io_num = PIN_SCK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = CHUNK,
    };
    ESP_ERROR_CHECK(spi_bus_initialize(SPI_HOST_EPD, &bus, SPI_DMA_CH_AUTO));
    spi_device_interface_config_t dev = {
        .clock_speed_hz = 40 * 1000 * 1000,
        .mode = 0,
        .spics_io_num = -1,  // CS controlado à mão, como no firmware de referência
        .queue_size = 1,
    };
    return spi_bus_add_device(SPI_HOST_EPD, &dev, &s_spi);
}

esp_err_t epd_show(const uint8_t *buf, size_t len)
{
    if (len != EPD_BUFFER_SIZE) {
        ESP_LOGE(TAG, "imagem com %u bytes, esperado %d", (unsigned)len, EPD_BUFFER_SIZE);
        return ESP_ERR_INVALID_SIZE;
    }
    const int64_t t0 = esp_timer_get_time();
    esp_err_t err;

    // Liga e reinicia o painel
    pwr(1);
    vTaskDelay(pdMS_TO_TICKS(10));
    gpio_set_level(PIN_RST, 1);
    vTaskDelay(pdMS_TO_TICKS(10));
    gpio_set_level(PIN_RST, 0);
    vTaskDelay(pdMS_TO_TICKS(20));
    gpio_set_level(PIN_RST, 1);
    vTaskDelay(pdMS_TO_TICKS(10));
    if ((err = wait_busy("reset")) != ESP_OK) goto fim;

    cmd(0xE9);  // inicialização usada pelo firmware de referência para o 4 cores
    data1(0x01);

    cmd(0x10);  // DTM1: imagem 2 bpp
    if ((err = wait_busy("DTM1")) != ESP_OK) goto fim;
    data(buf, len);

    cmd(0x04);  // liga o conversor de alta tensão
    if ((err = wait_busy("power on")) != ESP_OK) goto fim;
    vTaskDelay(pdMS_TO_TICKS(10));

    cmd(0x12);  // atualiza a tela
    data1(0x00);
    vTaskDelay(pdMS_TO_TICKS(10));
    if ((err = wait_busy("refresh")) != ESP_OK) goto fim;

    cmd(0x02);  // desliga o conversor
    data1(0x00);
    if ((err = wait_busy("power off")) != ESP_OK) goto fim;
    vTaskDelay(pdMS_TO_TICKS(20));

    cmd(0x07);  // sono profundo do controlador
    data1(0xA5);

fim:
    pwr(0);
    ESP_LOGI(TAG, "tela %s em %d ms", err == ESP_OK ? "atualizada" : "com erro",
             (int)((esp_timer_get_time() - t0) / 1000));
    return err;
}
