#include "agenda.h"

#include <stdio.h>
#include <stdlib.h>

// O servidor gera as telas às 00:05, 06:05, 12:05 e 18:05 (cron em UTC, ver
// .github/workflows/telas.yml). O aparelho acorda 15 min depois, para dar margem
// ao atraso do cron. O horário das 00:20 fica de fora pelo modo noite (23h–5h):
// a tela das 18:05 fica até as 06:20.
static const struct {
    int h, m;
} ACORDAR[] = {{6, 20}, {12, 20}, {18, 20}};
#define ANTECEDENCIA (15 * 60)  // geração no servidor → horário de acordar
#define FOLGA        (10 * 60)

#define N(a) (sizeof(a) / sizeof((a)[0]))
#define SEIS_HORAS (6 * 3600)
#define HORA_VALIDA 1767225600  // 2026-01-01 UTC

void agenda_init(void)
{
    setenv("TZ", "<-03>3", 1);  // Brasília, sem horário de verão desde 2019
    tzset();
}

bool agenda_hora_valida(time_t agora)
{
    return agora >= HORA_VALIDA;
}

static time_t no_dia(time_t agora, int dias, int h, int m)
{
    struct tm t;
    localtime_r(&agora, &t);
    t.tm_mday += dias;
    t.tm_hour = h;
    t.tm_min = m;
    t.tm_sec = 0;
    t.tm_isdst = 0;
    return mktime(&t);
}

time_t agenda_proxima(time_t agora)
{
    if (!agenda_hora_valida(agora)) {
        return agora + SEIS_HORAS;
    }
    for (int dia = 0; dia <= 1; dia++) {
        for (size_t i = 0; i < N(ACORDAR); i++) {
            const time_t t = no_dia(agora, dia, ACORDAR[i].h, ACORDAR[i].m);
            if (t > agora + 60) {
                return t;
            }
        }
    }
    return agora + SEIS_HORAS;  // não chega aqui
}

time_t agenda_ultima(time_t agora)
{
    if (!agenda_hora_valida(agora)) {
        return 0;
    }
    for (int dia = 0; dia >= -1; dia--) {
        for (int i = (int)N(ACORDAR) - 1; i >= 0; i--) {
            const time_t t = no_dia(agora, dia, ACORDAR[i].h, ACORDAR[i].m);
            if (t <= agora) {
                return t;
            }
        }
    }
    return 0;
}

bool agenda_gerado_serve(time_t gerado, time_t horario)
{
    return horario == 0 || gerado >= horario - ANTECEDENCIA - FOLGA;
}

// Dias desde 1970-01-01 (algoritmo "days from civil", calendário gregoriano)
static long dias_desde_1970(int a, int m, int d)
{
    a -= m <= 2;
    const long era = (a >= 0 ? a : a - 399) / 400;
    const long aa = a - era * 400;
    const long dda = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    const long dde = aa * 365 + aa / 4 - aa / 100 + dda;
    return era * 146097 + dde - 719468;
}

time_t agenda_iso_para_epoch(const char *iso)
{
    int a, mes, d, h, min, s, fh = 0, fm = 0;
    char sinal = '+';
    const int n = sscanf(iso, "%d-%d-%dT%d:%d:%d%c%d:%d", &a, &mes, &d, &h, &min, &s, &sinal, &fh,
                         &fm);
    if (n < 6 || mes < 1 || mes > 12) {
        return 0;
    }
    time_t t = (time_t)dias_desde_1970(a, mes, d) * 86400 + h * 3600 + min * 60 + s;
    if (n == 9) {  // desconta o fuso do texto
        const int fuso = fh * 3600 + fm * 60;
        t += sinal == '-' ? fuso : -fuso;
    }
    return t;
}
