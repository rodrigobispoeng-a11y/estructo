# CT-C2 — Calibrador do MULAXI (rigidez axial dos pilares)

Roteiro do E.8 (proposta, aguarda o Eng. Rodrigo). Convenções comuns: [README](README.md), seção 3.
Manifesto de rascunho: [manifestos/CT-C2-r01.manifesto.json](manifestos/CT-C2-r01.manifesto.json).
PLANEJAMENTO 19.4 ("pilar com MULAXI padrão e 1,0") e 6.5; mapa, seção 5 (CT-C2: PC-12).

## 1. Objetivo e nível

Documentar o efeito do **PC-12 (MULAXI)** no TQS: multiplicador da rigidez axial dos pilares nas
cargas verticais, que imita a sequência construtiva e reduz o efeito do encurtamento diferencial
dos pilares sobre as vigas. Um só par: **ref** (MULAXI padrão da V22) × **A** (MULAXI = 1,0).

Também confere a afirmação da fonte de que o MULAXI **não** age nos casos de vento (mapa, PC-12,
D-17 P1): os resultados de vento têm de ser iguais nas duas execuções.

VAL-03, domínio ELEM. A tríade com efeito incremental (Modelo VI, PC-03) fica **fora** deste par
(muda o modelo); proposta de caso próprio em D-19 P14.

## 2. Geometria

Edifício `CTC2`, Modelo IV, quatro pavimentos (Fundação 0,00; pavimentos 1 a 4 em +3,00, +6,00,
+9,00, +12,00). Sem laje. Pórtico plano de dois vãos.

| Elemento | Posição (cm) | Seção (cm) |
|---|---|---|
| P1, P2, P3 | (0, 0), (600, 0), (1200, 0), do térreo ao pavimento 4 | **40 na direção X × 20 na direção Y**, igual em todos os lances |
| V1 (cada pavimento) | P1–P2 | 15 × 50 |
| V2 (cada pavimento) | P2–P3 | 15 × 50 |

```
  pav 4  +==========+==========+   +12,00      q = 2,00 tf/m em todas as vigas
  pav 3  +==========+==========+    +9,00
  pav 2  +==========+==========+    +6,00      P2 (central) recebe ~2,5 vezes a carga de P1:
  pav 1  +==========+==========+    +3,00      encurta mais que P1 e P3 (efeito do MULAXI)
         P1        P2         P3
        ////      ////       ////    0,00
         <- 6,00 -><- 6,00 ->
```

## 3. Materiais e cargas

C30, granito. Carga aplicada **q = 2,00 tf/m** em todas as vigas dos quatro pavimentos. Vento 0°
com a configuração do README 3.4 (aqui o vento é o do TQS, não a força concentrada: interessa o
caso de vento como o TQS o trata).

## 4. Configuração no TQS e execuções

Base: README 3.5 (OFFRIG desligado, flexibilização desligada, redutores do ELU 1,0, base
engastada), **exceto** o MULAXI:

| Execução (pasta) | PC-12 MULAXI | Demais |
|---|---|---|
| `CTC2-ref` | padrão da V22 (ler e registrar; fonte cita 3,0, a conferir) | README 3.5 |
| `CTC2-A` | **1,0** | iguais à ref |

Registrar também a opção de eliminar o MULAXI em carregamentos (nome exato a conferir, mapa PC-12),
como lida.

## 5. Passo a passo no TQS (palavras do agente; a conferir no TQS)

1. Criar `CTC2` com quatro pavimentos iguais de 3,00 m, Modelo IV, C30 granito, vento conforme
   README 3.4 (só 0°).
2. Critérios do README 3.5, **sem** mexer no MULAXI; ler o valor padrão.
3. Lançar os três pilares no pavimento 1 e repetir até o pavimento 4 (a conferir: pavimento tipo
   repetido ou quatro pavimentos lançados); vigas V1 e V2 em todos; carga de 2,00 tf/m em todas.
4. Processar → `CTC2-ref`.
5. Copiar a pasta para `CTC2-A`; MULAXI = 1,0; reprocessar.

## 6. Listagens a extrair

Das duas: pórtico ELU (normais por lance, momentos das vigas nos eixos dos pilares, reações), por
caso simples (PP, carga aplicada, vento 0°); pórtico ELS (deslocamentos verticais do topo dos
pilares na carga aplicada; deslocamentos horizontais no vento).

## 7. Grandezas comparadas

Para v ∈ {ref, a}:

| Id | Grandeza | Caso | Tolerância |
|---|---|---|---|
| v-n-soma-base | soma das normais na base | carga | TOL-REACG-F-ELEM |
| v-p2-n-base, v-p1-n-base | normal no lance do térreo de P2 e de P1 | carga | TOL-BARRA-F-ELEM |
| v-v-m-p2-pav4, v-v-m-p2-pav1 | momento negativo das vigas sobre P2, pavimentos 4 e 1 | carga | TOL-BARRA-M-ELEM |
| v-v-m-p1-pav4 | momento de V1 do pavimento 4 no eixo de P1 | carga | TOL-BARRA-M-ELEM |
| v-p2-uz-topo, v-p1-uz-topo | encurtamento acumulado no topo de P2 e de P1 (ELS) | carga | TOL-DESL-ELEM |
| v-ux-topo-vento | deslocamento X do pavimento 4 (ELS) | vento 0° | TOL-DESL-ELEM |
| v-p2-m-base-vento | momento na base de P2 | vento 0° | TOL-REACA-M-ELEM |

## 8. Oráculo manual e verificações

O pórtico de dois vãos e quatro pavimentos tem 36 graus de liberdade úteis: **sem forma fechada
curta**. Verificações exatas:

1. **Soma das normais na base**, carga aplicada: 2,00 × 12,00 × 4 = **96,00 tf** (carga de eixo a
   eixo) ou 2,00 × 2 × 5,60 × 4 = **89,60 tf** (de face a face; D-19 P7). Igual nas duas execuções
   (o MULAXI redistribui, não cria carga).
2. **Simetria**: P1 e P3 com normais iguais; vigas V1 e V2 espelhadas; deslocamentos verticais de
   P1 e P3 iguais.
3. **Vento**: se o MULAXI não age no vento, ref e A dão **o mesmo** deslocamento e o mesmo momento
   de base no caso de vento (diferença só de impressão). Diferença maior = achado sobre o TQS
   (corrige a linha PC-12 do mapa), não erro de comparação.
4. **Sentido do efeito**: com MULAXI maior que 1, o encurtamento do topo de P2 diminui
   (dividido aproximadamente pelo MULAXI, se as normais pouco mudarem) e a normal de P2 aumenta
   (aproxima-se da distribuição de viga contínua sobre apoios rígidos).

Referência para o sentido do efeito (estimativa, **não é oráculo**): com pilares axialmente
rígidos e vigas contínuas de dois vãos sobre apoios indeslocáveis, P2 receberia 1,25 × q × L = 15 tf
por pavimento (60 tf no térreo) e P1, 0,375 × q × L = 4,5 tf por pavimento (18 tf); a rigidez dos
pilares à flexão e o encurtamento diferencial afastam os valores dessa referência.

Reprodução no Estructo: a execução A (MULAXI 1,0) é reproduzível quando o solver existir; a ref
só depois de existir a política de rigidez axial (PLANEJAMENTO 6.5) — limitação no manifesto.

## 9. Riscos e dúvidas

- Valor padrão e alcance do MULAXI na V22 (D-17 P1).
- Tríade com efeito incremental (Modelo VI): caso separado (D-19 P14).
