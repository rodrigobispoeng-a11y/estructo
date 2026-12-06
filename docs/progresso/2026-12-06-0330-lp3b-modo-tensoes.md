## 06/12/2026 — LP.3b1: modo Tensões da elevação da RPU

- `ElevacaoRpu.tensoes(s, m)` (σsup, σinf em MPa, tração positiva, pelo Mcab e por Wi/Ws por metro) e
  `tensao_media(s)` (Pinf/S do painel); `limites_de_tensao(finalidade, fck)` e `fctk_inf(fck)` (hipótese D-1154).
- Vista: Elevação › Visualizar › Tensões, com fibras sup. em cima, perfil no meio e fibras inf. embaixo, como o EAGLPRO.
  Linhas tracejadas no zero e nos limites. A curva fica verde dentro dos limites e vermelha fora. Linhas de valores com s,
  σsup e σinf. O painel traz fck, fctk,inf, os limites e Pinf/S mínima, máxima e média. Aviso de limite excedido.
- Testes: tensões à mão (biapoiada h = 20 cm, e = −5 cm), limites por finalidade, modo Tensões no editor.
- Pendências da LP.3b: Perdas (atrito, acomodação, alongamento), Armaduras (As passiva) e Fissuração (wk).
