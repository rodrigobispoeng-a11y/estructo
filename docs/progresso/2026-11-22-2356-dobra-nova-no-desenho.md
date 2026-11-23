## 22/11/2026 — Editor de armaduras: dobra nova e medidas direto no desenho da janela do ferro

Pedido do Eng. Rodrigo (22/11/2026, 19h51 a 19h53 Cuiabá):
- mouse perto de uma ponta livre: trecho novo pontilhado (magenta) na direção do cursor, de 45 em 45 graus; o clique
  cria a dobra (`forma_ferro.com_dobra`: a perna existente mantém a medida externa, o trecho novo entra pela face
  externa, D-139) e o campo da medida abre sobre a cota nova;
- clique em qualquer cota abre o campo ali; Enter aplica e redesenha (Enter não fecha a janela; OK só pelo botão);
- roda do mouse: zoom em torno do cursor; botão do meio arrasta; duplo clique na roda ou «Enquadrar» (canto de cima à
  direita) mostra a barra inteira;
- «Tirar a última dobra nova»; o comando `editar_forma_ferro` recebe `dobras` (antes da bitola e das medidas).

Testes: tests/test_forma_ferro.py (oráculo à mão do U ø12,5: dobra de 20 cm no fim, C = 292,5 + 20 → 313).
Capturas: docs/capturas/ARM-dobra-1-previa.png, ARM-dobra-2-digitar.png, ARM-dobra-3-criada-zoom.png.
Pendências: faixa de estribos abre o editor do estribo; troca do tipo de estribo; inserir ferro pela face;
renumeração automática.
