# Note4C — Display de Condições do Mar e do Tempo

Firmware para a Zectrix Note4C: display de previsão para as próximas 24 h na **Baía de Guanabara e praias oceânicas de Niterói**, com 3 telas trocadas pelos botões:

1. **Maré + vento** (tela principal)
2. **Ondulação** dentro e fora da baía
3. **Previsão do tempo**

Dados da API gratuita do Open-Meteo. **Sem relógio nem despertador**: a tela e-ink leva mais de 10 s para atualizar, então não serve para mostrar hora.

---

## 0. Hardware (wiki oficial Zectrix)

Fontes: [Quick start NOTE4C](https://wiki.zectrix.com/en/hardware/note4c/quick-start), [Spec NOTE4C](https://wiki.zectrix.com/en/hardware/note4c/spec), [esquema V1.0 (PDF)](https://wiki.zectrix.com/sch_zectrix_note4_developer_kit_v1.0_en.pdf). A placa é a mesma da NOTE4 DevKit monocromática; só mudam a tela e o modo de atualização.

> ⚠️ **Nunca gravar firmware da NOTE4 monocromática na NOTE4C.** Os drivers de tela e as imagens não são intercambiáveis. O demo `itopinion/zectrix-note4-epd-demo` **não** serve para a NOTE4C.

- **SoC**: ESP32-S3 **N16R8**, com 16 MB de flash e 8 MB de PSRAM. Wi-Fi 2.4 GHz + BLE.
- **Tela**: 4,2", 400×300, BWRY (preto/branco/vermelho/amarelo), controlador **SSD2683**, 2 bpp. **Atualização só de tela cheia, normalmente mais de 10 s por imagem.** Piscar e inversão durante a atualização são normais. A Zectrix descreve a tela como feita para conteúdo estático, não para animação nem troca rápida de páginas. Atualização parcial **não é documentada oficialmente**; alguns projetos da comunidade dizem que funciona, mas isso não foi verificado.
- **Bateria**: "2.000+ mAh" (capacidade exata não documentada). Alimentação e dados por USB-C. Cabo só de carga não expõe porta serial.
- **Lógica**: 3,3 V em todos os GPIOs. Não aplicar 5 V.

### 0.1 Pinagem

| Função | GPIO | Obs. |
|---|---|---|
| EPD: power enable | 6 | sequência de power-on não documentada |
| EPD: BUSY / RESET / DC / CS | 8 / 9 / 10 / 11 | |
| EPD: SCK / MOSI | 12 / 13 | |
| Botão BOOT/Confirm | 0 | ativo em baixo, pino de strapping; acorda do deep sleep |
| Botão Up | 39 | ativo em baixo, lateral direita superior |
| Botão Down/Power | 18 | ativo em baixo, lateral direita inferior |
| LED de status (verde) | 3 | |
| Bateria (ADC) | 4 | via divisor resistivo (relação **não documentada**) |
| STDBY_H (carga completa) | 1 | |
| CHRG_L (carregando) | 2 | |
| INT do RTC PCF8563 | 5 | |
| Power hold (trava de energia) | 17 | polaridade e tempo **não documentados** |
| I2C SDA / SCL | 47 / 48 | PCF8563 em 0x51, NFC em 0x55 |
| I2S MCLK / BCLK / LRCK | 14 / 15 / 38 | ES8311 |
| I2S codec DOUT→ESP RX / ESP TX→codec DIN | 16 / 45 | |
| Alimentação do áudio | 42 | |
| Amplificador do alto-falante | 46 | polaridade não documentada |
| NFC: detecção de campo / alimentação | 7 / 21 | uma futura versão internacional pode vir sem NFC |
| USB D− / D+ | 19 / 20 | |
| UART0 TX / RX | 43 / 44 | |

Também há um conector de expansão de 6 pinos (3V3, GND, TX, RX, GPIO, GPIO), mas a wiki não diz quais GPIOs ele usa. Endereço I2C do ES8311 não documentado (o padrão do chip é 0x18).

### 0.2 Firmware de referência

- Repositório citado na wiki: [`LazyYoun/youn-ink-fourcolor-firmware`](https://github.com/LazyYoun/youn-ink-fourcolor-firmware), branch `2bp`, **MIT**, **ESP-IDF 6.0**. Ponto de entrada "mantido": [`itopinion/youn-ink-fourcolor-firmware`](https://github.com/itopinion/youn-ink-fourcolor-firmware) (a wiki diz que ainda está sendo organizado).
  - Build: `cd firmware` → `idf.py set-target esp32s3` → `idf.py menuconfig` (ZecTrix EPD panel type → *4-color BWRY SSD2683 EPD*, ou seja `CONFIG_ZECTRIX_EPD_PANEL_4COLOR_SSD2683=y`) → `idf.py build` → `idf.py -p <porta> flash monitor`.
- Imagem oficial completa para restaurar o aparelho: [`notellm-2bp-v6.5.9-2bp-3fbbabb-20260705-mergebin.bin`](https://wiki.zectrix.com/notellm-2bp-v6.5.9-2bp-3fbbabb-20260705-mergebin.bin), gravada em `0x0`, 3.054.752 bytes, SHA-256 `26f209f7cdea8f62bff73f2e877e3ab421917c17497a2a23340129c6ef43fc36`.
  - Pelo navegador (Chrome/Edge): <https://zectrix.com/en/firmware-updater.html>.
  - Ou: `python -m esptool --chip esp32s3 --port <porta> --baud 460800 write-flash 0x0 <arquivo>.bin`.
- Projetos da comunidade para NOTE4C, úteis como exemplo (licenças segundo a wiki, não conferidas): `alexclmy/paperwake` (despertador, MIT, ESP-IDF 6.x), `eyaeya/today-is-friday` (MIT, usa o PCF8563), `DennisGaida/fourcolor-eink-firmware` (MIT, ESP-IDF 6.0), `fiedoruk/emini-home` (MIT). Evitar copiar código de projetos GPL/AGPL (`filippocobelli/zaino`, `LitoMore/trmnl-firmware`, `varanu5/...-tesserae-client`).
- Tabela de partições oficial da NOTE4C: não documentada na wiki. **Lida do backup da flash original** (08/12/2026):

  | Nome | Tipo | Subtipo | Offset | Tamanho |
  |---|---|---|---|---|
  | nvs | data | nvs | 0x9000 | 16 KB |
  | otadata | data | ota | 0xd000 | 8 KB |
  | phy_init | data | phy | 0xf000 | 4 KB |
  | ota_0 | app | ota_0 | 0x20000 | 4032 KB |
  | ota_1 | app | ota_1 | 0x410000 | 4032 KB |
  | assets | data | spiffs | 0x800000 | 8 MB |

  O nosso firmware usa a mesma tabela. Ele guarda:
  - **as 3 telas** nos **últimos 128 KB da `assets`** (32 KB por tela, gravação direta, sem sistema de arquivos). O firmware de referência usa o começo da partição, e gravá-lo de novo regrava a partição;
  - **o SHA-256 de cada tela** na NVS (namespace `cache`);
  - **a rede Wi-Fi** na NVS (namespace `wifi`, chaves `ssid`/`password`, `ssid1`/`password1`…), no mesmo formato do firmware de referência. Por isso ele aproveita a rede configurada na fase 1.

### 0.2.1 Backup da flash original

- Arquivo: `backup/note4c_flash_original_16MB.bin` (16.777.216 bytes), lido em 08/12/2026 com `esptool read-flash 0 ALL` na COM4 e conferido com `verify-flash` (digest igual).
- SHA-256: `1b6f2663e20651622a4a724b0ed67b9b779b5b6d5e8fe9dba48bab18e65f6d34`.
- **Fica fora do git** (`.gitignore`): pode conter senhas de Wi-Fi e dados do aparelho na NVS. Guardar uma cópia fora deste PC.
- Para restaurar: `python -m esptool --chip esp32s3 --port COM4 --baud 460800 write-flash 0x0 backup/note4c_flash_original_16MB.bin`.
- Chip confirmado pelo esptool: ESP32-S3 (QFN56) rev. v0.2, PSRAM 8 MB embutida, flash 16 MB quad 3,3 V, USB-Serial/JTAG nativa.

### 0.2.2 Ambiente de desenvolvimento (Windows)

- **ESP-IDF v6.0.0** instalado com o EIM (`winget install Espressif.EIM-CLI`, depois `eim install -i v6.0 -t esp32s3`): framework em `C:\esp\v6.0\esp-idf`, ferramentas em `C:\Espressif\tools`. As opções usadas ficaram em `eim_config.toml`: para repetir a instalação em outro PC, `eim install -c eim_config.toml`.
- Para usar num PowerShell: `. C:\Espressif\tools\Microsoft.v6.0.PowerShell_profile.ps1`. O instalador também criou um atalho na área de trabalho com o ambiente já ativado.
- ⚠️ O **Smart App Control** do Windows 11 está ligado e bloqueia o `compote.exe` (gerenciador de componentes). O build não precisa dele: usa `python -m idf_component_manager`, que funciona. Se aparecer outro executável bloqueado, é essa a causa.
- Firmware de referência clonado em `referencia/youn-ink-fourcolor-firmware` (branch `2bp`, commit `8907e59` de 24/09/2026), fora do git. O `dependencies.lock` dele pede ESP-IDF 6.0.0, e a tela de 4 cores já é o padrão do Kconfig. O `build_windows.ps1` do repositório é do ambiente do autor (`D:\Espressif`, IDF 5.5.2): usar `idf.py` direto.
- Wi-Fi no firmware de referência: usa as redes salvas na NVS (namespace `wifi`). Se não houver, cria a rede aberta `ZecTrix-A0DD` (sufixo = final do MAC) com a página de configuração em http://192.168.4.1. O aparelho veio **sem nenhuma rede salva**. `idf.py flash` não apaga a NVS.
  - ⚠️ **Bug no firmware de referência**: sem rede salva, o modo de configuração começa sem a interface STA (`esp_netif_create_default_wifi_sta` só é chamada em `WifiStation::Start`). A Note4C associa ao roteador, mas nunca recebe IP, e a página responde "Failed to connect to the Access Point". Corrigido na cópia local (`main/components/78__esp-wifi-connect/wifi_configuration_ap.cc` e `.h`, trechos marcados `[note4c]`): cria a interface em `StartAccessPoint()` se faltar e a destrói em `Stop()`. **Lição para o nosso portal (fase 6): criar a interface STA também no modo AP.**
- Log da serial: abrir a COM4 a 115200 com DTR e RTS em 0 para não reiniciar o chip. Para ver o boot, reiniciar antes com `esptool --after hard-reset chip-id`. O log mostra a `device_key` do aparelho: não publicar logs inteiros.
- Porta serial da Note4C neste PC: **COM4**.

### 0.3 Modo de download (bootloader)

Normalmente não precisa: o computador conecta direto pela USB. Se precisar:
1. Deixar o cabo USB-C de dados conectado.
2. Segurar BOOT/Confirm (GPIO0).
3. Com BOOT pressionado, apertar uma vez o RESET (furinho na lateral esquerda).
4. Soltar BOOT e escolher a nova porta serial do ESP32-S3.

---

## 1. Visão geral

```
           ┌──────────────── ciclo normal (a cada 6 h) ─────────────┐
           ▼                                                        │
 [deep sleep] ──── timer / botão ────► [acorda]                     │
                                          │                         │
                         ┌────────────────┴──────────┐              │
                         ▼                           ▼              │
                   motivo: timer               motivo: botão        │
                         │                           │              │
              Wi-Fi + dados das 3 telas      escolhe a página       │
              (ver §1.1)                     (usa o cache)          │
                         │                           │              │
                 salva o cache                       │              │
                         └─────────────┬─────────────┘              │
                                       ▼                            │
                          mostra a página (≈10 s) ──────────────────┘
                          programa a próxima atualização
```

O aparelho passa quase todo o tempo em **deep sleep**. Ele acorda por um destes dois motivos:
- **Timer**: baixa as telas novas e desenha a tela 1. Acorda 15 min depois da geração no servidor, para dar margem ao atraso do cron do GitHub: **06:20, 12:20 e 18:20** (`firmware/main/agenda.c`). As 00:20 ficam de fora pelo modo noite (§6). Se o servidor ainda não gerou as telas do horário, tenta de novo a cada 15 min, até 4 vezes (§7). O timer também serve para voltar para a tela 1 depois de 5 min (§5).
- **Botão** (BOOT/GPIO0 ou Down/GPIO18; Up não acorda, §5): troca de página usando o cache. Não liga o Wi-Fi.

### 1.1 Quem desenha as telas

O matplotlib, usado nos protótipos em `testes/`, não roda no ESP32-S3. Há dois caminhos:

| | **A. Servidor desenha** (recomendado para começar) | **B. Aparelho desenha** |
|---|---|---|
| Como funciona | Os scripts Python em `testes/` geram as 3 telas a cada 6 horas e convertem cada uma para o formato da tela (2 bpp, **30.000 bytes**). A Note4C só baixa os 3 `.bin` (~90 KB) e manda para a tela. | A Note4C baixa o JSON do Open-Meteo e desenha tudo em C (§4.3). |
| Onde roda | GitHub Actions (cron a cada 6 h) + GitHub Pages: grátis e sem servidor ligado. Ou um PC/Raspberry Pi em casa. | Só no aparelho. |
| Prós | Visual idêntico ao dos protótipos. Mudar o layout não exige regravar o firmware. Firmware mínimo. | Não depende de serviço externo. |
| Contras | Depende do servidor. A localização é configurada no servidor. | Muito mais código: curvas, fontes com acento, rosa dos ventos. |

Plano: começar pelo **A**. Migrar para o **B** depois, se valer a pena, usando os protótipos como referência visual.

### 1.2 Formato da imagem (confirmado no firmware de referência)

Fonte: `main/rawdraw/rawdraw.h`, `rawdraw.cc` e `boards/zectrix-s3-epaper-4.2/custom_lcd_display.cc`, branch `2bp`.

- **2 bits por pixel**: `00` = preto, `01` = branco, `10` = amarelo, `11` = vermelho.
- **4 pixels por byte**, com o pixel mais à esquerda nos bits mais altos (shift 6, 4, 2, 0).
- **Linha a linha**, de cima para baixo: 100 bytes por linha × 300 linhas = **30.000 bytes**.
- Bytes de cor sólida: preto `0x00`, branco `0x55`, amarelo `0xAA`, vermelho `0xFF`.
- O firmware manda o buffer inteiro para a tela com o comando `0x10` (DTM1) e depois atualiza.
- ⚠️ O arquivo de teste `4D2_BWRY_400x300_2683_test(2)(1).c` do mesmo repositório tem comentários com as cores trocadas no caso `PIC_VLINE`. Vale o que está no driver e no `rawdraw.h`.
- O receptor de imagem por Bluetooth do firmware oficial (`ble_image_receiver`) só aceita imagens de **1 bpp** (preto e branco). Não serve para mandar as telas coloridas.

### 1.3 Conversor (caminho A): `servidor/` ✅

- `servidor/epd.py`: reduz a imagem às 4 cores e converte para o formato da §1.2, e faz o caminho de volta para a prévia.
- `servidor/gerar_telas.py`: busca os dados, desenha as 3 telas com os protótipos de `testes/` e grava `telaN.bin`, `telaN_previa.png` e `meta.json` (hora da geração e SHA-256 de cada tela).
- `servidor/test_epd.py`: confere a ordem dos bits e os bytes de cor sólida contra o firmware.
- `.github/workflows/telas.yml`: roda a cada 6 h (00:05, 06:05, 12:05 e 18:05, horário de Brasília) e publica no GitHub Pages. Um segundo job cria um commit vazio quando o último commit tem 59 dias ou mais, porque o GitHub desativa os workflows agendados de repositórios públicos depois de 60 dias sem atividade.

Como as telas são renderizadas e as 4 cores escolhidas (revisto na fase 3, testado na Note4C):
- **Antialiasing desligado** (texto, linhas e áreas). A tela não mostra cinza. Com o antialiasing ligado, cortar as bordas suavizadas para preto ou branco deixava a espessura dos traços das letras irregular, e o texto ficava "pixelado" no aparelho.
- **Hinting nativo da fonte com `text.hinting_factor` = 1.** Encaixa as letras na grade de pixels nos dois eixos, o que deixa o texto nítido. O `force_autohint` deixava o espaçamento entre letras irregular.
- **Texto com no mínimo 9 px e sem negrito** (revisto na fase 5). Folhas de teste mostradas na Note4C: com DejaVu Sans, 9 px (6,5 pt com dpi 100) é o menor tamanho legível. Os 5–5,5 pt (7 px) usados antes ficavam ilegíveis no aparelho, e o negrito fica pior que o normal. Texto vermelho e texto preto sobre fundo amarelo continuam legíveis. Os tamanhos, o cabeçalho e o rodapé comuns ficam em `testes/estilo.py`, e `gerar_telas.py` para com erro se algum texto ficar abaixo de 9 px ou em negrito. Para caber nesse tamanho, a hora e a altura de cada preamar e baixa-mar ficam junto do ponto na curva da maré, e as legendas foram encurtadas.
- Fontes de pixel testadas: Terminus TTF sai quebrada no matplotlib com `hinting_factor` 1; Cozette funciona, mas a DejaVu de 9 px já ficou boa.
- **Linhas pontilhadas finas** usam o padrão espaçado `(0, (1, 4))`. Sem antialiasing, o `":"` padrão vira uma linha contínua e grossa.
- **Pixel sem cor (cinza)** só vira preto ou branco: preto se o brilho for < 128.
- **Pixel com cor** vai para a cor mais próxima das 4.
- **Sem dithering.**
- As configurações ficam em `RENDER` e `LIMIAR_PRETO`, em `servidor/gerar_telas.py`. Os protótipos de `testes/` rodados sozinhos continuam com antialiasing, porque servem só para ver o layout.

---

## 2. Dados — Open-Meteo

O plano gratuito não precisa de chave e só pode ser usado de forma **não comercial**. São 10.000 chamadas por dia; este projeto faz cerca de 20 (5 por geração, 4 gerações por dia). A licença CC BY 4.0 exige atribuição, então a tela mostra "Dados: Open-Meteo".

### 2.1 Vento + tempo + sol (Forecast API)
```
https://api.open-meteo.com/v1/forecast
  ?latitude={lat}&longitude={lon}
  &hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m,
          temperature_2m,precipitation_probability,precipitation,
          weather_code,is_day
  &daily=sunrise,sunset
  &wind_speed_unit=kn
  &timezone=auto
  &forecast_hours=24
  &forecast_days=2          # daily cobre hoje e amanhã
```
São 2 chamadas: uma para o vento da tela 1, no ponto da baía, e outra para o tempo da tela 3, no ponto em terra (§3). A previsão é a mesma; só mudam as variáveis pedidas.

### 2.2 Maré + ondulação (Marine API)
```
https://marine-api.open-meteo.com/v1/marine
  ?latitude={lat}&longitude={lon}
  &hourly=wave_height,swell_wave_height,swell_wave_period,swell_wave_direction,
          wind_wave_height,sea_level_height_msl
  &timezone=auto
  &past_hours=2             # margem para achar preamar/baixa-mar nas bordas
  &forecast_hours=26
  &cell_selection=sea
```
São 2 chamadas, uma para cada ponto da §2.4: dentro e fora da baía.

### 2.3 Observações
- **Maré**: `sea_level_height_msl` vem de hora em hora e é medido em relação ao nível médio do mar. Os horários de preamar e baixa-mar são calculados a partir da série: o código procura os máximos e mínimos locais e refina cada ponto com uma parábola entre os 3 valores vizinhos, o que dá precisão de alguns minutos. Por isso a busca pega 2 h a mais de cada lado: sem isso, um extremo logo na borda da janela de 24 h não seria achado.
  - ⚠️ O próprio Open-Meteo avisa que a grade tem cerca de 8 km e que a maré pode ser imprecisa perto da costa. **Não serve para navegação.** Mostrar isso numa nota de rodapé da tela.
- **Direções** indicam de onde vem o vento ou a onda (0° = norte).
- A resposta tem poucos KB. O parse é feito com **cJSON**, que já vem no ESP-IDF, e a conexão usa **esp_http_client + esp_crt_bundle** para o TLS.
- **Fuso horário**: `utc_offset_seconds` na resposta → usado para mostrar os horários locais e calcular o modo noite.
- Também usar o `latitude/longitude` da resposta, que é o centro da célula da grade usada, para avisar se o ponto do mar escolhido ficou longe da localização configurada.

### 2.4 Pontos usados e limites da ondulação

Teste de 06/12/2026, modelo padrão (`best_match` = MeteoFrance, grade ~0,08°):

| Ponto pedido | Célula devolvida | Altura | Swell |
|---|---|---|---|
| Centro da baía (-22,82 / -43,15) | -22,792 / -43,125 | 0,66 m | 8,8 s, de S |
| Icaraí (-22,905 / -43,11) | -22,875 / -43,125 | 1,24 m | 9,8 s, de S |
| Piratininga (-22,955 / -43,08) | -22,958 / -43,125 | 1,92 m | 10,1 s, de S |
| Itaipu e Itacoatiara | -23,042 / -43,042 (mesma célula) | 2,28 m | 9,9 s, de S |

- **Fora da baía ("Oceânicas")**: usar a célula -23,04 / -43,04. É **um único ponto oceânico**, a uns 7 km da costa, e não um por praia. Os dados são confiáveis para dar uma ideia do mar.
- **Dentro da baía**: os valores são **pouco confiáveis**. A entrada da baía (~1,6 km) é bem mais estreita que uma célula, então o modelo não representa bem o bloqueio da onda. Um swell de 9 s com 0,66 m no meio da baía parece exagerado. O modelo ECMWF (`ecmwf_wam025`) nem tem célula lá dentro e devolve um ponto no oceano (-23,00 / -43,25).
  - O modelo devolve **mar de vento (`wind_wave_height`) = 0,0 m o dia todo** dentro da baía. Ele não gera ondas de vento ali, então esse dado não serve para a baía.
  - Na tela, a baía aparece como referência: altura total e swell, **na mesma escala das oceânicas**, com a porcentagem em relação a elas e o aviso "aproximado".
- Para fixar o modelo, usar `&models=meteofrance_wave`. `ncep_gfswave016` devolveu erro 400 para esse ponto.

---

## 3. Localização

A Note4C **não tem GPS**. Os pontos são **fixos**:

| Uso | Lat / Lon | Telas |
|---|---|---|
| Baía de Guanabara (centro) | -22,82 / -43,15 | 1 (vento e maré), 2 (baía) |
| Oceânicas de Niterói (Itaipu/Itacoatiara) | -22,975 / -43,04 | 2 (fora da baía) |
| Niterói (terra) | -22,90 / -43,10 | 3 (tempo) |

- **Caminho A**: os pontos ficam no script do servidor.
- **Caminho B**: ficam na NVS, configuráveis pelo portal (§8).

A tela 3 usa um ponto em terra para a temperatura não vir de uma célula sobre o mar.

---

## 4. Tela (400×300, preto / branco / vermelho / amarelo)

Uso das cores (padrão de todas as telas):
- **Preto**: texto, eixos e curvas.
- **Vermelho**: valores acima do limite (por exemplo, rajada ≥ 20 kn, linha tracejada de limite) e avisos ("não serve para navegação").
- **Amarelo**: faixa da hora atual, preamar e baixa-mar, vento fraco (< 10 kn). Sempre com borda preta, porque amarelo sobre branco tem pouco contraste.

Visual aprovado: o dos protótipos em `testes/` (matplotlib, fundo branco, linhas finas, sem grade cheia).

### 4.1 Tela 1: maré + vento (principal) ✅ protótipo pronto

Protótipo: `testes/tela1_mare_vento.py` → `testes/tela1.png`. Componentes testados antes: `testes/rosa_ventos.py` e `testes/mare.py` (ambos aprovados).

```
┌─────────────────────────────────────────────────────────────┐
│ Baía de Guanabara                         dom 06/12  00:00  │
├──────────────────┬──────────────────────────────────────────┤
│   rosa dos       │ VENTO kn  barras = média (cor por faixa) │
│   ventos 24 h    │           – = rajada, --- limite 20 kn   │
│                  ├──────────────────────────────────────────┤
│ 3 kn ENE         │ MARÉ m    curva + ▲▼ preamar/baixa-mar,  │
│ rajada 6 kn      │           hora e altura junto de cada ▲▼ │
│ máx 15 kn às 16h │           faixa amarela = hora atual     │
│ legenda de cores │ 00  03  06  09  12  15  18  21  00       │
├──────────────────┴──────────────────────────────────────────┤
│ Maré aproximada. Não serve p/ navegação.   Dados: Open-Meteo│
└─────────────────────────────────────────────────────────────┘
```
Vento e maré usam o mesmo eixo de horas, alinhados na vertical.

### 4.2 Tela 2: ondulação ✅ protótipo pronto

Protótipo: `testes/tela2_ondulacao.py` → `testes/tela2.png`. Modelo fixado em `meteofrance_wave`.

```
┌─────────────────────────────────────────────────────────────┐
│ Ondulação                                 dom 06/12  00:00  │
├──────────────────┬──────────────────────────────────────────┤
│ OCEÂNICAS        │  ↑   ↑   ↑   ↑  setas = para onde a onda │
│ Itaipu·Itacoat.  │ 10s 10s 10s 10s  vai; período do swell   │
│ 2.3 m            │ — altura total   -- swell                │
│ 10 s  S  ↑       │ --- vermelho: limite 2,5 m (ressaca)     │
│ swell / vento    │                                          │
├──────────────────┼──────────────────────────────────────────┤
│ BAÍA (aproximado)│ — total  -- swell (legenda das 2 curvas) │
│ 0.7 m  9 s S     │ mesma escala de cima                     │
│ ≈ 29% oceânicas  │ 00  03  06  09  12  15  18  21           │
├──────────────────┴──────────────────────────────────────────┤
│                                           Dados: Open-Meteo │
└─────────────────────────────────────────────────────────────┘
```
- Altura ≥ 2,5 m fica em **vermelho**: o número grande e o trecho da curva.
- As setas a cada 3 h apontam para onde a onda vai. O texto mostra de onde ela vem ("S"), como é costume no surfe.

### 4.3 Tela 3: previsão do tempo 24 h ✅ protótipo pronto

Protótipo: `testes/tela3_tempo.py` → `testes/tela3.png`. Ponto em terra: Niterói (-22,90 / -43,10).

```
┌─────────────────────────────────────────────────────────────┐
│ Tempo · Niterói                           dom 06/12  00:00  │
├──────────────────┬──────────────────────────────────────────┤
│ [ícone]  19°     │ ☁   ☁   ☁   ☁  ícones a cada 3 h         │
│ Garoa            │ temperatura (curva), mín/máx marcados,   │
│ mín 19°  máx 22° │ pontilhado no nascer e no pôr do sol     │
│ chuva até 82%    ├──────────────────────────────────────────┤
│ total 10 mm/24 h │ 0.8      0.5  3.0  2.2   mm a cada 3 h   │
│ ☀ nasce 04:59    │ ▮▮▮▮▮▮▮▮▮▮▮▮ chance de chuva %            │
│ ☾ põe   18:27    │ 00  03  06  09  12  15  18  21           │
├──────────────────┴──────────────────────────────────────────┤
│                                           Dados: Open-Meteo │
└─────────────────────────────────────────────────────────────┘
```
- Barras de chance de chuva ≥ 60% em **vermelho**. As outras ficam brancas com borda preta.
- **Ícones** desenhados com formas simples, para depois virarem bitmaps no firmware:
  - sol amarelo (dia) ou lua amarela (noite, a partir de `is_day`);
  - nuvem branca com contorno preto;
  - pontos para garoa, riscos para chuva e raio vermelho para trovoada;
  - 3 linhas para neblina.
- `weather_code` (WMO) → ícone e descrição: `classificar()` no script.

### 4.4 Implementação no aparelho

- **Caminho A**: os `.bin` já vêm no formato da tela. O aparelho só copia para o driver.
- **Caminho B**: framebuffer próprio de 400×300 a 2 bpp (**30 KB**) na RAM interna ou na PSRAM, com uma biblioteca de desenho mínima: linhas, retângulos, polilinhas, setas rotacionadas e texto com fontes bitmap com acentos. Não precisa de LVGL.
- O driver do SSD2683 vem do firmware de referência, que tem licença MIT.

---

## 5. Botões e navegação

| Botão | Ação |
|---|---|
| **Up** (GPIO39) | página anterior (3 → 2 → 1 → 3) |
| **Down** (GPIO18) | próxima página (1 → 2 → 3 → 1) |
| **BOOT** (GPIO0) | volta para a tela 1 |
| **BOOT segurado 2 s** | atualiza agora pelo Wi-Fi (LED aceso enquanto baixa) e mostra a tela 1 |

- O aperto do botão acorda o aparelho do deep sleep (ext1). A página é desenhada **a partir do cache**, sem Wi-Fi. O LED pisca a cada aperto.
- **Só BOOT e Down acordam o aparelho** (testado na fase 2). O GPIO39 (Up) não é pino RTC e não pode acordar o ESP32-S3 do deep sleep. Com o aparelho dormindo, Up não faz nada. Ele só funciona na janela em que o aparelho está acordado.
- O desenho só começa **1 s depois do último aperto**: Down, Down rápido vai direto da tela 1 para a 3, sem desenhar a 2. O desenho leva ~16 s, numa tarefa separada. Apertos durante o desenho não se perdem: quando ele termina, desenha a última página pedida.
- Acordado, o aparelho fica **30 s** esperando outro aperto depois do último, e então volta a dormir.
- Fora da tela 1, o timer acorda o aparelho depois de **5 min** para voltar para ela.
- A página atual, a página desenhada e o próximo horário ficam na memória RTC, que sobrevive ao deep sleep (`firmware/main/app_main.c`).
- **Hora certa**: SNTP a cada atualização (`pool.ntp.org`, fuso fixo UTC−3). Serve para a agenda e para a moldura vermelha; a hora do cabeçalho vem pronta do servidor. Entre as atualizações, o relógio interno do ESP32-S3 continua contando no deep sleep. O PCF8563 não é usado.
- **Áudio** (ES8311, alto-falante) e **alarme do RTC** (GPIO5): não são usados neste projeto.

---

## 6. Energia

- **GPIO17 (power hold)**: nível 1 logo no começo do boot, com `gpio_hold_en` para valer no deep sleep (`board_init()`). Testado na fase 2: na bateria, o aparelho continua os ciclos de sono e despertar sem desligar. O desligamento por software (nível 0, BOOT segurado 3 s no teste) **não foi confirmado** na bateria.
- Gasto estimado por ciclo de 6 h: cerca de 3–5 s de Wi-Fi e HTTPS mais cerca de 10–15 s de atualização da tela. O consumo em deep sleep **não está documentado**. Medir com um multímetro ou USB meter.
- **Uso: na bateria**, recarregada de vez em quando (decisão de 08/12/2026).
- Bateria lida no GPIO4 (ADC1 canal 3, 12 dB, calibração curve fitting) por um divisor 1:2, como no firmware de referência. Na fase 2: 4,10 V com a carga completa e 4,17 V carregando. A leitura serve para a proteção da §7, não para mostrar na tela.
- **Sem nível de bateria na tela.** As imagens vêm prontas do servidor, que não sabe a carga do aparelho, então o indicador teria de ser desenhado pelo firmware. O critério era só fazer se bastasse um script Python, por isso a ideia foi descartada. Sinal de bateria acabando: a data e a hora no cabeçalho param de avançar (a tela e-ink mantém a última imagem mesmo sem energia).
- Modos: "noite" sem atualizações entre 23h e 5h, configurável. Com a geração a cada 6 h, a tela da noite é a das 18:05 até a atualização das 06:20 (mantido de propósito). "Carregando", quando GPIO2/GPIO1 indicam carga, pode atualizar com mais frequência.

---

## 7. Robustez

Implementado na fase 5 (`firmware/main/app_main.c` e `atualizar.c`):
- **Sem Wi-Fi ou sem servidor**: a tela continua mostrando as telas do cache. Nova tentativa em 5 min, depois em 15 min, depois só no próximo horário da agenda.
- **Servidor atrasado** (o `gerado_em` do `meta.json` é anterior ao horário): nova tentativa a cada 15 min, até 4 vezes.
- **Telas desatualizadas**: se, 75 min depois de um horário da agenda, o cache ainda não tem as telas desse horário, a tela ganha uma **moldura vermelha** de 4 px. Ela some quando chegam telas novas. A data e a hora no cabeçalho dizem de quando são os dados.
- **Tempo limite**: 20 s para conectar, 60 s no total com o Wi-Fi ligado. Uma tela só entra no cache depois de baixada inteira (SHA-256 gravado por último).
- **Bateria fraca**: abaixo de 3,45 V e fora do carregador, não liga o Wi-Fi. A navegação pelo cache continua funcionando.
- **Servidor** (`testes/openmeteo.py`): cada busca no Open-Meteo tenta 5 vezes em até ~2 min antes de desistir. Um 503 passageiro derrubava a geração inteira, e as telas ficavam velhas até a próxima execução.

---

## 8. Configuração (portal web)

- Segurar Up+Down por 1 s faz o aparelho criar um AP `Note4C-Setup` e um servidor web em `192.168.4.1`.
- **Caminho A**: campos de Wi-Fi, URL das imagens e intervalo de atualização. Pontos, unidades e limites ficam no script do servidor.
- **Caminho B**: também os pontos (lat/lon), unidades (kn / km/h / m/s) e limites da cor vermelha.
- Tudo salvo na NVS. Página em HTML simples guardada na flash.

---

## 9. Estrutura do projeto

```
note4c/
├── PLANO.md
├── testes/                   # protótipos Python (matplotlib) das telas
│   ├── rosa_ventos.py        # rosa dos ventos 24 h          ✅
│   ├── mare.py               # maré 24 h + preamar/baixa-mar  ✅
│   ├── tela1_mare_vento.py   # tela 1 completa               ✅
│   ├── tela2_ondulacao.py    # tela 2 completa               ✅
│   ├── tela3_tempo.py        # tela 3 completa               ✅
│   ├── estilo.py             # tamanhos de texto, cabeçalho e rodapé comuns
│   └── openmeteo.py          # busca no Open-Meteo com novas tentativas
├── servidor/                 # caminho A (§1.3)                          ✅
│   ├── epd.py                # 4 cores + empacotamento 2 bpp
│   ├── gerar_telas.py        # gera saida/tela1..3.bin + prévias + meta.json
│   ├── test_epd.py           # testes do formato
│   └── requirements.txt
├── .github/workflows/telas.yml  # roda gerar_telas.py a cada 6 h → GitHub Pages
└── firmware/                 # ESP-IDF
    ├── CMakeLists.txt
    ├── sdkconfig.defaults
    ├── partitions.csv        # app + nvs + cache das telas
    ├── main/
    │   ├── app_main.c        # motivo do wake → botões / atualização → sleep  ✅
    │   ├── agenda.c          # horários de acordar e checagem do gerado_em  ✅
    │   └── atualizar.c       # meta.json → baixa as telas que mudaram       ✅
    └── components/
        ├── board/            # pinos, power hold, LED, botões, bateria, sono   ✅
        ├── epd_ssd2683/      # driver da tela (portado do firmware de referência) ✅
        ├── net/              # Wi-Fi (rede da NVS), HTTPS e SNTP              ✅
        ├── cache/            # as 3 telas na flash + SHA-256 e gerado_em na NVS ✅
        ├── config_portal/    # AP + servidor HTTP + NVS
        ├── gfx/              # (só caminho B) framebuffer 2 bpp, primitivas, fontes
        └── openmeteo/        # (só caminho B) URL, parse cJSON, extremos de maré
```

---

## 10. Fases de implementação

| # | Fase | Entregável / critério de pronto |
|---|------|---------------------------------|
| 0 | Protótipos das telas | ✅ Telas 1, 2 e 3 aprovadas (`testes/`) |
| 0b | Servidor (sem hardware) | ✅ Conversor 2 bpp com testes e gerador das 3 telas (`servidor/`). Publicado em 08/12/2026: repositório [`arthurhbruno/weather-display`](https://github.com/arthurhbruno/weather-display), telas em <https://arthurhbruno.github.io/weather-display/> (`tela1.bin`…`tela3.bin`, `meta.json`, prévias) |
| 1 | Preparação | ✅ (08/12/2026) ESP-IDF 6.0.0 instalado (§0.2.2), **backup completo dos 16 MB** conferido (§0.2.1), firmware de referência compilado e gravado (`idf.py -p COM4 flash`, app de 2,8 MB): boota, atualiza a tela (~20 s) e entra no modo de configuração do Wi-Fi |
| 2 | Hardware básico | ✅ (08/12/2026) Firmware próprio em `firmware/` (componentes `board` e `epd_ssd2683`). Padrão de teste nas 4 cores na ordem e orientação certas (preto, branco, amarelo, vermelho da esquerda para a direita). Atualização da tela em 16–22 s. Os 3 botões e o LED funcionam. Deep sleep com despertar pelo timer, por BOOT e por Down (Up não acorda, §5). Power hold funciona na bateria. Bateria e estado de carga são lidos. Pendente: confirmar o desligamento por software na bateria (§6) |
| 3 | Imagem estática | ✅ (08/12/2026) As 3 telas publicadas foram embutidas no firmware (`firmware/main/telas/`). No aparelho, Down/Up/BOOT trocam de tela, e o aparelho dorme sem timer depois de 2 min. Cores ótimas, nada cortado. O texto estava legível mas pixelado, então a renderização do servidor mudou para "sem antialiasing + hinting nativo" (§1.3), o que deixou o texto muito mais nítido. A grade da rosa dos ventos virou um pontilhado espaçado |
| 4 | Rede | ✅ (08/12/2026) A rede vem da NVS (configurada na fase 1), sem Wi-Fi fixo no código. Ao ligar, ou com BOOT segurado 2 s, baixa o `meta.json` e só as telas cujo SHA-256 mudou, grava no cache (§0.2) e mostra. Tempos: ~3 s até ter IP (quase tudo é DHCP), ~1,5 s por arquivo HTTPS, 8,9 s para baixar as 3 telas e 5,8 s quando nada mudou. A navegação lê do cache |
| 5 | Navegação + sono | ✅ (08/12/2026) Agenda 06:20/12:20/18:20 com modo noite, backoff e novas tentativas se o servidor atrasar, moldura vermelha nas telas desatualizadas, bateria fraca sem Wi-Fi (§1, §5, §7). Testado na Note4C: ao ligar, atualiza (5,9 s sem telas novas) e programa a próxima atualização; os botões navegam pelo cache; Down, Down rápido vai direto para a tela 3; apertos durante o desenho são atendidos no fim; volta para a tela 1 depois de 5 min. Revisão do texto das telas: mínimo de 9 px e sem negrito, testado com folhas de fontes no aparelho (§1.3). Ainda não visto com o monitor serial: a atualização pelo timer e a moldura vermelha |
| 6 | Portal de configuração | AP + formulário + NVS, gravando a rede nas chaves `ssid`/`password` do namespace `wifi` |
| 7 | Extras | Medição de consumo e ajustes (DHCP mais rápido ou IP fixo, desligamento por software). Opcional: caminho B (desenho no aparelho) |

O ponto de risco era a **fase 2** (driver SSD2683, power hold e wake-up), que já foi superada. O resto é ESP-IDF padrão.

---

## 11. Decisões

Tomadas:
- [x] Sem relógio nem despertador: só display de dados (06/12/2026).
- [x] 3 telas, trocadas pelos botões: maré + vento, ondulação (baía e oceânicas), tempo 24 h.
- [x] Pontos fixos: Baía de Guanabara, oceânicas de Niterói e Niterói em terra para o tempo (§3).
- [x] Vento em nós (kn), onda e maré em metros.
- [x] Visual dos protótipos matplotlib em `testes/` aprovado (todas as 3 telas).
- [x] Caminho A primeiro (servidor desenha), §1.1.
- [x] Intervalo de atualização: 6 h (08/12/2026). A faixa da "hora atual" e a janela de 24 h são as do momento da geração, então podem estar até 6 h atrasadas (aceito).
- [x] Hospedagem: GitHub Actions + Pages, repositório **público** (o Pages gratuito exige repositório público). Commit automático a cada 59 dias para o cron não ser desativado (08/12/2026).
- [x] Na bateria, recarregada de vez em quando. Sem nível de bateria na tela (§6).
- [x] Modo noite mantido (23h às 5h), mesmo pulando a atualização das 00:20.

- [x] Repositório no GitHub: `weather-display`. A Note4C baixa de `https://<usuario>.github.io/weather-display/telaN.bin` (08/12/2026).
- [x] Firmware: **projeto novo**, copiando do firmware de referência (MIT, mantendo o aviso de copyright) só o driver da tela, a inicialização de energia e os pinos. Antes, na fase 1, gravar o firmware de referência sem mudanças para ter uma base que funciona e servir de comparação (08/12/2026).

Em aberto: nenhuma decisão pendente. Pontos que só se resolvem com o aparelho estão marcados como "não documentado" ou "a confirmar" nas §0 e §6.
