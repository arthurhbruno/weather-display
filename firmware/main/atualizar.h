// Uma atualização: Wi-Fi → SNTP → meta.json → telas que mudaram → cache.
#pragma once

#include <stdbool.h>
#include <time.h>

typedef struct {
    bool ok;       // conseguiu ler o meta.json e todas as telas estão no cache
    int mudaram;   // telas novas gravadas no cache
    time_t gerado; // hora em que o servidor gerou as telas (0 se desconhecida)
} atualizacao_t;

atualizacao_t atualizar(void);
