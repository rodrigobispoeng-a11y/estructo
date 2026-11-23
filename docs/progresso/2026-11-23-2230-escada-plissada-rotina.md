## 23/11/2026 — Escada plissada pela rotina (D-542)

- Novo `escada_plissada.py` (armação: estribos de espelho e de piso, 3 transversais por dobra, pontas por tipo de apoio,
  transversais dos patamares) e `escada_plissada_desenho.py` (corte, pontas fora, croquis dos estribos e transversais,
  planta e títulos), portados da `plissada.lsp` 1.9.
- `escada_lisa.armar` envia o tipo «Plissada» ao módulo novo; `escada_desenho` desenha pela rotina da plissada;
  parâmetros novos (bitola transversal e do patamar, espaçamento do patamar, ancoragem na laje, perna na viga) validados em
  `escada_aplicacao`.
- Testes: oráculo à mão de um caso e 6 casos da rotina (`tests/test_escada_plissada_d542.py`), 10 passando; testes de
  escada existentes passando.
- Pendências: validação visual do Eng. Rodrigo (D-542) e as 3 diferenças da lisa (D-541).
