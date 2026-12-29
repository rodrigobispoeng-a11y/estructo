## 29/12/2026 — IU.EX3: barras de aço em unifilar na visualização

- Pedido do Eng. Rodrigo: opção de ver as barras em unifilar, com as cores dos layers e com apoios, nós etc. à vista.
- No 3D, «Unifilar» é o sexto estilo de exibição (Shift+F6, menu da barra e aba Ver). Cada vista guarda o seu, como os outros estilos.
- Nas vistas de trabalho do aço (planos e «Estrutura 3D»), o botão «Unifilar» fica ao lado de «Rótulos», e a escolha é lembrada.
- A linha é a do cálculo. Clique, seleção, ocultar e corte valem nela. No pilar misto, só o lance de aço vira linha.
- O concreto, a planta, as pranchas, o DXF e o IFC não mudam (escolha nossa).
- Revisão independente aprovada na 2ª rodada. Corrigidos na 1ª: realce que não seguia o corte, lance de concreto do pilar misto e concreto nas vistas de trabalho.
- Limitações: o pilar metálico inclinado continua com o corpo; a barra oculta não vira vulto no modo fantasma; a barra transparente sai em linha opaca; a medida
  não pega a linha.

Testes: `tests/test_unifilar_iu_ex3.py` e `tests/test_estilo_de_exibicao_3d.py`. Capturas: `tools/bench/capturar_iu_ex3.py`.
