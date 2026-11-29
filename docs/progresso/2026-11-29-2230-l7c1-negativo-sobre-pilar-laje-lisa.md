## 29/11/2026 — L.7c1 negativo sobre os pilares internos da laje lisa maciça

Thread «Corrigir negativos das lajes contra o TQS» (D-1030: lajes −19 % de aço no edifício de teste).

Achado da separação por posição (Tipo, kg, TQS × Estructo): positivos 839 × 731; continuidade 478 + 22 (V9) × 525;
borda 258 × 103. A continuidade já empata em peso (barras mais curtas, 300 × 400 cm, mas mais densas); a diferença real
é a borda e, no edifício todo, a laje lisa do Piso 1 sem negativo nas linhas dos pilares (−1250 kg).

O que mudou:
- `estructo/lajes/lisa.py`: pilares internos sem viga no painel maciço, faixas de arranjo constante na linha de cada
  pilar com o momento médio da grelha, comprimento do momento nulo + al + ℓb no comprimento padrão (hipóteses na
  D-1031); posições retas com o papel novo «negativo sobre pilar» (`dimensionamento.NEGATIVA_PILAR`).
- `lajes.processamento`: a maciça com pilar interno ganha as faixas (`LajeProcessada.faixas_pilar`); memória
  (`lajes.memoria`) e planta negativa (`aplicacoes.laje_desenho`, faixa só na largura dela, como a região maciça).
- Critério novo `lajes_negativo_pilar_bitolas` (Lajes: dimensionamento), ø6,3 a ø20.
- `tools/edificio_teste_tqs.py` (o mesmo do ramo da ponte) para o teste de integração.
- Testes: `tests/test_laje_lisa_macica_l7c1.py` (oráculos à mão das faixas e do comprimento; Piso 1 do edifício de
  teste).

Resultado: Piso 1 2450 → 3240 kg (TQS 3663). Pendências: borda (espera o momento da grelha do TQS pela ponte),
comprimento da continuidade (cartão: ¼ do vão + ℓb como o TQS), punção da lisa maciça com ρ pelas barras (L.7c2).
