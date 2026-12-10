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
