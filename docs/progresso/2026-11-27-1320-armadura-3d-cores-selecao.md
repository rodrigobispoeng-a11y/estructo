## 27/11/2026 — Ferros em 3D: cores vivas, seleção com propriedades e pré-seleção

Pedidos do Eng. Rodrigo (27/11/2026, 12h52–12h53 Cuiabá):
1. «cores mais vibrantes e um contraste maior ao ver as barras coloridas»;
2. «selecionar uma barra no 3D e as propriedades dela serem mostradas no painel»;
3. «ao aproximar o mouse de uma barra no 3D, gere o brilho de pré-seleção».

O que mudou:
- `colisao/cena.py`: paleta por bitola nova, saturada (S ≥ 0,75, V ≥ 0,85) e com matizes alternados (bitolas vizinhas
  nunca em tons próximos; sem cinza nem marrom apagados).
- `renderer_vtk.py`: acabamento «cores vivas» do metal colorido (ambiente 0,32, difusa 0,90, especular 0,18 com
  potência 70; antes o reflexo branco de 0,55 lavava a cor); `tipos_sem_escolha` (o concreto translúcido vai num lote
  de contexto fora do clique: antes o clique numa barra dentro do concreto pegava o concreto e não selecionava nada);
  lote de pré-seleção (cor do elemento clareada 55 % para o branco, contorno claro 2,5 px, na frente, fora do clique);
  cor de seleção própria por janela.
- `widget.py`: `ligar_preselecao` (escolha pelo buffer de IDs no mouse parado, no máximo a cada 35 ms; apaga ao girar
  e ao sair da vista), sinal `elementoSobCursor`.
- `armaduras.py`: grupo «Propriedades da barra» (posição, elemento, bitola, aço, uso, forma e dobras, comprimento
  desenvolvido, pino, envolvente, peso; com várias da mesma posição, quantidade e totais; posições diferentes, só os
  totais); caixa «Fundo escuro», ligada sozinha na cor por bitola (desligável), com concreto escuro e seleção branca.
- `colisao/propriedades.py` (novo, sem Qt): comprimento pela curva exata, massa NBR 7480.

Testes: `test_armadura_3d_propriedades.py` (oráculo à mão de uma barra em L Ø10), `test_armadura_3d_selecao.py`
(clique através do concreto, painel, pré-seleção, paleta e acabamento), `test_armaduras_3d_visualizacao.py`.
Capturas: `docs/capturas/3D-cores-selecao-27-11-*.png`.

Pendências: aguarda o ok visual do Eng. Rodrigo.
