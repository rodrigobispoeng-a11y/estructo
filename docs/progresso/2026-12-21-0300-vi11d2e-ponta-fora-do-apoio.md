# 21/12/2026 03h00 — VI.11d2e (parte 1): V7 do Piso 2 no P8 no comparador (D-2408)

- `comparar_vigas._pontas_rigidas`: no apoio interno, as pontas do trecho rígido do pórtico podem ficar até meia
  largura do apoio além das faces (pilar girado por lance: elo do lance de baixo, apoio do de cima). V7 Piso 2 no P8
  (TRANS-16) passa a ler Vk 80 × 79,4 e Mk 116 × 117,3 do TQS (antes 12 e 85). Teste
  `tests/test_comparar_vigas_ponta_fora_do_apoio_d2408.py` (oráculo à mão).
- `tools/bench/reacao_viga_no_pilar.py`: lê o edifício importado do TQS (`--pasta`) e mostra o diagrama junto do pilar
  (`--diagrama`).
- Pendências (VI.11d2e): R mín da Transição no TRANS-16 (combinações de vento), mínima da V5 Cob. no P8 (9,9 %),
  P17/P19 do Ático (17–21 %), placar de novo no notebook.
