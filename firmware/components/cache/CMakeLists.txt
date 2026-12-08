idf_component_register(
    SRCS "cache.c"
    INCLUDE_DIRS "include"
    PRIV_REQUIRES esp_partition nvs_flash
)
