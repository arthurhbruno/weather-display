// Horários das atualizações (PLANO.md §1 e §6), no fuso de Brasília.
#pragma once

#include <stdbool.h>
#include <time.h>

void agenda_init(void);  // fuso horário

// O relógio já foi acertado (SNTP) alguma vez?
bool agenda_hora_valida(time_t agora);

// Próxima atualização programada depois de "agora" (pelo menos 1 min depois).
// Com a hora desconhecida, agora + 6 h.
time_t agenda_proxima(time_t agora);

// Último horário de acordar programado até "agora" (0 se a hora é desconhecida).
time_t agenda_ultima(time_t agora);

// As telas geradas em "gerado" são as que o servidor devia ter publicado para o
// horário de acordar "horario" (geração 15 min antes, com 10 min de folga)?
bool agenda_gerado_serve(time_t gerado, time_t horario);

// "2026-12-08T10:13:44+00:00" → segundos desde 1970 (UTC). 0 se não entender.
time_t agenda_iso_para_epoch(const char *iso);
