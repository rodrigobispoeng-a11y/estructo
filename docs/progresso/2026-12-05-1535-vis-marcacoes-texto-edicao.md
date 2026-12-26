## 05/12/2026 — VIS marcação Texto da vista 3D editada com duplo clique

Pedido do Eng. Rodrigo (05/12/2026): «Edição de texto com duplo clique na vista 3D». Fatia seguinte à seleção das
marcações (#913), que deixou a edição do texto como pendência.

- Duplo clique nas letras (ou na chamada) de uma marcação Texto abre uma caixa de edição no lugar, por cima das letras,
  na mesma fonte (Arial 18 px do VTK) e cor da marcação, contorno na cor da seleção, com o texto todo escolhido
  (digitar troca tudo). Vale fora da Marcação (1º clique pela seleção) e dentro dela (o 2º clique não cria outro texto).
  O duplo clique é medido pelo tempo e lugar dos dois cliques na mesma marcação (`Vista3D._segundo_clique`, intervalo
  do sistema), porque o 1º clique passa pela seleção e o 2º pelo arrasto da escolhida.
- Enter, clicar fora, clicar na vista ou mexer a câmera confirmam; Esc cancela. Texto vazio ou igual não muda nada (a
  marcação sai pelo Delete). A mudança entra no histórico: Ctrl+Z volta o texto anterior, com a escolha mantida.
- Digitando, as teclas sem Ctrl/Alt são da caixa (ShortcutOverride): o Esc não conclui a Marcação, o Enter não conclui
  comando, Delete apaga a letra e não a marcação, letras soltas não disparam atalhos de uma tecla.
- A caixa cresce com o texto; janela nativa própria (`tc_editor_texto_marcacao`), como a barra flutuante, para ficar
  por cima do OpenGL. Outros tipos (nuvem, seta, linha, desenho) não abrem edição.
- Testes: `tests/test_marcacoes_texto_edicao.py` (9). Capturas: `docs/capturas/MK-texto-edicao*.png` (caso
  `vista3d_trimble_marcacao_editar[_feito]` do tools/capturar.py).

Pendências: nenhuma desta fatia. Sugestão: o mesmo duplo clique para trocar a cor de uma marcação já criada.
