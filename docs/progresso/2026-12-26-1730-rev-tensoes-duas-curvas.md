## 26/12/2026 — REV: calculadora protendida, tensões com a variável negativa e com cada etapa

Os diagramas ELS-D, ELS-F e ELU-ATO mostravam só o primeiro caso, mas a verificação olha todos: na viga contínua, o item podia ficar vermelho
(«não atende» no apoio) com a curva da tela dentro do limite. Quando existe variável negativa entram as curvas «Q pos.» e «Q neg.»; com mais de uma
etapa de protensão, uma curva por etapa. Na viga biapoiada de uma etapa nada muda. Os valores na seção escolhida ficam um de cada lado da linha.

Testes: `tests/test_vpro_rev_telas.py`.
