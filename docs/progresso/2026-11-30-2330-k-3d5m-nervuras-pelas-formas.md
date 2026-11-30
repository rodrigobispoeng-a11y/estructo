## 30/11/2026 — K.3d5m: detalhamento da nervurada pelos eixos das fôrmas (D-1079)

- Item: K.3d5m (pendência da D-1058, para ligar a faixa de borda da nervurada por padrão).
- O que mudou: `estructo/lajes/nervurada.py`: `eixos_das_nervuras` (centro do vazio ± meio intereixo) e, em
  `dimensionar`, as linhas da grelha fora da nervura de fora vão para ela (momento, cortante, perfil e largura).
- Teste: `tests/test_nervurada_eixos_da_forma_k3d5m.py` (eixos à mão; barras nos eixos com o critério 0 e 1; Md da
  nervura de borda = soma de m·largura das linhas da faixa). Falha sem a mudança.
- Com o padrão atual (0) nada muda. Pendência: K.3d5m2 (padrão 1).
