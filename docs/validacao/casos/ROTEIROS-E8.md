# Roteiros dos primeiros casos de validação contra o TQS

**08/11/2026 • Item E.8 do ROADMAP [validação] • PLANEJAMENTO 19.3 e 19.4 • VALIDADO pelo Eng. Rodrigo em 08/11/2026**

Este documento diz o que modelar no TQS V22 em cada caso, o que exportar e como guardar. Ele segue o
`PROTOCOLO-TQS.md`, o mapa `parametros-calibracao.md` e as tolerâncias aprovadas
(`TOLERANCIAS.md` v1). Nada aqui vem de saída do TQS: as saídas vão para o repositório privado
`estructo-baselines`.

## 0. Edifícios de exemplo da instalação (`C:\TQSW\USUARIO\TESTE`)

Os arquivos foram listados só pelo nome, em 08/11/2026, sem abrir nenhum. A avaliação abaixo é uma
hipótese pelo nome e precisa ser confirmada pelo Eng. Rodrigo depois de restaurar cada um.

| Arquivo | Leitura pelo nome | Uso proposto |
|---|---|---|
| `Pratico_Pronto.TQS` | Edifício de concreto armado do exemplo "prático pronto" | Não é o CT-17 (decisão de 08/11/2026: ver a seção 5) |
| `MODPLA.TQS` | Modelo com lajes planas | CT-07 (Modelo VI) ou CT-05 (laje), depois do CT-17 |
| `INSERT_VIGAS.TQS`, `ModTela.TQS`, `MODEPP.TQS`, `PROJ-EPP.TQS`, `Proj-ple.TQS` | Exemplos de concreto armado com recursos específicos (inserção de vigas, telas, EPP, plena) | Candidatos a CT-06 e CT-08, a escolher depois do CT-17 |
| `Alv*`, `MODALV*`, `EMODALV`, `Metal_*`, `MOD_Madeira_01`, `PRC-*`, `PrC_*`, `Preo_*`, `MODPREO`, `Mod_PrCA_01`, `TESTPrC` | Alvenaria estrutural, metálica, madeira e pré-moldado | Fora do escopo do R0 a R3 |
| `MODSISES.TQS` | Sismo | Fora do escopo inicial |
| `Ejemplo_AR*` | Exemplos em espanhol (perfil CIRSOC, provavelmente) | Fora: perfil normativo diferente |
| `TreEPP`, `TreLig`, `TrePle` | Pequenos modelos de treliça ou grelha | Podem servir de CT-03 pronto, a conferir |
| `CTTQS_*.IEF`, `SAPATA_*.IEF`, `Radier_04.IEF` | Exemplos de fundações | CT-15, mais tarde |

Conclusão: nenhum exemplo substitui os casos mínimos CT-C e CT-01 a CT-04, que precisam isolar uma
coisa por vez. Os exemplos entram a partir do CT-06. O CT-17 é o edifício MODELO-PADRÃO-ESTRUCTO do Eng. Rodrigo
(seção 5), não um exemplo da instalação.

## 1. Regras comuns a todos os casos

1. **TQS V22 plena**, revisão registrada no manifesto. Perfil normativo NBR 6118:2014 do TQS, sem
   alterar critérios além dos listados em cada caso.
2. **Materiais:** concreto C30, aço CA-50, agregado granito. O módulo de elasticidade é o que o TQS
   calcula, e o valor usado (Eci, Ecs ou outro) é lido na listagem e gravado no manifesto.
3. **Unidades:** cargas lançadas em tf e tf/m², como o escritório faz (D-17, resolvida em 08/11/2026).
   O manifesto registra o fator tf→kN de 9,80665 (tf verdadeiro, ADR-0001), conferido no primeiro caso pelo
   somatório de cargas.
4. **Peso próprio:** desligado nos casos CT-01 a CT-04 e nos CT-C, quando o TQS permitir, para que só
   as cargas do roteiro atuem. Se não puder ser desligado, fica e é anotado.
5. **Vento:** desligado, menos onde o roteiro pede.
6. **O que exportar:** listagens textuais do Pórtico-TQS e da Grelha-TQS com reações, deslocamentos
   nodais e esforços nas barras, mais o relatório de critérios do edifício. O Eng. Rodrigo indica o
   nome dos arquivos. Ficam em geral na pasta `ESPACIAL` do edifício (resposta de 08/11/2026); os nomes
   exatos são registrados no manifesto do primeiro caso processado.
