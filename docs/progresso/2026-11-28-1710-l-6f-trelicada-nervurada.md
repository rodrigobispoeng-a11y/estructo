## 28/11/2026 — L.6f: armadura real da treliçada e da nervurada na grelha não linear

`lajes.armadura_grelha`: nervurada com `por_nervura` barras por intereixo; treliçada com banzo inferior + adicional de
cada vigota (`_regioes_vigotas`); a camada de baixo passa a ser a 1ª posição inferior da armação (na nervurada as
camadas do dimensionamento são só os negativos). Sai o aviso NL1-TIPO. Testes à mão em
`tests/test_flechas_grelha_nl.py` (treliçada de duas lajes contínuas e nervurada 6 × 5 m dos testes das fatias).
