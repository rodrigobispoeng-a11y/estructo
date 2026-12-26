## 22/11/2026 12h40 — Lajes S.5: treliçada na grelha pelos blocos e shaft cortando vigotas

Pedidos do Eng. Rodrigo (22/11/2026 12h13 Cuiabá): «ver uma laje treliçada com abertura interrompendo vigotas» e,
no cartão de decisão, «Treliçada na grelha (S.5)».

- `cargas/somatorios.py`: peso próprio da treliçada com blocos = maciça − volume dos blocos (oráculo: L1 18,848 kN).
- `analitico/grelha.py`: uma linha por vigota nas posições dos blocos; nervuras transversais do shaft como barras
  retangulares 0,10 × h no comprimento delas.
- `modelo/enchimentos.py`: `nervuras_das_aberturas_da_laje` (as mesmas nervuras da última distribuição).
- `lajes/trelicada.py`: `trechos_das_vigotas` (vigota cortada vira duas, apoio de metade da nervura); tipos por
  armação e por apoio + vão + apoio; `TipoVigota.inicios`.
- Desenho: shaft com X na planta das lajes; nervuras e vigotas cortadas na positiva; nome da laje fora do shaft.
- Testes: 4 novos em `tests/test_fatia_laje_trelicada.py` (oráculos à mão); suíte completa local verde (6390).
- Hipóteses na D-447 (itens 1, 5, 6 e 7). Pendente: armadura da nervura transversal do shaft.
