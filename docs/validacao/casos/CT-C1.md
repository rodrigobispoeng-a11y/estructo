# CT-C1 — Calibrador da ligação viga–pilar: trecho rígido e flexibilização

Roteiro do E.8 (proposta, aguarda o Eng. Rodrigo). Convenções comuns: [README](README.md), seção 3.
Manifesto de rascunho: [manifestos/CT-C1-r01.manifesto.json](manifestos/CT-C1-r01.manifesto.json).
PLANEJAMENTO 19.4 ("viga–pilar com e sem flexibilização da ligação") e mapa
`parametros-calibracao.md`, seção 5 (CT-C1: PC-10 e PC-11, um de cada vez).

## 1. Objetivo e nível

Documentar, no TQS, o efeito de **dois** parâmetros de calibração da ligação viga–pilar, **um por
par de execuções**, num pórtico em que o efeito é grande (pilar largo, 60 cm no plano):

| Par | Muda só | Efeito esperado |
|---|---|---|
| ref × A | **PC-10** trecho rígido (OFFRIG): o valor padrão da V22 e o oposto | vão teórico, momentos no eixo × face, rigidez lateral |
| ref × B | **PC-11** flexibilização da ligação: o valor padrão e o oposto | engastamento da viga no pilar, momento positivo, deslocamento lateral |

VAL-03, domínio ELEM. Os oráculos de rigidez total (com e sem trecho rígido) estão na seção 8; a
flexibilização só tem limites (o valor da mola não é público).

## 2. Geometria

Edifício `CTC1`, Modelo IV, Fundação (0,00) e pavimento 1 (+3,00). Sem laje.

| Elemento | Posição (cm) | Seção (cm) |
|---|---|---|
| P1, P2 | (0, 0), (500, 0) | **60 na direção X × 20 na direção Y** |
| V1 | P1–P2 (5,00 m eixo a eixo; 4,40 m entre faces) | 15 × 50 |

```
        q = 2,00 tf/m
   H/2 ->+vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv+<- H/2   +3,00
   |  P1  |          V1 15x50          |  P2  |
   |60x20 |<-0,30->              <-0,30->|      |    h = 3,00
   |      |       L = 5,00 (eixos)     |      |
  //////                              //////        0,00
```

## 3. Materiais e cargas

C30, granito. Carga aplicada **q = 2,00 tf/m** em V1 (todo o comprimento). Força horizontal
**H = 1,00 tf** em +X (H/2 em cada topo, ou vento 0°: README 3.4).

## 4. Configuração no TQS e execuções

Base: tabela 3.5 do README (MULAXI 1,0; redutores do ELU 1,0; base engastada), **exceto** os dois
parâmetros do calibrador, que na execução ref ficam **no padrão da V22** (lido e registrado):

| Execução (pasta) | PC-10 OFFRIG | PC-11 flexibilização | Demais |
|---|---|---|---|
| `CTC1-ref` | padrão da V22 | padrão da V22 | README 3.5 |
| `CTC1-A` | **oposto** do padrão | padrão da V22 | iguais à ref |
| `CTC1-B` | padrão da V22 | **oposto** do padrão | iguais à ref |

Se um parâmetro não for liga/desliga (ex.: comprimento do trecho rígido ou valor de mola), a
variante usa o valor "neutro" (sem trecho rígido; ligação rígida) se o padrão já não for ele, ou
o valor padrão se a ref estiver no neutro. Registrar exatamente o que foi mudado.

## 5. Passo a passo no TQS (palavras do agente; a conferir no TQS)

1. Criar `CTC1` (um pavimento, pé-direito 3,00 m, Modelo IV, C30 granito); critérios do README 3.5
   **sem mexer** em OFFRIG e flexibilização.
2. Lançar P1 e P2 com 60 cm em X e V1 de centro a centro; carga de 2,00 tf/m; força horizontal.
3. Ler e anotar os valores padrão de OFFRIG e da flexibilização (nome, valor, caminho na tela).
4. Processar → `CTC1-ref`; guardar a pasta e as listagens.
5. Copiar a pasta para `CTC1-A`; inverter só o OFFRIG; reprocessar; guardar.
6. Copiar a pasta **ref** para `CTC1-B`; inverter só a flexibilização; reprocessar; guardar.
7. Conferir nas três que nada mais mudou (comparar os critérios listados, se o TQS emitir).

## 6. Listagens a extrair

Das três execuções: pórtico ELU (esforços nas extremidades e no meio de V1, nas extremidades de
P1; reações), pórtico ELS (deslocamentos). Se o TQS listar comprimentos de trecho rígido ou
valores de mola, essas listagens também.

## 7. Grandezas comparadas

Para cada execução v ∈ {ref, a, b} (ids `v-...` no manifesto):

