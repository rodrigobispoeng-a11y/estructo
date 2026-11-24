## 24/11/2026 — Editor de armaduras: pedidos da tarde (Eng. Rodrigo)

O que mudou:
- Dobra nova pela janela do ferro: o trecho novo mostra a medida (formato do TQS) e o C soma a dobra (481 + 30 = 511).
- Janela do ferro: a dobra pelo mouse só com o botão «Criar dobra» ligado (desliga depois de uma dobra); o campo da
  medida aberto sobre a cota mostra o valor (com a folha de estilo do tema a caixa de texto ficava com 1 px).
- Bitola pelo texto («ø 16»): duplo clique abre só a lista das bitolas reais; o ferro do conjunto troca de bitola.
- «Quebrar ferro» (Posições): o ferro vira dois no ponto clicado, com traspasse 40φ (D-517); nova posição à direita.
- Viga calculada: esticar pelo grip, criar dobra, trocar bitola ou quantidade e quebrar viram edição da armação
  (`juncao.MODO_EDITAR`, validada em `validar_viga`); o detalhe se refaz, com cada barra numa fila livre e os cortes.
- Grip: clique sem arrasto prende o grip ao cursor até o clique no ponto final (com snaps); Esc solta.
- Tabela de ferros: sem nome gravado, o título usa o nome do detalhe («V4 (x2)»).
- Pilar: a barra esticada só leva a linha de texto que diz a posição dela (o «288» e a descrição dos estribos ficam);
  apagar a barra de um lance leva a barra na seção, o símbolo e a legenda daquele lance; a faixa encurtada muda a
  quantidade do croqui do lance (regra da faixa: estribos por posição só quando a quantidade é múltiplo exato).
- Bloco, sapata, viga: apagar o croqui leva as barras em corte mais perto dele que do outro croqui da mesma posição.

Testes: tests/test_editor_pedidos_24_11_tarde.py (11) e os dos comandos tocados (53 arquivos, todos passando).
Pendências: «1x36» do grampo no pilar ainda não acompanha a faixa do estribo; a perna nova da dobra na viga calculada
vem do desenho (escala real do croqui).
