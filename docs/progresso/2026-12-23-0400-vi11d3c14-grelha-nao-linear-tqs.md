## 23/12/2026 — VI.11d3c14: grelha não linear das flechas como a do TQS (D-2605)

- **Rodada no TQS:** grelha não linear completa do EST-OP-CARGAS-16B (12 incrementos). Com o mesmo aço, a flecha final do Tipo 1 do
  Estructo saía de 29 a 61 % maior.
- **O que mudou:** opção «Incrementos como o TQS», agora o padrão de `grelha_nl_metodo`: 12 incrementos iguais sem iterar, α pelo número do
  incremento, seção homogeneizada no estádio I, expoente 4 na barra e a borda da laje maciça com a seção cheia. Os 8 painéis ficam a até
  1,5 % do TQS (13,21 contra 13,41 mm no maior).
- **Efeito nas obras:** as flechas das vigas e das lajes diminuem e a frequência da verificação de vibração sobe. Os métodos anteriores
  continuam como opção.
- **Testes:** `tests/test_grelha_nl_incrementos_tqs_d2605.py`. Os oráculos escritos com o método da D-821 rodam com o padrão de antes, sem
  mudar o oráculo.
- **Roteiro:** `tools/bench/flecha_fissurada_cargas.py`; formato dos arquivos em `docs/inventario/TQS-GRELHA-NL.md`.
- **Pendências:** nervuradas, treliçadas, capitéis e T com a mesa tracionada, sem caso conferido (D-2605).
