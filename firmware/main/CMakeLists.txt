idf_component_register(
    SRCS "app_main.c"
    PRIV_REQUIRES board epd_ssd2683 esp_hw_support esp_system esp_timer
)
