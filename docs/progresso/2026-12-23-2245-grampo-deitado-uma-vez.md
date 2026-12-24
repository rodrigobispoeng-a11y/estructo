## 23/12/2026 — Pilares: o grampo deitado sai e conta uma vez

- **Erro:** no pilar retangular com grampo na direção da maior dimensão da seção, o croqui do grampo saía duas vezes (deitado e em pé) e a tabela de
  ferros somava os dois. Num 50 × 60 de 3 m, com um grampo de 54 cm por camada, a tabela dava 40 em vez de 20. O cálculo da armadura estava certo.
- **Correção:** `pilar_detalhe._grupo_secao` tira da lista dos grampos em pé os que já saíram deitados.
- **Onde aparece:** a tabela e o resumo de aço das folhas de pilares já geradas mudam ao refazer o detalhe.
- **Testes:** 1381 passaram (os 136 arquivos que usam o detalhe de pilares ou a relação de ferros).
