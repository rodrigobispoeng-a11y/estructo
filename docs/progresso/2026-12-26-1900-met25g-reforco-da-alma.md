## 26/12/2026 — MET.25g: reforço da alma do pilar

- A alma do pilar no nó soma a chapa de reforço (NBR 8800:2024, 5.7.7.2) e o enrijecedor diagonal (5.7.7.3) soldados nele (D-3419). O nó reforçado, que saía «Não verificado», sai «Atende» ou
  «Não atende». O reforço que a norma não deixa contar fica de fora, e o relatório «Perfis de aço» (coluna «Reforço na conta») e a Central dizem por quê.
- A solda do enrijecedor traz também a resistência dele à tração (5.7.9.1) e à compressão com a faixa da alma (5.7.9.4) e a altura mínima (D-3920). Enrijecedor de um lado só,
  onde a norma pede os dois, fica «Não verificado».
- Corrige a divisão da força da mesa quando cada lado do par está numa solda separada: antes, cada chapa levava a força inteira.

Testes: `tests/test_reforco_da_alma_met25g.py`, com as contas à mão.

Obras já processadas: processe de novo as «Estruturas metálicas».

Pendências: chapa de reforço com a borda na inclinação do pilar de altura variável; chapa de reforço contra a força localizada das mesas (5.7.6.4).

Tela aprovada pelo Eng. Rodrigo em 26/12/2026.
