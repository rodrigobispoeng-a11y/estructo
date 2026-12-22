## 16/12/2026 — GR.7 Lajes dos pisos auxiliares no desenho da grelha

- Regra lida na configuração do editor de grelhas do TQS V26 (C:\TQSW\SUPORTE\FORMAS\PARGRE.DAT e PARGRE.COR, só
  leitura; o texto não entra no repositório): barras de laje do piso auxiliar k nos níveis 51…61, rígidas geradas
  62…72, plastificação 73…83; laje inclinada 84/85/86; laje em balanço 240.
- Conferida nos GRE####.DWG com o FOR####M.GRE (`tools/bench/niveis_lajes_gre.py`, rodado no notebook só lendo):
  modelo-padrão Tipo com os pisos 1 e 2 em 51/52 (rígidas 62/63, plastificadas 73/74); duas obras reais com 52 e 53.
  As lajes do piso do pavimento ficam no 233 em qualquer espessura (h .10 a .20 no mesmo nível).
- `desenho_grelha.niveis_do_piso`, `montar(..., piso_auxiliar)`, `desenho_do_pavimento` junta as grelhas dos pisos
  auxiliares (`grelha.niveis_da_planta`); níveis 51–83 com nome e cor do PARGRE.COR.
- Teste: tests/test_desenho_grelha_gr7.py. Captura: tools/bench/capturar_gr7.py.
- Fila GR.8: balanço (240) e inclinada (84/85/86). Pendência: ok visual do Eng. Rodrigo.
