## 25/12/2026 — TK.5b: a ligação feita com componente do Tekla entra com os parâmetros

**O que mudou**
- «Importar do Tekla» troca as chapas, os parafusos e as soldas de um componente pela ligação do Estructo, quando ela dá as mesmas chapas e os mesmos
  furos. Se não der, tudo entra solto e o resumo diz o motivo (D-3333).
- «Atualizar pelo Tekla» traz inteira a ligação nova; a que já existe aqui e mudou lá só aparece na lista, com os parâmetros de lá.
- Chapa de topo mais baixa que o perfil (sobra negativa) e «Viga entre as mesas do pilar» na chapa simples: opções novas, desligadas por padrão.
- A chapa que o componente afasta do plano do contorno passou a entrar no lugar certo.

**Oráculo** (`tests/test_tekla_componentes_tk5b.py`): os parâmetros de partida de cada ligação, devolvidos depois da ida e da volta simuladas, e chapas, furos e
soldas com as medidas que os componentes têm no Tekla 2025.

**Conferido com a leitura do Tekla 2025** (25/12, 38 casos, com o código do 2bb401115): 22 viraram ligação, 13 ficaram soltos com o motivo e em 3 o
componente não montou. A viga na alma e na mesa do pilar sai com as mesmas medidas da chapa. O resto do modelo ficou como estava, e nada foi salvo.

**Revisão**: reprovou três vezes. Na primeira, solda, furo, aço e folga diferentes entravam sem aviso, e a placa de base de 500 × 450 lançada como barra vinha
com 450 × 450. Na segunda, a correção dobrava os parafusos no «Atualizar» de uma ligação com enrijecedor solto ao lado. Na terceira, o mesmo com
as soldas da viga soldada. Tudo corrigido, com teste, e o último caso repetido com o roteiro da revisão; não houve quarta rodada. Depois da primeira correção, a
leitura real passou de novo pela importação: os mesmos 15 casos, com a placa de base na medida certa.

**Pendências**
- O componente 32 usa um T cortado de perfil, e não uma chapa: fica solto com o motivo «não tem uma chapa de topo só», que não explica isso.
- Mudar os parâmetros da ligação daqui quando o componente mudou lá.
- Solda de penetração na viga soldada; viga em viga com chapa de topo e recorte; chapa de nó.
- Parafusos de um componente mudados de lugar no Tekla entram como grupo novo no «Atualizar», ao lado dos da ligação (já era assim na TK.5).
