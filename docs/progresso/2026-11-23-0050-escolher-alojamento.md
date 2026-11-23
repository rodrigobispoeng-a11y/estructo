# 2026-11-23 00:50 — Escolher alojamento no editor de armaduras do pilar

Pedido do Eng. Rodrigo (23/11/2026): «Escolher alojamento» troca o arranjo por outro equivalente (4 ø20 → 8 ø16),
com a equivalência além da área de aço, verificando se a nova disposição atende aos esforços solicitantes.

- `estructo/pilares/alojamento.py`: `alternativas` = os arranjos do catálogo que passam no dimensionamento completo do
  lance (detalhamento U.10a, flexo-compressão oblíqua com 2ª ordem em todas as seções, estribo), do mais leve ao mais
  pesado; `aceita_do_pilar` restringe o dimensionamento ao escolhido.
- `Pilar.alojamentos` ({lance: arranjo}); `dimensionar_lance_do_modelo` honra a escolha (se deixar de atender, o lance
  não dimensiona e o erro vai para a Central).
- Editor: grupo «Pilar» › «Escolher alojamento»: janela com o lance e a lista (atual marcado), cálculo fora da linha
  da interface com janela de espera; a escolha vai para o pilar, os pilares são dimensionados de novo e os detalhes
  refeitos.
- Testes: `tests/test_alojamento_pilar.py` (cada alternativa conferida à mão: As,mín, espaçamento livre 18.4.2.2,
  MRd pelo diagrama retangular ≥ Md).
- Capturas: `ARM-alojamento-editor.png`, `ARM-alojamento-janela.png`.
- Limite desta fatia: só a seção retangular.
