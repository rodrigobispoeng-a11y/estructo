# 19/12/2026 15h30 — VI.11z29: PP da nervurada como o TQS ligado no padrão (D-2355)

- Item: VI.11 (obra-padrão × TQS), fila da frente A, item 1.
- Decisão do Eng. Rodrigo (cartão, 19/12 15h10 UTC): ligar `grelha_pp_nervurada_tqs` no padrão.
- Mudou: padrão do critério `sim` (catálogo de análise, «critério de modelo»); docstring de `_pp_da_nervurada_tqs`.
- Testes: `_ANTES_DA_D2240` (conftest) volta o critério a «não» nos oráculos da D-1072; `test_pp_nervurada_tqs_d2355`
  dá o critério explícito nos dois sentidos e confere o padrão novo. Testes com nervurada (99 arquivos): só os dois
  esperados mudaram.
- Medida: placar 58 (`obra-padrao/placar58`, rodado com o critério ligado): esforços 1596/1596, reações 268/268.
- Pendências: nenhuma; a opção entra na lista «rever pela norma» do HANDOFF.
