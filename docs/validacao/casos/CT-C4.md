# CT-C4 — Calibrador de laje apoiada em pilar: apoio elástico e plastificação

Roteiro do E.8 (proposta, aguarda o Eng. Rodrigo). Convenções comuns: [README](README.md), seção 3.
Manifesto de rascunho: [manifestos/CT-C4-r01.manifesto.json](manifestos/CT-C4-r01.manifesto.json).
PLANEJAMENTO 19.4 ("laje apoiada em pilar com as opções de apoio") e 6.3; mapa, seção 5 (CT-C4:
PC-23 / PC-24 / PC-25).

## 1. Objetivo e nível

Laje lisa (sem vigas) de dois por dois painéis sobre nove pilares. Documenta, um de cada vez:

| Par | Muda só | Efeito esperado |
|---|---|---|
| ref × A | **PC-23/PC-24** apoio da laje no pilar (apoio elástico independente / forma de gerar o apoio): padrão × oposto | reação do pilar central × bordas; momentos negativos sobre pilares |
| ref × B | **PC-25** plastificação dos apoios sobre pilares: padrão × oposto | momento negativo → positivo |

VAL-03, domínio ELEM. Picos junto aos pilares ficam fora da tolerância (TOLERANCIAS R9):
compara-se por faixa.

## 2. Geometria

Edifício `CTC4`, **Modelo IV** (laje lisa no Modelo IV a confirmar; se a V22 exigir VI, usar VI
e registrar: D-19 P10), Fundação (0,00) e pavimento 1 (+3,00).

| Elemento | Posição (cm) | Seção (cm) |
|---|---|---|
| P1 a P9 | grade 3 × 3: x ∈ {0, 500, 1000}, y ∈ {0, 500, 1000}; P1 (0,0), P2 (500,0), P3 (1000,0), P4 (0,500), P5 (500,500), P6 (1000,500), P7 (0,1000), P8 (500,1000), P9 (1000,1000) | 30 × 30 |
| L1 | laje lisa de (−15, −15) a (1015, 1015): bordas alinhadas com as faces externas dos pilares; 10,30 × 10,30 m | h = **18 cm** |

```
   P7 +--+-----------+--+-----------+--+ P9
      |                                 |
      |      painel        painel       |       laje lisa h = 18 cm
   P4 +--+     o     P5 +--+     o     +--+ P6     carga acidental 0,30 tf/m²
      |         (centro do painel)      |
      |      painel        painel       |       o = ponto de flecha e momento positivo
   P1 +--+-----------+--+-----------+--+ P3
            5,00 m    P2     5,00 m
```

## 3. Materiais e cargas

C30, granito. Carga **acidental 0,30 tf/m²** em toda a laje. Sem vento.

## 4. Configuração no TQS e execuções

Base: README 3.5 (MULAXI 1,0; redutores do ELU 1,0; base engastada). Critérios de lajes planas no
padrão (malha PC-20, divisor de torção de lajes PC-22, modelo com pavimentos adjacentes PC-29):
**ler, registrar e manter iguais**.

| Execução (pasta) | PC-23/PC-24 apoio da laje no pilar | PC-25 plastificação sobre pilares |
|---|---|---|
| `CTC4-ref` | padrão | padrão |
| `CTC4-A` | **oposto** do padrão | padrão |
| `CTC4-B` | padrão | **oposto** do padrão |

## 5. Passo a passo no TQS (palavras do agente; a conferir no TQS)

1. Criar `CTC4` (um pavimento, pé-direito 3,00 m, Modelo IV, C30 granito, sem vento); critérios do
   README 3.5.
2. Lançar os nove pilares e a laje L1 (contorno de −15 a 1015 cm, 18 cm), sem vigas; definir como
   laje lisa/plana (a conferir no TQS o tipo de laje e se pede capitel ou faixa).
3. Carga acidental de 0,30 tf/m².
4. Ler os critérios de laje plana: apoio elástico independente (PC-23/24), plastificação sobre
   pilares (PC-25), malha (PC-20), divisor de torção (PC-22), pavimentos adjacentes (PC-29).
5. Processar → `CTC4-ref`; copiar e mudar só o parâmetro de cada variante; reprocessar.

## 6. Listagens a extrair

GREANA01.LST e as listagens de esforços por barra da grelha, deslocamentos nodais e reações nos
pilares, das três execuções. Se o TQS emitir momentos por faixa, essa listagem também.

## 7. Grandezas comparadas

Para v ∈ {ref, a, b}:

| Id | Grandeza | Tolerância |
|---|---|---|
| v-reac-soma | soma das reações dos 9 pilares | TOL-REACG-F-ELEM |
| v-reac-central | reação de P5 | TOL-REACA-F-ELEM |
| v-reac-borda | reação de P2 (= P4 = P6 = P8) | TOL-REACA-F-ELEM |
| v-reac-canto | reação de P1 (= P3 = P7 = P9) | TOL-REACA-F-ELEM |
| v-m-neg-p5 | momento negativo por largura na faixa X pelo eixo de P5 | TOL-LAJE-M-ELEM |
| v-m-pos-vao | momento positivo por largura no centro do painel P1-P2-P5-P4 | TOL-LAJE-M-ELEM |
| v-uz-painel | flecha no centro do painel | TOL-DESL-ELEM |

Momento por largura registrado como "força" (tf) no manifesto (D-18 P5). Faixa = largura a combinar
na aprovação (proposta: 1,00 m centrada no eixo, ou a largura das barras da grelha do TQS).

## 8. Oráculo manual e verificações

Laje lisa sobre apoios pontuais elásticos não tem forma fechada curta. Verificações exatas:

1. **Soma das reações**, carga acidental: 0,30 × 10,30² = **31,83 tf**, igual nas três execuções
   (as opções redistribuem, não criam carga). Se o TQS descontar a área dos pilares ou carregar só
   até os eixos (10,00 × 10,00 → 30,00 tf), anotar (D-19 P7).
2. **Simetria** (quatro eixos de simetria da planta): 4 × reação de canto + 4 × reação de borda +
   reação central = soma; cantos iguais entre si; bordas iguais entre si.
3. **Tendências** (sentido, não valor): apoio mais flexível no pilar (A, se o padrão for rígido)
   reduz o momento negativo sobre P5 e aumenta o positivo no painel e a flecha; a reação central
   tende a cair um pouco. Plastificação (B, se o padrão for sem) reduz o negativo sobre os pilares e
   aumenta o positivo; a soma das reações não muda.

Peso próprio (comparado à parte): 2,5 × 0,18 × 10,30² = 47,74 tf, a menos da convenção de volume
sobre os pilares.

## 9. Riscos e dúvidas

- Laje lisa em Modelo IV na V22 (D-19 P10).
- Nomes e valores padrão de PC-23, PC-24 e PC-25 (D-17 P1).
- O Estructo ainda não tem grelha de laje nem apoio calibrável (PLANEJAMENTO 6.3): o caso documenta
  o TQS até lá; limitação no manifesto.
