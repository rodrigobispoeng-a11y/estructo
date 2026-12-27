## 27/12/2026 — TK.4d: forma, faixas e armaduras feitas no Tekla

**O que mudou**
- «Atualizar pelo Tekla» traz a forma e o comprimento das barras (D-3651), os estribos em mais de uma faixa (D-3652) e as armaduras feitas no Tekla, como posições
  novas (D-3653). Desenho, chamadas, medidas, tabela e 3D mudam juntos, num Ctrl+Z.
- O envio não repete as armaduras feitas no Tekla.
- No editor: os textos da faixa de estribos não são mais confundidos com os da faixa vizinha da mesma posição, e a chamada da barra dobrada mais curta que o texto
  vai para baixo do croqui.

**Oráculo** (`tests/test_tekla_armaduras_forma.py`): as barras lidas são mudadas à mão; as medidas, o C, as quantidades por faixa e o lugar das barras no 3D são
conferidos contra os contados no teste.

**No Tekla 2025** (27/12, modelo de teste, sem salvar): a forma e a armadura feita lá vieram, e o reenvio não a repetiu. Os estribos do P2 não vieram, porque o
estribo e o grampo de cada lance fecham em espaçamentos um pouco diferentes; corrigido, com as quantidades lidas no teste. No trecho da fundação, os textos «N2» e
«N2 N3» encostados se confundiam ao refazer a faixa, também no editor.

**Pendências**
- Repetir no Tekla os estribos do P2 e a faixa do meio da viga (`tools/bench/tekla_armaduras_forma.py --faixas`).
- TK.4e: só parte das barras, limites das faixas e armaduras novas nas lajes.
