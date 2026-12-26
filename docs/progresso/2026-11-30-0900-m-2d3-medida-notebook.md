## 30/11/2026 — M.2d3 medida no notebook depois das otimizações

Medida A/B no notebook do Eng. Rodrigo (hardware de referência), com `tools/medir_latencia_mcp.py --repeticoes 30`,
em worktrees temporárias, na ordem A, B, A, B. Não havia CI nem pytest rodando em nenhuma rodada, e a memória
disponível ficou entre 2,6 e 3,3 GB.

- A = 9a6adb6b (antes das otimizações).
- B = main 6be22d07 (já com o #849: cores da planta por redesenho e `trechos_do_pilar` memorizado).

Pela tela (mediana / p95 / máximo, em ms; duas rodadas de cada):

| chamada | A | B |
|---|---|---|
| listar_pavimentos | 4,9–5,1 / 6,2–6,3 / ≤ 7,0 | 5,0–5,2 / 6,4–7,2 / ≤ 7,8 |
| consistencia | 14,2–15,3 / 18,8–19,4 / ≤ 22,4 | 10,0–10,3 / 12,6–14,0 / ≤ 14,7 |
| criar_volumetria | 135,7–136,3 / 153–156 / ≤ 159 | **87,8–88,0** / 105–116 / ≤ 168 |
| mover | 130,4–132,2 / 144–145 / ≤ 163 | **87,2–88,5** / 96–106 / ≤ 116 |

Sem tela, criar_volumetria: de 17,4–18,5 para 8,7–9,2 ms de mediana.

Com as otimizações, criar e mover pela tela ficam um terço mais rápidos, e a mediana fica abaixo dos 100 ms. O p95 e
alguns picos isolados ainda passam um pouco disso (até 116 ms no p95 e 168 ms no máximo). A condição de revisão do
ADR-0008 trata da passagem para o thread da interface, que custa uns 13 ms. O resto é a mesma validação e o mesmo
redesenho que uma edição à mão faz. A condição não é acionada, e o M.2d3 fica concluído. Os números da noite de
29/11 (222 ms) estavam inflados pelo CI e pela falta de memória.

Observação: na primeira tentativa da terceira rodada (commit A), a tela parou de atender depois de 8 chamadas.
As demais chamadas deram «o Estructo não respondeu a tempo; nada foi feito», e a repetição logo depois correu
normal. A causa não foi achada (sem CI, com 2,9 GB disponíveis). Fica como pendência: observar se isso se repete
com a main e, se repetir, perfilar o despachante.
