## 27/12/2026 — TK.4d: forma, faixas e armaduras feitas no Tekla

**O que mudou**
- «Atualizar pelo Tekla» traz a forma e o comprimento das barras (D-3651), os estribos em mais de uma faixa (D-3652) e as armaduras feitas no Tekla, como posições
  novas (D-3653). Desenho, chamadas, medidas, tabela e 3D mudam juntos, num Ctrl+Z.
- O envio não repete as armaduras feitas no Tekla.
- No editor: os textos da faixa de estribos não são mais confundidos com os da faixa vizinha da mesma posição, e a chamada da barra dobrada mais curta que o texto
  vai para baixo do croqui.

**Oráculo** (`tests/test_tekla_armaduras_forma.py`): as barras lidas são mudadas à mão; as medidas, o C, as quantidades por faixa e o lugar das barras no 3D são
conferidos contra os contados no teste.

**Pendências**
- Conferir no Tekla (`tools/bench/tekla_armaduras_forma.py`), inclusive as duas barras no mesmo lugar na junção das faixas da viga.
- TK.4e: só parte das barras, limites das faixas e armaduras novas nas lajes.
