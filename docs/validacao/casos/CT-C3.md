# CT-C3 — Calibrador de torção: divisor de inércia à torção de vigas e de lajes

Roteiro do E.8 (proposta, aguarda o Eng. Rodrigo). Convenções comuns: [README](README.md), seção 3.
Manifesto de rascunho: [manifestos/CT-C3-r01.manifesto.json](manifestos/CT-C3-r01.manifesto.json).
PLANEJAMENTO 19.4 ("grelha com divisor de torção variado"); mapa, seção 5 (CT-C3: PC-13 / PC-22).

## 1. Objetivo e nível

Documentar o efeito do divisor de inércia à torção **de vigas** (PC-13) e **de barras de laje**
(PC-22), um de cada vez:

| Estrutura | Par | Muda só | Efeito esperado |
|---|---|---|---|
| A — viga apoiada em viga | ref × A1, ref × A2 | PC-13: padrão × 1,0 × valor alto | torção de compatibilidade em V1; momento de V2 no apoio em V1 |
| B — laje 4 × 4 m sobre vigas | ref × B1, ref × B2 | PC-22: padrão × 1,0 × valor alto | momentos e flecha da laje |

"Valor alto" = 100 ou o maior valor que a V22 aceitar (torção praticamente desprezada; se a V22
tiver uma opção "desprezar torção", usar e registrar: D-19 P12). VAL-03, domínio ELEM.

## 2. Geometria

Edifício `CTC3`, Modelo IV, Fundação (0,00) e pavimento 1 (+3,00).

**A** (sem laje)

| Elemento | Posição (cm) | Seção (cm) |
|---|---|---|
| P1, P2 | (0, 0), (600, 0) | 40 × 40 |
| P3 | (300, 400) | 40 × 40 |
| V1 | P1–P2 (6,00 m) | 15 × 50 |
| V2 | do ponto (300, 0) sobre V1 até P3 (4,00 m) | 15 × 50, ligada rigidamente a V1 e a P3 |

**B** (afastada 20 m de A)

| Elemento | Posição (cm) | Seção (cm) |
|---|---|---|
| P4, P5, P6, P7 | (2000, 0), (2400, 0), (2400, 400), (2000, 400) | 30 × 30 |
| V3, V4, V5, V6 | bordas P4–P5, P5–P6, P6–P7, P7–P4 | 20 × 60 |
| L1 | painel 4,00 × 4,00 m (eixo a eixo das vigas) | h = 10 cm |

```
 A (planta)                               B (planta)
             P3 +--+ (300,400)              P7 +--+=====V5=====+--+ P6
                |  |                           |  |            |  |
                |  V2 15x50                    V6 |  L1 h=10   | V4
                |  q = 2,00 tf/m               |  |  0,50 tf/m²  |
   P1 +--+======+======+--+ P2              P4 +--+=====V3=====+--+ P5
          V1 15x50  (300,0)                    vigas 20x60, vão 4,00
   <------ 6,00 ------>
```

## 3. Materiais e cargas

C30, granito. A: carga aplicada **q = 2,00 tf/m** em V2. B: carga **acidental 0,50 tf/m²** em L1.
Sem vento.

## 4. Configuração no TQS e execuções

Base: README 3.5 (MULAXI 1,0, OFFRIG desligado, flexibilização desligada, redutores do ELU 1,0).
Malha da grelha (PC-20) e demais critérios de laje no padrão, **iguais em todas**.

| Execução (pasta) | PC-13 divisor de vigas | PC-22 divisor de lajes |
|---|---|---|
| `CTC3-ref` | padrão (fonte cita 6,67, a conferir) | padrão (fonte cita 6, a conferir) |
| `CTC3-A1` | **1,0** | padrão |
| `CTC3-A2` | **alto** | padrão |
| `CTC3-B1` | padrão | **1,0** |
| `CTC3-B2` | padrão | **alto** |

Nas execuções A1/A2, a estrutura B também muda um pouco (torção das vigas de borda); só a A é lida
nesses pares. Nas B1/B2, só a B é lida.

## 5. Passo a passo no TQS (palavras do agente; a conferir no TQS)

1. Criar `CTC3` (um pavimento, Modelo IV, C30 granito, sem vento); critérios do README 3.5, sem
   mexer nos dois divisores; ler os valores padrão.
2. A: lançar P1, P2, P3; V1 de P1 a P2; V2 partindo do meio de V1 até P3, **apoiada rigidamente**
   em V1 (não articulada; a conferir no TQS como o Modelador trata o apoio de viga em viga e se a
   torção de V1 é considerada no pórtico e na grelha: D-19 P8); carga de 2,00 tf/m em V2.
3. B: lançar P4 a P7, vigas de borda e L1 com carga acidental de 0,50 tf/m².
4. Processar → `CTC3-ref`. Copiar e mudar só o parâmetro de cada variante (tabela da seção 4).
5. Extrair (seção 6) de cada execução.

