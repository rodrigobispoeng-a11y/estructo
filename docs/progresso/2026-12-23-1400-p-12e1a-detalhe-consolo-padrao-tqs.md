## 23/12/2026 — P.12e1a: detalhe de armadura do consolo no padrão do TQS

- **O que mudou:** a pedido do Eng. Rodrigo, o detalhe em DXF do consolo passa a ter as peças do desenho do TQS: elevação com as marcas
  dos cortes, tirante e costura em perspectiva, cortes A-A e B-B, formas do estribo e da barra construtiva, solda E7018 e tabela de ferros
  com resumo. Entra a barra construtiva de 2 ø6,3, que o detalhe anterior não tinha.
- **Como:** `estructo/aplicacoes/consolo_desenho.py`; a tabela é a do módulo único. Os estribos passam a ficar no meio de cada parte igual
  do comprimento e os laços param no cobrimento medido na perpendicular da mísula. O dimensionamento não muda.
- **Testes:** comprimentos dos dois exemplos publicados no manual do TQS; tabela igual às chamadas; textos sem sobreposição em cinco
  geometrias (`tests/test_calculadora_consolo_p12e1.py`).
- **Pendências:** conferir com um desenho gerado pela V26 (D-2252).
