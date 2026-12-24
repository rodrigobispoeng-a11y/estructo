## 24/12/2026 — GD.27: os cortes da OBRA-7 abrem na meta, com 500 MB a menos de memória

- **Problema:** na OBRA-7 os cortes do edifício abriam em 0,52 a 0,67 s (meta: P95 de 0,3 s). O preparo das folhas para em 80 % do
  limite de memória dos desenhos prontos, e a obra o atingia antes de chegar aos cortes. A conta desse limite também estava
  errada: 549 MB de conta eram 1,08 GB de verdade.
- **Memória** (`desenho_vista.Molde`): depois da receita das cópias, os itens do Qt do molde são soltos, e todos os traços iguais
  do desenho dividem a mesma caneta e o mesmo pincel (333 mil traços, 29 canetas e 11 pincéis). Os 539 desenhos da OBRA-7
  passam de 1,08 para 0,57 GB, e a conta agora acerta.
- **Limite** de 600 para 900 MB da conta certa: o preparo vai até 720 MB, menos do que os ~950 MB que os 480 MB de antes ocupavam.
- **Carimbo e tarja** com duas cópias prontas: vão em toda folha, e a segunda folha aberta em seguida copiava na hora.
- **Medida** (nuvem, OBRA-7, abrir folha, pior caso): cortes 667 → 191 ms, fôrmas 630 → 375 ms (de 247 a 375), locação 0,32 a
  0,35 s, sem ganho. A medida de antes abria uma folha atrás da outra; a de agora espera as cópias voltarem (`PAUSA=1` em
  `tools/bench/abrir_folhas.py`). Sem a espera: cortes 196 ms, fôrmas até 514 ms.
- **Desenhos iguais:** 345 desenhos das duas obras, cada um pela cópia da hora e pela pronta, pixel a pixel, nenhum diferente.
- **A seguir:** as fôrmas grandes e a locação ainda passam de 0,3 s; a folha é pintada duas vezes ao abrir (~15 a 55 ms).
- **Testes:** `test_gd27_memoria_dos_moldes.py` (oráculo: os itens copiados um a um).
