## 29/11/2026 — T.1b3: o processamento global do Guilherme-Anna termina sem erro

- Pilar vinculado no solo em planta acima da mais baixa: G7 com o pé-direito da planta abaixo (D-794 item 4,
  medido no GREFOR.LST, 11 apoios).
- Grelha: a mudança de seção (D-411) dentro do pilar não gera nó (no ático, barra de 0,04 mm e pivô nulo em UZ;
  `tests/test_grelha_mudanca_no_pilar.py`).
- Pórtico: trecho flexível P1 com viga inclinada pelas cordas e trecho deformável curto todo flexível (D-795,
  hipóteses conservadoras; `tests/test_p1_tqs_t1b3.py`).
- Grelha: distância mínima ao contorno também com lado até 1° da linha (D-796; a V213 do térreo, 0,23°, deixava
  barras de laje de 2 mm e o resíduo travava a transferência; `tests/test_grelha_lado_quase_paralelo.py`).
- Revisão do T.1b2 (rodada 2 aprovada): pilar circular com o eixo fora do círculo bloqueia (K3-G7-CIRCULAR-FORA);
  teste com os números do GREFOR.LST do P13 em geometria sintética, KRX e KRY a 0,2 %.
- Resultado: `execucao_global.executar` (pórtico e vigas, 1 processo) em cerca de 14 min, sem erro.
- Pendências: confirmar D-795 e D-796 no TQS; próximos itens da Frente 9 (T.6b, T.6c, T.5N3f escadas).
