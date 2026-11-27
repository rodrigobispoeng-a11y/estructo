## 27/11/2026 — editor de armaduras: o ferro se seleciona no primeiro clique (17h45)

**Pedido do Eng. Rodrigo (27/11/2026 12h12 Cuiabá):** «melhore a forma de seleção de armaduras: às vezes tenho que
clicar mais de uma vez sobre um ferro para ele selecionar».

**Causa:** o clique escolhia o item de cima no pixel pela forma do Qt, que engorda o traço pela largura da caneta, sem
olhar se o objeto é selecionável. No editor de armaduras só ferros e os textos deles se selecionam; o contorno da peça
(a um cobrimento do ferro, poucos pixels na tela) e as cotas vêm depois no documento e ficam por cima. O clique sobre o
ferro pegava o contorno, a seleção o descartava e nada ficava selecionado.

**O que mudou:** `VistaDocumento.objeto_no_pixel` considera só os selecionáveis a até 5 px do traço desenhado (o
caminho, não a forma engordada) e escolhe o mais perto; dentro da caixa de um texto conta como meio raio, para a chamada
de um ferro não ganhar do traço do vizinho; empate, o ferro. Vale para o clique, a pré-seleção e o menu.

**Medido:** clique no meio do trecho mais longo de cada ferro desenhado dos 15 detalhes das fatias: antes 44 de 59
selecionavam no primeiro clique; agora 57 de 59 (os 2 que faltam são estribos da faixa sem a forma desenhada, onde não
há traço para clicar).

**Teste:** `tests/test_editor_selecao_clique_27_11.py` (3 testes; 2 falham sem a mudança). 320 testes do editor,
capturas, grips e seleção passaram.