## 6. Listagens a extrair

A: pórtico ELU (torção de V1 nas duas metades, momentos de V2 nas pontas e no vão) e ELS
(deslocamento vertical do cruzamento). B: **GREANA01.LST** e as listagens de esforços e
deslocamentos da grelha de L1 (momentos por faixa central em X e em Y, flecha do centro, reações).

## 7. Grandezas comparadas

Para v ∈ {ref, a1, a2} (estrutura A) e v ∈ {ref, b1, b2} (estrutura B):

| Id | Grandeza | Caso | Tolerância |
|---|---|---|---|
| v-v1-t-esq, v-v1-t-dir | torção em V1 de cada lado do cruzamento | carga | TOL-BARRA-M-ELEM |
| v-v2-m-cruz | momento de V2 no cruzamento com V1 | carga | TOL-BARRA-M-ELEM |
| v-v2-m-p3 | momento de V2 no eixo de P3 | carga | TOL-BARRA-M-ELEM |
| v-v2-m-max | momento positivo máximo de V2 | carga | TOL-BARRA-M-ELEM |
| v-uz-cruz | deslocamento vertical do cruzamento (ELS) | carga | TOL-DESL-ELEM |
| v-l1-mx-centro, v-l1-my-centro | momento da laje por largura nas faixas centrais | acidental | TOL-LAJE-M-ELEM |
| v-l1-uz-centro | flecha do centro da laje | acidental | TOL-DESL-ELEM |
| v-reac-soma | soma das reações da grelha B | acidental | TOL-REACG-F-ELEM |

Momento por largura (tf·m/m) está no manifesto como "força" (tf) porque o esquema não tem a
grandeza (D-18 P5). Momentos de laje só se comparam com a **mesma** malha (TOLERANCIAS R9).

## 8. Oráculo manual e verificações

### 8.1 Estrutura A — verificações exatas
1. **Equilíbrio do nó do cruzamento em torno de X:** o momento de V2 no cruzamento é absorvido só
   pela torção de V1 (V1 corre em X; nenhuma outra barra resiste a momento em torno de X ali):
   |T_esq| + |T_dir| = |M_V2,cruz|, em cada execução. Vale para o TQS e para o Estructo; serve para
   achar erro de extração (estação errada, sinal).
2. **Simetria** em relação ao plano x = 300: |T_esq| = |T_dir|.
3. **Tendência:** quanto maior o divisor, menor a rigidez à torção de V1, menores T e M_V2,cruz;
   com o divisor alto, M_V2,cruz → 0 (V2 passa a se comportar como apoiada em V1) e o momento de V2
   em P3 e o positivo de V2 crescem. A1 ≥ ref ≥ A2 em |M_V2,cruz|.

Sem forma fechada exata: V1 desce no cruzamento (a força de V2 a flete), e esse recalque muda o
momento de V2. Estimativa do agente, **não é oráculo** (pilares rígidos à rotação, V1 indeslocável):
rigidez à rotação de V1 no cruzamento = 2 × G·J/(d·3,00), com J do retângulo 15 × 50 pela fórmula
de Roark (a mesma do CT-01, seção 8.3) = 4,5626 × 10⁻⁴ m⁴ e d = divisor. Serve só para entender a
ordem de grandeza da diferença entre as execuções.

### 8.2 Estrutura B — verificações exatas e referências
1. **Soma das reações da grelha** = 0,50 × área carregada: 0,50 × 4,00² = **8,00 tf** (laje de eixo
   a eixo das vigas) ou 0,50 × 3,80² = **7,22 tf** (entre faces), conforme a área que o TQS
   carregar (D-19 P7). Igual nas três execuções.
2. **Simetria dupla:** momentos centrais em X e em Y iguais; reações das quatro vigas iguais.
3. **Referências de placa (não são oráculo do caso**, porque as vigas de borda fletem e a grelha
   não é placa): placa quadrada simplesmente apoiada em bordas indeslocáveis, ν = 0, momento no
   centro = 0,0368·q·a² = 0,0368 × 0,50 × 16 = 0,294 tf·m/m (Timoshenko e Woinowsky-Krieger,
   tabela 8: 0,0479 para ν = 0,3, dividido por 1 + ν); faixas cruzadas sem torção (cada direção
   leva q/2): q·a²/16 = 0,500 tf·m/m. Tendência: quanto maior o divisor de lajes, mais o momento
   central se aproxima do valor sem torção, e maior a flecha.

## 9. Riscos e dúvidas

- Opção "desprezar torção" × divisor alto; valor máximo aceito (D-19 P12).
- Apoio de viga em viga no pórtico e na grelha (D-19 P8).
- A grelha do TQS e a futura malha do Estructo podem diferir: momentos de laje só com a mesma
  discretização (limitação no manifesto).
