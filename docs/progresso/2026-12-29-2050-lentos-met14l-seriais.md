## 29/12/2026 — CI: lentos do MET.14l rodam seriais

- As quatro rodadas «lentos e seriais» da main em 29/12 caíram no notebook por falta de memória. Foram MemoryError em
  `estructo/mef/nao_linear.py` e «access violation» ao montar a janela em `test_varredura_comandos`. Duas delas
  ficaram travadas até o limite de 210 min.
- Causa provável: o #2950 levou os seis testes do MET.14l, que chegam a 3,9 GB cada, para os lentos. Lá eles rodam
  com `-n 3`, e três ao mesmo tempo passam da memória do notebook.
- Mudança: os seis entram também em `TESTES_SERIAIS` (`tests/conftest.py`). Assim rodam no passo «lento and serial»,
  um arquivo por processo, depois dos lentos em paralelo. Nenhum teste deixa de rodar, e nenhum oráculo ou tolerância
  muda.
- Pendência: conferir a próxima rodada de lentos da main.