7. **Guardar:** em `estructo-baselines/<caso>/V22/`, com o edifício salvo (`modelo/`, tipo
   `modelo_tqs`) e as listagens (`saida/`). O agente monta o manifesto e os hashes.
8. **Oráculo duplo nos casos CT-01 a CT-04:** além do TQS, cada um tem solução analítica feita à mão
   no teste do Estructo. Se o TQS e a mão discordarem, a divergência é registrada antes de qualquer
   comparação com o Estructo.

## 2. Casos calibradores CT-C (PLANEJAMENTO 19.4)

Cada CT-C roda o mesmo modelo várias vezes, mudando só um parâmetro do mapa. A saída é o efeito do
parâmetro no TQS, não um teste de aprovação.

### CT-C1 — Ligação viga–pilar

- **Modelo:** um pavimento, Modelo IV.
  - Dois pilares 20 × 60 cm, com o lado de 60 cm na direção da viga, e altura de 3,00 m. São
    engastados na base.
  - Uma viga 20 × 50 cm com vão de 6,00 m entre eixos.
  - Sem laje: a carga é linear na viga.
- **Cargas:** permanente de 2,0 tf/m na viga e 1,0 tf horizontal no topo, na direção da viga, em caso
  separado.
- **Rodadas:**
  1. Flexibilização ligada (`POR_IFLXPIL` = 1), REDMOL 1,0, LEPMOL 1,5 (padrão).
  2. Flexibilização desligada.
  3. Flexibilização ligada com REDMOL = 4,0.
  4. Igual à rodada 1, com pilares 20 × 20 cm.
- **Exportar:** momentos na viga (apoios e vão), momentos no topo dos pilares, deslocamento horizontal
  do topo, reações. A grelha do pavimento também, com o modelo de apoio das vigas (`GRE_ITPAPO`) no
  padrão 4 e, numa rodada extra, em 1 (articulado contínuo).

### CT-C2 — MULAXI e P-Δ em dois passos

- **Modelo:** quatro pavimentos de 3,00 m. Pórtico de 2 × 1 vãos de 5,00 m. Pilares 20 × 40 cm, vigas
  15 × 50 cm, lajes maciças de 10 cm.
- **Cargas:** permanente de 0,15 tf/m² e acidental de 0,20 tf/m² nas lajes; vento NBR 6123:1988 com
  V0 = 35 m/s, categoria IV, classe B, S1 = S3 = 1,0.
- **Rodadas:**
  1. MULAXI = 3 (padrão), P-Δ em dois passos.
  2. MULAXI = 1,0.
  3. MULAXI = 3 com P-Δ convencional.
- **Exportar:** força normal e momentos nos pilares do primeiro e do último lance, momentos negativos
  das vigas nos pilares de extremidade, γz, deslocamentos de topo.

### CT-C3 — Torção e malha da grelha

- **Modelo:** um pavimento com laje maciça de 12 cm, 6,00 × 4,00 m, apoiada em quatro vigas
  15 × 50 cm sobre quatro pilares 20 × 20 cm. Uma das vigas recebe um balanço de laje de 1,20 m
  (torção de equilíbrio).
- **Cargas:** 0,50 tf/m² na laje e no balanço.
- **Rodadas:**
  1. Padrão.
  2. Divisor de torção das vigas sem torção (`POR_REDTORSEM` e `GRE_REDTORSEM`) igual a 6,67 em vez de
     100.
  3. Divisor de torção das barras de laje (`GRE_DTRLJP`) igual a 1 e a 100.
  4. Malha da grelha de 25 e de 50 cm.
- **Exportar:** momentos de torção nas vigas, momentos na laje (centro e bordas), flecha no centro e
  na ponta do balanço.
- **Anotar:** os valores efetivos de malha e de `GRE_redtor` que o gerenciador de critérios mostra
  (fecha a D-18).

### CT-C4 — Redutores ELU e ELS e apoio de laje sobre pilar

- **Modelo:** laje lisa de 20 cm, 3 × 3 pilares 30 × 30 cm com vãos de 5,00 m, dois pavimentos de
  3,00 m. Sem vigas internas; vigas de borda 15 × 50 cm.
