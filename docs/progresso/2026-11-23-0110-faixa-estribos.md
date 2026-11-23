# 23/11/2026 — Viga: adicionar, dividir e editar faixa de estribos no editor

Pedido do Eng. Rodrigo: dois pontos ao longo da viga segmentam a faixa existente e criam uma faixa entre eles; um ponto
e Enter dividem a faixa ali (a nova à direita); cada faixa se edita depois.

- `vigas/juncao.py`: modos `faixa_estribo`, `dividir_estribo` e `editar_estribo`, gravados em `Viga.edicoes_armadura`
  e refeitos depois de cada cálculo; quantidade de cada pedaço ⌈trecho / s⌉ (como o resto da armação).
- Ferramentas «Faixa de estribos» e «Editar faixa de estribos» (grupo Viga); a janela da faixa lista só as bitolas
  nominais do aço do estribo (NBR 7480).
- `viga_desenho`: `aplicacao["estribos"]` com trecho, bitola, espaçamento e aço de cada faixa.
- Testes: `tests/test_faixa_estribos_viga.py` (oráculos à mão 6/7/18, 15/15 e 10).
- Capturas: `docs/capturas/ARM-faixa-estribos-*.png`.

Pendências: o croqui do estribo novo (N6) não aparece ao lado do N5; os textos de faixas curtas ficam apertados.
