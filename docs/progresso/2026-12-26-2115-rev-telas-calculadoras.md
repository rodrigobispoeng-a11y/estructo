## 26/12/2026 — REV: calculadoras sem resultado de outros dados

Leitura linha a linha das calculadoras (`estructo_ui/janelas/calculadora_*.py`). Corrigido:

- Viga: escolher o modelo II de cálculo do cortante não liberava o ângulo θ, que ficava em 45°.
- Viga: o resumo escrevia sempre «wk ≤ limite» e «MRd ≥ Md», mesmo com a verificação sem atender.
- Reservatório: os vãos, as larguras e o lençol do elemento lançado voltavam com duas casas (3,125 m virava 3,13 m) ao
  aplicar no modelo sem que ninguém os tivesse mudado.
- Escada, chumbamento, laje e estaca: quando o cálculo falhava, a tabela e o resumo do cálculo anterior ficavam na tela.
  Na laje as plantas do último cálculo continuam (decisão anterior, com teste).

Teste: `tests/test_rev_calculadoras_tela.py` (7 falhavam antes).
