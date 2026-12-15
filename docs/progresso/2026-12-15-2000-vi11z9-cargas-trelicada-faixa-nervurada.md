## 15/12/2026 20h00 — VI.11z9: carga da treliçada pela seção (D-2332) e faixa de borda da nervurada no vazio médio (D-2333)

- Item: validação da obra-padrão (VI.11), reações do Piso 2 (V3 no P6, V4 no P5).
- Mudou: `cargas._larguras_da_malha` dá à treliçada a largura de carga da seção de cada barra (vigota: a mesa; faixa,
  nervura e transversal de borda: o b), fator único por laje (`cargas_trelicada_pela_malha`, padrão sim). Na grelha, a
  faixa de borda da nervurada vai ao vazio na largura média (`grelha_nervurada_faixa_borda_vazio_medio`, padrão 1).
  Fixtures `faixa_nervurada_na_base_antes_d2333` e `..._modulo_...` para os oráculos antigos (sem mudar oráculo).
- Placar 40 (`obra-padrao/placar40`): vigas esforços 568 → 569, pilares esforços verticais 503 → 506/508, VTN 493 →
  497/500, reações 254/268 (D-1880 263, igual); V4 P5 7,9 → 7,0 %, V9 P16 R máx 5,3 → 4,7 %, V3 P6 3,8 → 5,1 %.
- Pendências: V3 P6 piora porque falta a transversal de borda de 0,025 (entre a face da V3 e o canto do P6) até a face
  do P6 com G11 (TQS: 0,107 tf acidental nesse apoio; o Estructo põe na V3). PP e permanente da nervurada L9 no .GRE
  não seguem a largura tributária (D-2333, «também medido»).
