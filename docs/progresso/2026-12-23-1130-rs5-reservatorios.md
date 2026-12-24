## 23/12/2026 — RS.1 a RS.5: reservatórios enterrados, semienterrados, apoiados e suspensos

- **Cálculo (RS.1):** o motor das piscinas ganhou tampa, células que enchem e esvaziam separadas, sobrecargas, paredes como viga-parede e o
  reservatório suspenso; modelos prontos com uma ou mais células.
- **Detalhamento (RS.2):** uma folha por parede, as fôrmas e as plantas do fundo e da tampa, com as formas do desenho-exemplo.
- **Calculadora (RS.3) e modelador (RS.4):** o mesmo reservatório na calculadora, na planta, no 3D, no processamento global e no editor de
  armaduras; a barra trocada no editor vale no próximo cálculo e a folha editada é preservada e marcada quando o cálculo muda.
- **Comparação (RS.5):** cinco reservatórios rodados no programa de referência. Placas sem torção e momento no eixo do encontro (D-2689),
  tabela de alojamento (D-2688), formas (D-2686), barras da tampa cortadas nas aberturas e detalhe do reforço (D-2687). Paredes e
  vigas-parede iguais nos cinco; fundo em quatro; tampa inferior nos cinco; a tampa superior sai com um pouco mais de aço em quatro.
- **Edifício:** o fundo no solo não carrega mais as vigas do pavimento nem entra no somatório.
- **Testes:** `tests/test_reservatorio_rs1.py`, `rs2`, `rs3_calculadora` e `rs5_grelha`.
- **Roteiros:** `tools/tqs_ponte/reservatorios_no_tqs.py` e `tools/bench/reservatorio_tqs.py`.
- **Pedido do Eng. Rodrigo (24/12):** plantas de armadura do fundo e da tampa em 1:25 (antes 1:50).
- **Pendências:** nenhuma; ok visual do Eng. Rodrigo em 24/12/2026.
