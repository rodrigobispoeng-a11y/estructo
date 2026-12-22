## 20/12/2026 — VI.11c2b1: linha da laje que corta o canto do pilar girado (D-2369)

- Grelha: critério novo `grelha_laje_corta_canto_pilar` (padrão 1; `Grelha._canto_do_pilar_no_toco` e
  `linha_de_laje`). A linha que, entre a face e o eixo da viga, corta o canto de um pilar apoia nele como o TQS V25:
  nó na face de saída com RIGID ao centro, ponta G13 de 1 cm, nó da viga (a menos de 1 cm da face de entrada) com
  RIGID ao centro, sem o toco do G12.
- Transferência (`transferencia._transferir_grelha`): o elo do nó da viga (motivo `laje_canto_pilar_no_da_viga`) não
  junta o nó ao corpo do pilar; a viga recebe o salto do cortante dela (equilíbrio do nó) e o pilar o contrário.
- Teste: `tests/test_grelha_laje_corta_canto_pilar_d2369.py` (caso à mão com a geometria do P2, cantos calculados no
  docstring; oráculo: barras 1015, 1016, 1017 e 1029 do FOR0003M.GRE).
- Medido no modelo de geometria: V1 do Piso 1, reação no P2 75 % → 10 %, vão 2 Vk esq. 412 % → 46 %, Mk− esq.
  161 % → 20 %; esforços 649/744. Obra-padrão principal: grelhas iguais. Testes de grelha, transferência, Modelo VI e
  critérios: todos passam.
- Pendências: linha x = 5,952 do centro da célula sem fôrma no P2 (D-1941, critério desligado por padrão); nó junto da
  face do P3; as 12 linhas da meta apertada.
