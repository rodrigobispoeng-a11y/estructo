## 24/12/2026 — AUD: fissuração e flecha das vigas com a bitola real das barras

Leitura linha a linha dos módulos de cálculo (pedido do Eng. Rodrigo de 24/12). Erro achado em `estructo/vigas`:

- **Fissuração:** com a bitola escolhida por seção (D-1030, o padrão), a verificação contava as barras principais e
  usava a área da `phi_long` do V.5 (16 mm). 4 ø12,5 (4,91 cm²) entravam como 4 ø16 (8,04 cm²) e o wk saía menor que o
  real: no caso do teste, 0,125 mm no lugar de 0,185 mm (contra a segurança).
- **Flecha:** a grelha não linear (Branson) usava a mesma conta, com mais rigidez do que a viga tem. Na armação importada
  do TQS, que não marca o MRd das barras, a armadura entrava zerada.

Agora as duas contas leem as barras por `fissuracao.bitolas_tracionadas`, cada uma com a bitola dela, e o CG pelo arranjo
com as bitolas misturadas (`armadura_de_bitolas`, D-1790). A armação e os desenhos não mudam; mudam o wk, a flecha e os
avisos deles, que podem aparecer em vigas que antes passavam.

**Testes:** `tests/test_vigas_servico_bitola_real_aud.py` (3, conta à mão no teste). Os 106 arquivos de teste que citam
flecha ou fissuração: 1.423 passaram, sem mudar nenhum valor esperado.

**Pendência:** nenhuma.