- **Cargas:** permanente de 0,20 tf/m², acidental de 0,30 tf/m² e vento como no CT-C2.
- **Rodadas:**
  1. Padrão (ELU e ELS separados; apoio elástico independente da laje no pilar).
  2. ELU e ELS juntos (`POR_ISEPARARELUELS` = 0).
  3. Laje apoiada no centro do pilar, sem apoio elástico independente.
  4. Sem plastificação das barras de laje sobre vigas.
- **Exportar:** momentos negativos da laje sobre o pilar central, reações dos pilares, deslocamento
  lateral ELU e ELS, γz.

### CT-C5 — Trechos rígidos e vinculação

- **Modelo:** o mesmo do CT-C1, com pilares 20 × 80 cm.
- **Rodadas:**
  1. Padrão (offset rígido; extensão de apoio pela altura da viga, 0,3 h).
  2. Offset rígido desligado.
  3. Extensão de apoio pelo eixo dos pilares e, numa rodada extra, pela face.
  4. Base dos pilares em apoio elástico com molas padrão.
- **Exportar:** momentos na viga na face e no eixo do pilar, rotação nos nós, reações.

## 3. Casos elementares CT-01 a CT-04 (PLANEJAMENTO 19.3)

Todos rodam no Pórtico-TQS montado pelo Modelador Estrutural, com a menor estrutura que o TQS aceita.
Para cada um, a solução analítica do teste do Estructo é o primeiro oráculo.

| Caso | Modelo no TQS | Cargas | Exportar | Oráculo analítico |
|---|---|---|---|---|
| **CT-01** Barra axial, flexão em dois planos e torção | Pilar isolado 20 × 40 cm, 3,00 m, engastado na base, livre no topo | Em casos separados: 10 tf de compressão; 1 tf em X; 1 tf em Y; 0,5 tf·m de torção no topo | Deslocamentos e rotações do topo, reações | Cantiléver: δ = PL³/3EI, θ = TL/GJ, Δ = NL/EA |
| **CT-02** Elemento girado, offsets, carga excêntrica | Pilar do CT-01 girado 30°; viga em balanço de 2,00 m saindo do topo com excentricidade de 10 cm | 1 tf na ponta do balanço | Esforços no pilar nos eixos locais, deslocamentos | Equilíbrio e rotação de eixos à mão |
| **CT-03** Pórtico plano e espacial pequeno | Plano: 2 pilares e 1 viga, como no CT-C1, rodada 2. Espacial: 4 pilares e 4 vigas num pavimento | 2,0 tf/m nas vigas; 1,0 tf horizontal | Reações, esforços nas barras, deformada | Pórtico plano por rigidez direta à mão; o espacial só por equilíbrio global |
| **CT-04** Diafragma, liberações, apoio elástico | O espacial do CT-03 com laje como diafragma; uma viga articulada numa ponta; um pilar com base em mola | Horizontal de 2,0 tf no centro e com excentricidade de 15 % | Deslocamentos dos nós do pavimento, forças nas molas | Rotação de corpo rígido do diafragma e rigidez em série da mola |

## 4. Ordem proposta

CT-C1, CT-03, CT-01, CT-02, CT-C5, CT-04, CT-C3, CT-C4 e CT-C2. A ordem começa pelo que é mais simples
de modelar e depois avança para o que depende de mais critérios.

## 5. Decisões do Eng. Rodrigo (08/11/2026)

1. **Saídas do V22:** as listagens do pórtico e da grelha ficam em geral na pasta `ESPACIAL` do edifício.
2. **CT-17:** é o edifício **MODELO-PADRÃO-ESTRUCTO**, em `C:\TQS\MODELO-PADRÃO-ESTRUCTO` no computador do
   escritório. O modelo e as saídas vão para `estructo-baselines/CT-17/V22/`. Em 08/11/2026 a pasta `ESPACIAL` dele
   ainda não tinha listagens: o edifício será processado antes da extração.
3. **Geometria e cargas:** aprovadas como propostas.
4. **D-17:** o escritório lança as cargas em tf. Fator tf→kN = 9,80665.
5. **Ordem:** aprovada (seção 4).
