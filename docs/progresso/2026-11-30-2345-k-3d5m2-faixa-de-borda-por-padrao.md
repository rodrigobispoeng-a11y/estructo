## 30/11/2026 — K.3d5m2: faixa de borda da nervurada por padrão (D-1079, D-1058)

- Item: K.3d5m2.
- O que mudou: `grelha_nervurada_faixa_borda` com padrão 1 (`estructo/criterios/catalogo/analise.py`). Fixture
  `nervurada_linhas_no_intereixo` em `tests/conftest.py` (como a da D-1056) e o critério 0 no projeto dos testes com
  fixture de módulo: os 14 testes escritos para as linhas no intereixo continuam com os mesmos oráculos.
- `tests/test_grelha_bordas_s5d5.py`: o teste do padrão passa a conferir a faixa; o de linhas no intereixo usa o
  critério 0.
- Testes: os de nervurada, laje lisa, lajes, critérios e edifício de teste fora da interface passaram aqui; os de
  janela Qt caem neste ambiente, como na main.
