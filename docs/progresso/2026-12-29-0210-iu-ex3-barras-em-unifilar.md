## 29/12/2026 — IU.EX3: barras de aço em unifilar na visualização

- Pedido do Eng. Rodrigo: opção de ver as barras em unifilar, com as cores dos layers e com apoios, nós etc. à vista.
- No 3D, «Unifilar» é o sexto estilo de exibição (Shift+F6, menu da barra e aba Ver). Cada vista guarda o seu, como os outros estilos.
- Nas vistas de trabalho do aço (planos e «Estrutura 3D»), o botão «Unifilar» fica ao lado de «Rótulos», e a escolha é lembrada.
- A linha é a do cálculo. Clique, seleção, ocultar e corte valem nela. No pilar misto, só o lance de aço vira linha.
- Ajuste pedido em 29/12 às 11h37 UTC: «No unifilar, não mostre as ligações, apenas a simbologia do tipo de apoio». Saem as chapas, os parafusos, os
  chumbadores, os furos, as soldas e a caixa da ligação. O símbolo do apoio aparece no 3D e nas vistas de trabalho, também nas planas.
- As chapas de piso, os degraus e as chapas das macros de escada, piso e guarda-corpo continuam à vista, porque não são ligação (escolha nossa).
- O que sai do desenho sai da seleção, para o Delete não alcançar. A chapa escolhida pela árvore com o unifilar ligado continua escolhida, sem realce.
- O concreto, a planta, as pranchas, o DXF e o IFC não mudam (escolha nossa).
- Revisão independente aprovada na 2ª rodada e, no ajuste, na 4ª (o último ponto era só de teste). Corrigidos na 1ª: realce que não seguia o corte, lance de concreto do pilar misto e concreto nas vistas de trabalho.
- Limitações: o pilar metálico inclinado continua com o corpo; a barra oculta não vira vulto no modo fantasma; a barra transparente sai em linha opaca; a medida
  não pega a linha; as peças soltas lidas de IFC não foram testadas em unifilar.

Testes: `tests/test_unifilar_iu_ex3.py` e `tests/test_estilo_de_exibicao_3d.py`. Capturas: `tools/bench/capturar_iu_ex3.py`.
