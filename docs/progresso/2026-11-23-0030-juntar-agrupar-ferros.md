# 2026-11-23 00:30 — Juntar ferros e Agrupar no editor de armaduras

Pedido do Eng. Rodrigo (23/11/2026): «Juntar ferros» pede o 1º e o 2º ferro e junta com Enter ou botão direito
(geometria e soma das quantidades, sempre na bitola maior); «Agrupar» mescla a geometria e mantém a quantidade do 1º
clicado. Elevação, croquis e seção se refazem com o rearranjo pelas regras.

- `estructo/vigas/juncao.py`: junção na armação da viga; pontas da bitola menor pela hipótese conservadora da D-459.
- `Viga.edicoes_armadura`: a edição gravada na viga e refeita depois de cada cálculo (`processamento`); a que não acha
  mais as barras vira aviso. Cobertura do diagrama e cortes refeitos com a barra nova.
- Ferramentas «Juntar ferros» e «Agrupar ferros» (grupo Posições da ribbon); num documento sem cálculo, juntam dois
  ferros retos alinhados direto no desenho.
- Testes: `tests/test_juntar_ferros.py` (oráculo à mão do ℓb: Δ = 47,653 · 6 = 285,9 mm).
- Capturas: `ARM-juntar-2-escolhidos.png`, `ARM-juntar-3-refeito.png`.

Pendência: no corte, as chamadas das duas posições de cima (2 ø16 + 2 ø16) ficam muito juntas.
