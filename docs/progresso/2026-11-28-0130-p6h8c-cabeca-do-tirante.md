# 2026-11-28 01h30 — P.6h8c: cabeça do tirante e detalhe típico ampliado

Pedido do Eng. Rodrigo (28/11/2026, com figura de referência): melhorar só o desenho da cabeça do tirante e fazer um
detalhe típico ampliado.

- `cortina_desenho._cabeca`: cunha de apoio (face de trás na estrutura, da frente perpendicular ao tirante), placa,
  porca, trecho para protensão tracejado; no corte 1:50 e no ampliado (com o tubo de proteção).
- `documento_cabeca`: o detalhe a 1:10, abaixo do corte na mesma folha, com título e a nota «medidas da cabeça e
  trecho de protensão definidos pelo executor (NBR 5629:2018)».
- `_chamadas`: chamadas a 45° com traço e texto, na ordem que não cruza (todas as permutações de poucos itens).
- Cotas de profundidade dos tirantes passam à esquerda de tudo o que os tirantes desenham (a protensão passa da face).
- Testes: `tests/test_cortina_p6h8.py` (geometria da cunha e da placa, chamadas do detalhe sem cruzar, detalhe só com
  tirantes). `tests/test_cortina_p6h*.py`: 90 passam.
- Captura: `docs/capturas/P.6h8c-cabeca-tirante.png`.

Aprovado pelo Eng. Rodrigo em 28/11/2026 01h25 UTC («Aprovado»).
