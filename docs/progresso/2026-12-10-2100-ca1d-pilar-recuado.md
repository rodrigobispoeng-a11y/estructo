## 10/12/2026 — CA.1d face de pilar recuada atrás de um degrau da frente

- Regra R13 (D-1488) em `cotagem_cadeias.envoltoria`: o degrau mais de 1 m à frente da face de pilar mais perto dele
  fica, e essa face sai. OBRA-1 Térreo de baixo: «296 14 17 25 393 25» → «296 31 25 393 25» (entrega «296 31 443»).
- Teste com oráculo à mão em `tests/test_cotagem_cadeias_ca1.py`.
- Nas 9 obras, 13 cadeias externas mudaram, quase todas perdendo trechos miúdos; números sobre números seguem em 0.
- Pendente: a entrega não marca a largura dos pilares redondos na ponta da viga da frente (BC2, BC3); um caso só,
  fica para quando houver outro exemplo.
