## 11/12/2026 — T.10r17 2ª ordem global das combinações com vento pelo FAVt (D-1711)

- Item: decisão do Eng. Rodrigo (cartão, 11/12/2026): dimensionar os pilares pelo FAVt como o TQS.
- O que mudou: `estabilidade.favt_da_combinacao` (o FAVt do relatório, agora uma função) e `favt_do_projeto`;
  `desaprumo.segunda_ordem_global(favt=...)` usa o FAVt no lugar do γz nas combinações com um caso de vento;
  `p_delta.segunda_ordem` e `pilares_do_modelo.segunda_ordem_do_projeto` passam a função; critério `gama_z_favt`.
- Testes: `tests/test_estabilidade_favt.py` (dois casos novos com o oráculo à mão do pilar em balanço: FAVt acima do
  γz de cálculo vira o fator 0,95·FAVt; combinação só de desaprumo não muda).
- Pendências: medir a OBRA-7 inteira (pórtico + pilares) com o #1293 e este PR.
