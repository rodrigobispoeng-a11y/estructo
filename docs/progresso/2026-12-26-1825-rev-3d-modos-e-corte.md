## 26/12/2026 — REV (3D, 1): um modo de cliques de cada vez e o corte que passava para outro edifício

Revisão linha a linha do código (pedido do Eng. Rodrigo de 26/12/2026). O pacote `estructo_ui/vista3d` foi lido inteiro.

**Erros corrigidos na vista 3D**
- Ligar a caixa de corte livre, a medição, a volumetria, a marcação ou o plano pela face não desligava todos os outros modos: os cliques
  da caixa criavam planos, e com dois atalhos de Esc ligados a tecla não cancelava nada. Agora `_sair_dos_outros_modos` cuida dos cinco.
- Trocar de edifício (ou de projeto) com um plano de corte ligado deixava o edifício novo cortado, sem tesoura nem item marcado no menu.
- As letras W, S, 3, F, R, P, E e Q com o cursor no 3D acionavam os atalhos do VTK (tudo em arame, estéreo, voo): não havia botão para voltar.
- O marcador «!» da consistência escondido atrás de outra peça, ou atrás da câmera, tomava o clique e selecionava o elemento dele.
- «Nova caixa livre» cancelada fazia a próxima caixa do menu entrar na lista de caixas salvas.
- Caminhar e percurso tiravam a projeção ortogonal sem desmarcar o botão.
- O giro contínuo e o percurso param ao fechar a janela; o giro espera qualquer botão do mouse, como a dica diz.

**Desempenho**: a lista das peças à mostra só se monta quando há pilar inclinado (antes, a cada quadro).

**Testes**: `tests/test_modos_e_corte_3d_26_12.py` (34). Os casos falham no código anterior.
