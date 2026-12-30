## 30/12/2026 — CI: lentos da main com dois processos

- Nenhuma rodada «lentos e seriais» da main passou desde 28/12 17h. Todas caíram por falta de memória no notebook:
  MemoryError no MEF, «access violation» em `test_varredura_comandos` e na miniatura 3D, e rodadas travadas até o
  limite de 210 min. O #2967 (MET.14l seriais) não bastou: a rodada das 23h22 caiu do mesmo jeito.
- Medida no Linux (15 GB, `-n 4`, `-m "lento and not serial"`): cada processo chega a 4–5 GB nos testes de MEF da
  metálica (met9aa, met9z, met28n, met28r, met28s, ligacao_casos_cype, ligacao_mef), e o kernel matou processos por
  falta de memória.
- Mudança: o passo dos lentos usa `PYTEST_N_LENTOS`, que vale 2 por padrão (antes eram 3). O valor pode ser ajustado
  na variável do repositório. As rodadas que passaram levavam de 30 a 50 min com 3 processos, então com 2 devem
  caber nos 210 min.
- Nenhum teste deixa de rodar, e nenhum oráculo ou tolerância muda.
- Pendência: conferir a próxima rodada de lentos. Se a memória ainda faltar, ver se algum desses testes retém memória
  entre um caso e outro.
