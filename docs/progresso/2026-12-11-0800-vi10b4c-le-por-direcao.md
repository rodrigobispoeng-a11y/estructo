## 11/12/2026 — VI.10b4c ℓe por direção e lance com λ > 90 pelo método geral (C5, pilares leves da OBRA-3)

- Causa dos pilares leves da OBRA-3 R02 (P9, P13, P20): o TQS mede o ℓe de cada direção entre os eixos dos elementos
  que travam o pilar naquela direção (PILAR\INICIA.LST, HVx/HVy, DFSx/DFSy, FLAMB); o Estructo usava o lance de piso a
  piso nas duas. P9/P13: ℓe 7,62 m (λ 138,9) contra 3,45; P20: 4,33 (viga 88 cm acima do Superior).
- `travamento_pilar.eixos_de_travamento` e `comprimentos_por_direcao` (D-1841, critério `pilares_le_por_direcao`, padrão
  sim): viga encostada a até 45° da direção ou laje encostada travam; planta sem viga nem laje trava no próprio nível;
  ℓ nunca menor que o lance de piso a piso.
- Lance retangular com λ > 90 vai inteiro ao método geral do lance (D-1842; antes saía recusado), como o PMETOGEL do
  TQS: ℓe entre travamentos, M1d,mín só na envoltória, fluência pelo diagrama alongado com φef = φ·Msg/Md por barra
  (critério `pilares_coeficiente_fluencia`, padrão 2,5), malha de 8 elementos.
- OBRA-3 inteira (antes → depois, cm²): P9 3,14 → 9,42 (TQS 7,36 a 7,9), P13 → 6,28 a 7,85, P20 4,71 → 22,09 (TQS
  12,06; governa o γn × N antes da 2ª ordem da D-300), P21 no Superior recusado (N 60 % maior que no TQS). Nenhum lance
  com menos aço.
- Testes: `tests/test_le_por_direcao_d1841.py` (oráculos à mão, 11 casos); `test_pilar_opcoes` (+2 critérios) e
  `test_travamento_pilar` (ℓ de piso a piso explícito).
- Pendências: P16 pesado (M1 do pórtico no topo 160 kN·m contra ~3 do TQS), N do P21/P16 diferente do TQS, γn no método
  geral (cartão), φ da obra, desempenho (P20: ~20 min por lance com todos os arranjos).
