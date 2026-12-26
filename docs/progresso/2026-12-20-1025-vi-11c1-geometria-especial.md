## 20/12/2026 — VI.11c1: modelo-padrão de geometria especial × TQS V25 (1º placar, pilar girado e laje no pilar)

- `tools/obra_padrao_geo_tqs.py`: modelo de validação com pilares girados (P2 30°, P7 45°, P11 60°), laje lisa
  nervurada (Atex 610 N125 H 25) com capitéis maciços de 1,80 nos internos, variação de seção de pilar (internos
  30 × 60 → 30 × 40, P3 40 × 40 → 20 × 40, P5 25 × 50 → 25 × 30) e de viga por trecho (V5 do Tipo 20 × 60 no vão
  central, V1 15 × 40 no 1º vão), sapatas isoladas giradas com os pilares, vento da obra-padrão. Teste
  `tests/test_obra_padrao_geo_vi11c.py` (casos presentes e levados pela ponte sem aviso).
- TQS V25 do notebook (ponte, `--tudo --limpos`): a fôrma encostada no P2 girado parava o FXEXTME no Piso 1; com as
  fôrmas a 5 cm das faces processou inteiro em 2,5 min (D-2367).
- 1º placar: equilíbrio 8/8, γz 4/4, reações 117/124, esforços 619/744, aço necessário 250/260.
- D-2367 (a): pilar retangular girado comparado nos eixos da seção, como a CARPIL (`comparar_pilares`); oráculo à mão
  no teste da D-2301. Esforços 619 → 647.
- D-2367 (b): com a malha dentro do pilar (D-2125) e a D-2124 ligadas, a face vai ao apoio da viga que já está no
  centroide (um apoio só, nó 376 do TQS); antes, dois apoios coincidentes. Teste
  `tests/test_grelha_apoio_viga_no_centroide_d2367.py` (caso à mão; falha sem a correção). Critérios continuam
  desligados por padrão (cartão ao Eng. Rodrigo para ligar: a obra-padrão principal não muda, placar 66).
- Roteiro `tools/bench/vinculos_grelha_regiao.py` (vínculos e barras da grelha numa região).
- Pendências (fila da VI.11c): linha que corta o canto do pilar girado, linha do centro da célula maciça junto dele,
  momentos do lance 1 na laje lisa.
