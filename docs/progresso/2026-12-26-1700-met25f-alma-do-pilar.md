## 26/12/2026 — MET.25f: alma do pilar no nó

- O processamento dos perfis de aço verifica o cisalhamento da alma do pilar entre as mesas das vigas engastadas nele (NBR 8800:2024, 5.7.7; D-3417). O relatório «Perfis de
  aço» ganha o quadro «Alma dos pilares nos nós», e a Central, os avisos MET-06 (não atende) e MET-07 (sem verificação). O nó já dimensionado em «Ligações do projeto» fica
  com a conta da calculadora.
- A solda do enrijecedor traz também a largura e a espessura mínimas dele (5.7.9.5; D-3416).
- No pilar de altura variável, a borda do enrijecedor conta como encostada na mesa inclinada, com a garganta e a fresta que ela dá (D-3418). Antes a solda saía «Não verificada».
- Corrige o contorno do contato que perdia uma quina quando a chapa só tocava a borda da alma: a solda da alma perdia um dos cordões.

Testes: `tests/test_alma_do_pilar_met25f.py`, com as contas à mão.

Obras já processadas: processe de novo as «Estruturas metálicas» para ver a alma dos pilares.

Pendências: parcela da chapa de reforço (5.7.7.2) e do enrijecedor diagonal (5.7.7.3); resistência do próprio enrijecedor (5.7.9.1 e 5.7.9.4).

Tela aprovada pelo Eng. Rodrigo em 26/12/2026.
