## 10/12/2026 — VI.3d: bloco que falta junto do pilar que nasce na treliçada vira região maciça (D-1413)

- `estructo/lajes/trelicada.py`: `macicos_dos_enchimentos` (buraco no meio da coluna de blocos, coberto pelas colunas
  vizinhas: longitudinais retangulares como as justapostas, transversais nas faixas do buraco cortadas pelo pilar).
- `estructo/analitico/grelha.py`: as longitudinais entram com limite e seção retangular; a vigota vizinha guarda a T
  inteira; o travamento da D-1280 do buraco dá lugar às transversais do maciço. Critério
  `grelha_trelicada_macico_do_buraco` (padrão 1).
- Teste `tests/test_grelha_trelicada_macico_vi3d.py` (oráculo à mão).
- OBRA-10 (Modelo VI, base dos P302–P307 / TQS): 0,89 0,94 0,75 0,81 1,01 0,75 → 1,10 1,03 0,86 1,18 1,14 0,90.
  Pendência: o TQS só faz o maciço na L305, não na L302 (D-1413).
