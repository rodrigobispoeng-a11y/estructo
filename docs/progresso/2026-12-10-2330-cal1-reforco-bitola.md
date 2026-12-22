## 10/12/2026 — CAL.1 calibração do detalhamento: reforço com a bitola de menor área (D-1730)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.1.
- Medição: OBRA-2 importada e processada na nuvem; armação do Estructo × a do TQS por viga e por papel da barra
  (scripts da thread, fora do repositório). Vigas +16 % sobre o TQS; maiores blocos: reforço em ø16 fixo (515 kg),
  estribos do desnível de laje pela mínima da laje (D-1167, +112 kg), porta-estribos fora da conta da capacidade
  (+105 kg) e estribos ø5 c/3 a c/5 na torção (inexequível, sem diferença de peso).
- Mudou: `vigas.armacao.armar_viga`, o reforço da V.6b escolhe a bitola entre as `bitolas_flexao` (D-1730).
  OBRA-2: vigas 4 527 → 4 286 kg.
- Teste: `tests/test_reforco_bitola_d1730.py` (balanço de 1,5 m, MRd de 2 ø10 à mão = 31,0 ≥ 27 kN·m).
- Pendências: ok visual; demais ajustes vão ao Eng. Rodrigo em cartão (porta-estribos na capacidade, mínima do
  desnível, espaçamento mínimo do estribo na torção, leitura do m_d do desnível em rampa na V128/V129 da OBRA-2).
- (23h50 UTC) D-1731: espaçamento mínimo dos estribos (critério `vigas_estribo_s_minimo`, 7 cm; abaixo, sobe a
  bitola). Teste `tests/test_estribo_s_minimo_d1731.py` (Vsd = 300 kN em 20/50: ø5 c/2,5 → ø8 c/7,5, à mão).
- (00h10 UTC) D-1732: porta-estribos ancorados entram no MRd da face (critério `vigas_porta_estribos_na_capacidade`),
  pela fração ancorada a partir da ponta. OBRA-2: vigas 4 286 → 4 145 kg. Teste
  `tests/test_porta_estribos_capacidade_d1732.py` (ℓb de ø10 em C25 à mão = 37,7 cm).
- D-1733 (Eng. Rodrigo, cartão de 10/12): viga de desnível com só a As calculada do negativo da laje no ramo do
  estribo; critério `vigas_desnivel_laje_minima` passa a desligado por padrão (era a hipótese conservadora da D-1167).
