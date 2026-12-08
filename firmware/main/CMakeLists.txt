idf_component_register(
    SRCS "app_main.c"
    PRIV_REQUIRES board cache epd_ssd2683 net esp_hw_support esp_system esp_timer nvs_flash
)
