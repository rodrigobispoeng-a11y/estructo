## 10/12/2026 — TR.4: negativo da treliçada na faixa maciça junto da viga (D-1435)

- Cada linha da grelha confere o negativo com a largura de concreto embaixo da faixa dela (`largura_comprimida`): a
  faixa maciça da face até a primeira fileira é maciça, não a nervura de 9 cm. RAQUEL 02-SUPERIOR L111 e FERNANDO
  Superior L203 dimensionam.
- RAQUEL e WELINGTON reimportados e emitidos no lote (V901 e V102 entram com a TR.3): RAQUEL 11 de 11 treliçadas no
  02-SUPERIOR (14 de 15 antes desta fatia, 15 de 15 com ela), WELINGTON 10 de 10.
- Censo (processar_pavimento nos .estr do lote): FERNANDO Superior 7 de 10 (falta L202 borda livre, L210, L211), OBRA-2
  Cobertura 13 de 17 (L107, L114, L115, L112 borda livre).
- Ficam recusadas as que têm negativo 2 a 8× o da grelha do TQS no mesmo apoio (D-1436, aberta): OBRA-2 L107/L114/L115
  (beiral com a V142 na ponta) e FERNANDO L210/L211. Próxima fatia TR.4b.
- Testes: `tests/test_trelicada_negativo_faixa_macica_tr4.py` (4); treliçadas, recortadas, chanfros e TR.3 passam.
