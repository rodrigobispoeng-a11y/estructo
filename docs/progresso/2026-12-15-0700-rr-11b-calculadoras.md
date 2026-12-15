## 15/12/2026 — RR.11b: calculadoras aparecem antes de calcular o exemplo

Cada calculadora isolada calculava o exemplo de partida no construtor, antes de a janela aparecer. Aberta pelo menu,
agora ela aparece logo e calcula em seguida (`estructo_ui/janelas/calculo_ao_abrir.py`), com a mesma janela de
andamento; o resultado é o mesmo (criada fora do menu, calcula na hora como antes).

Até a 1ª pintura, OBRA-3 aberta (nuvem, xvfb, `tools/bench/medir_janelas.py`, 3 aberturas):
laje 0,9–1,5 → 0,23–0,43 s; estaca 0,7–1,5 → 0,37–0,52; punção 0,6–0,8 → 0,29–0,38; muro 0,42–0,9 → 0,31–0,55;
bloco 0,49–0,82 → 0,47–0,62 (o resto do bloco é a montagem da janela). Chumbamento (0,13–0,2 s) fica como estava.

Testes: `tests/test_rr11b_calculadoras_aparecem_antes.py`; os testes do botão de cada calculadora esperam o cálculo.