| Id | Grandeza | Caso | Tolerância |
|---|---|---|---|
| v-v1-m-eixo | momento de V1 no eixo de P1 | carga | TOL-BARRA-M-ELEM |
| v-v1-m-face | momento de V1 na face de P1 (30 cm do eixo) | carga | TOL-BARRA-M-ELEM |
| v-v1-m-meio | momento de V1 no meio do vão | carga | TOL-BARRA-M-ELEM |
| v-p1-m-topo | momento em P1 no topo | carga | TOL-BARRA-M-ELEM |
| v-p1-m-base | momento na base de P1 | carga | TOL-REACA-M-ELEM |
| v-ux | deslocamento do topo (ELS) | H | TOL-DESL-ELEM |
| v-p1-m-base-h | momento na base de P1 | H | TOL-REACA-M-ELEM |

O efeito do parâmetro no TQS é a diferença ref × variante (registrada no relatório); a reprodução
no Estructo é a comparação de cada execução com o Estructo configurado igual.

## 8. Oráculo manual

Dados: L = 5,00; h = 3,00; Ic = 0,20 × 0,60³/12 = 3,6 × 10⁻³ m⁴; Ac = 0,12 m²;
Ib = 1,5625 × 10⁻³ m⁴; Ab = 0,075 m²; trecho rígido a = 0,30 m (meia largura do pilar, hipótese
D-19 P9) e trecho flexível l = L − 2a = 4,40 m. Linear, base engastada, MULAXI 1,0, E = Ecs
(deslocamento com Eci: × 0,875).

### 8.1 Carga vertical (simétrica)

Mesmo sistema 2 × 2 do CT-02 (seção 8.1, passo 2), com l no lugar de L nos termos da viga e o
momento de engastamento transportado ao eixo do pilar: FEM = q·l²/12 + q·l·a/2 + q·a²/2. Sem
trecho rígido, a = 0 e l = L. O momento na ponta do trecho flexível é q·l²/12 + 2·E·Ib·θ/l.

| Grandeza (tf·m) | Ligação rígida, sem trecho rígido | Ligação rígida, com trecho rígido a = 0,30 |
|---|---|---|
| Momento de V1 no eixo de P1 (= topo de P1) | **3,670** | **4,021** |
| Momento de V1 na face de P1 (x = 0,30 m) | **2,260** (transporte: 3,670 − 5,00 × 0,30 + 2,00 × 0,30²/2) | **2,611** (ponta do trecho flexível) |
| Momento de V1 no meio do vão | **2,580** | **2,229** |
| Momento na base de P1 | **1,763** | **1,941** |
| (barras axialmente rígidas, só para mostrar o efeito do empuxo) | 3,687 / 1,843 | 4,039 / 2,019 |

O empuxo da viga muda o momento de base em cerca de 4 % neste pórtico (pilar largo): o oráculo
**tem** de incluir a deformação axial da viga.

### 8.2 Força horizontal H = 1,00 tf (H/2 em cada topo)

Sistema 3 × 3 do CT-03 (seção 8.1, passo 2), com o trecho rígido: as pontas do trecho flexível
giram θ e se deslocam ±a·θ na vertical; a rigidez de rotação antissimétrica da viga passa de
6·E·Ib/L para 6·E·Ib/l·(1 + 2a/l)² (forma fechada para barras axialmente rígidas).

| Grandeza | Sem trecho rígido | Com trecho rígido a = 0,30 |
|---|---|---|
| Deslocamento do topo (mm, Ecs) | **0,248** | **0,219** |
| Momento na base de cada pilar (tf·m) | **1,044** | **0,980** |
| Momento no topo do pilar (tf·m) | **0,456** | **0,520** |
| Normal (tração em P1, compressão em P2) (tf) | **0,182** | **0,208** |

### 8.3 Flexibilização (par ref × B): limites exatos

A mola rotacional da ligação está entre "rígida" (k → ∞, colunas da seção 8.1) e "articulada"
(k → 0). Com a viga articulada nos pilares (sem trecho rígido): momento no meio = q·L²/8 =
**6,25 tf·m**, momento no pilar = 0. Para qualquer mola, o momento no meio do vão fica entre
2,580 (ou 2,229 com trecho rígido) e 6,25 tf·m, o momento no eixo entre 0 e 3,670 (4,021), e o
deslocamento lateral aumenta em relação à ligação rígida. Valores dentro desses limites
**não provam** nada sobre o valor da mola; servem para pegar erro de sinal ou de unidade.

### 8.4 Como ler o par

- Se o TQS ref coincidir com a coluna "sem trecho rígido", o OFFRIG padrão da V22 está desligado
  (ou o trecho é desprezível); se coincidir com a outra, está ligado com a = meia largura.
- Se a variante A ficar entre as duas colunas, o trecho rígido do TQS é menor que a meia largura
  (ou também atua no pilar): D-19 P9.

## 9. Riscos e dúvidas

- Comprimento do trecho rígido e se ele também existe no pilar, na altura da viga (D-19 P9).
- Valor da mola da flexibilização (PC-11; LEPMOL/REDMOL ou equivalentes no pórtico, padrão não
  encontrado): o Estructo ainda não tem esse parâmetro; a variante B fica como **documentação do
  efeito** no TQS até haver equivalente.
