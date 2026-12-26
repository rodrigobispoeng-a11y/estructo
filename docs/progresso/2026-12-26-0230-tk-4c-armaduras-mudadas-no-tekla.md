## 26/12/2026 — TK.4c: armaduras mudadas no Tekla voltam ao Estructo

**O que mudou**
- A ponte lê as armaduras do modelo, barra por barra, e o «Atualizar pelo Tekla» as compara com as que o Estructo enviaria (D-3650).
- Bitola, quantidade e espaçamento entram no detalhe, na tabela, nos cortes e no 3D, num Ctrl+Z. O que não cabe no desenho é listado com o motivo.
- O reenvio não troca mais as armaduras mudadas no Tekla, a não ser com «Refazer também…».
- `DocumentoDesenho.armadura_tekla` guarda no projeto as barras que vieram, para o 3D, o IFC e o próximo envio.
- Correção da TK.4: o estribo da viga ia ao Tekla barra por barra, porque a ponta dele passava do limite do plano; agora vai num grupo.

**Oráculo** (`tests/test_tekla_armaduras_volta.py`): as barras lidas são mudadas à mão, e a tabela, os cortes e o lugar das barras no 3D são conferidos contra
as quantidades contadas no teste. Também o conflito, o detalhe de três pilares, o pilar em duas pranchas, o arquivo salvo e o desfazer.

**Pendências**
- Conferir no Tekla de verdade: `tools/bench/tekla_armaduras_mudadas.py`, em modelo de teste.
- TK.4d: forma e comprimento, estribos em mais de uma faixa e armaduras feitas no Tekla.
