## 10/12/2026 — VI.1 superelemento da laje (ADR-0016)

- `estructo/analitico/solver/superelemento.py`: `condensar(sub, ligacao)` faz a condensação estática (Guyan) do
  sub-problema nos nós de ligação (K_c, F_c em 6 GL por nó; GL inativo com linha nula) e `recuperar` devolve os
  deslocamentos dos nós internos. Mesmo `_montar` do núcleo (barras, cascas, molas, ligações rígidas internas).
- `nucleo.Problema.superelementos` (lista de `Montado`): somados na montagem como um elemento.
- Teste `tests/test_superelemento_vi1.py`: balanço condensado = 3EI/L³, EI/L e qL⁴/8EI (à mão); pórtico de 4 pilares
  com laje maciça e nervurada condensada = modelo completo (nós de ligação, internos e reações).
- Correção do Eng. Rodrigo (10/12 22h00 Cuiabá): no VI todas as lajes de todos os pavimentos vão para o pórtico
  (ADR-0016 ajustado).
- Próximo: VI.2 montagem do pórtico em VI.
