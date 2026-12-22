## 15/12/2026 — VI.11z4 carga distribuída da viga fora do trecho rígido também na grelha (D-2325)

- Grelha: a D-2238 passa a valer como no pórtico. A densidade da carga distribuída da viga usa o eixo físico da viga
  inteira (o trecho rígido da grelha é um elo à parte, fora das barras da viga), e não só a soma dos trechos
  deformáveis, que devolvia ao vão a carga do pilar.
- Obra-padrão, grelha do Tipo, caso Permanente: carga das vigas 30,0 → 28,55 tf (= FOR0005M.GRE do TQS).
- Teste novo `tests/test_carga_viga_sem_rigido_grelha_d2325.py`.
