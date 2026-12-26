## 04/12/2026 — VIS marcações da vista 3D selecionáveis (apagar e mover)

Pedido do Eng. Rodrigo (04/12/2026 23h38 Cuiabá): «quero que seja possível selecionar anotações e nuvens de revisão na
vista 3D, para deletar, ou mudar a posição». Antes, a marcação só saía pelo Desfazer (a última) ou pela lixeira (todas).

- Clique sobre a linha da marcação (nuvem, seta, linha, texto com chamada, desenho livre) a escolhe; a nuvem também
  pelo retângulo dela e o texto pelas letras. Vale fora da Marcação (clique da seleção) e dentro dela (apertar sobre
  uma marcação escolhe e arrasta; no vazio, desenha outra, inclusive dentro de uma nuvem).
- Escolhida: halo na cor da seleção do 3D e grips (quadrados de 10 px): 4 cantos na nuvem, as 2 pontas na seta e na
  linha, a ponta da chamada e o texto no texto; o desenho livre só se move inteiro.
- Arrasto sobre a linha move a marcação; arrasto do grip muda o ponto (no canto da nuvem, os dois lados dele). Os
  pontos andam no plano da tela que passa por eles e continuam presos ao modelo (acompanham a órbita).
- Delete apaga a escolhida; Esc solta a escolha (na Marcação, o Esc seguinte conclui); Ctrl+Z e o botão Desfazer
  voltam a última mudança (nova, apagada, movida — o arrasto inteiro num Ctrl+Z —, lixeira). A captura que leva as
  marcações para a anotação zera o histórico; a vista salva carrega sem histórico.
- Os atalhos só ligam com o que fazer (nunca dois da mesma tecla com a medição, a volumetria ou a caixa livre).
- Geometria pura (distância à polilinha, grips, arrasto) em `estructo/desenho/marcacao_tela.py`, com oráculos à mão.
- Testes: `tests/test_marcacoes_selecao.py` (13). Capturas: `docs/capturas/MK-selecao-marcacao*.png`.

Pendências: editar o texto de uma marcação Texto já criada (duplo clique) fica como próxima fatia sugerida.
