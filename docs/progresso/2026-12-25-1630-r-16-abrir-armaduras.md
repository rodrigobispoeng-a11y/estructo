# 25/12/2026 16h30 UTC. R.16: abrir o editor de armaduras pelo botão direito

Pedidos do Eng. Rodrigo (25/12/2026): «Ao clicar com o direito em qualquer elemento, adicione a opção de abrir o editor de armaduras»
e «Ou o detalhamento da peça se for metálica».

- `estructo/detalhe_do_elemento.py`: acha o desenho do elemento pelos ids que o detalhamento grava e pelo nome (grupo de iguais, pilar em
  trechos, planta de lajes, cortina, piscina, broca). Antes a busca era só pelo nome: a laje nunca abria e o pilar em trechos também não.
- `estructo_ui/principal/armaduras_elemento.py`: a opção no menu da planta e do 3D; o botão Armaduras › Armaduras passou a usar o mesmo
  caminho. Sem desenho, gera antes: vigas e lajes só no pavimento do elemento, com as grelhas do último global quando o modelo não mudou;
  pilar, sapata e bloco sem processamento são dimensionados primeiro.
- Furo abre a viga; parede e fundo de piscina, a piscina; sapata ligada a viga alavanca, a viga alavanca.
- Peça de aço: «Abrir detalhamento da peça», pelo id em `aplicacao["elementos"]` do documento «estrutura_metalica» (MET.22, PR #2353).
  Sem a MET.22 na versão, a opção aparece desligada.

Pendências: abertura e volumetria não têm desenho de armadura próprio e não mostram a opção.
