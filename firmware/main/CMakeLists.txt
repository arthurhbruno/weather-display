idf_component_register(
    SRCS "app_main.c"
    PRIV_REQUIRES board epd_ssd2683 esp_hw_support esp_system esp_timer
    # Fase 3: as 3 telas publicadas no GitHub Pages em 08/12/2026, embutidas no firmware
    EMBED_FILES "telas/tela1.bin" "telas/tela2.bin" "telas/tela3.bin"
)
