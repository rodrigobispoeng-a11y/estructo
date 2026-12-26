## 22/11/2026 — Treliçada: peso das treliças pelo catálogo e vigota com nervura de 9 cm

Pedido do Eng. Rodrigo (22/11/2026 14h59 Cuiabá): fechar as pendências da treliçada.

- `lajes/trelicada.py`: `MASSA_TRELICA` com o peso linear das 12 treliças do «Manual Técnico de Lajes Treliçadas»
  da Belgo (enviado pelo Eng. Rodrigo); designação «TR 8644» aceita (D-449 item 7).
- `modelo/enchimentos.py`: entre duas fileiras de blocos fica a nervura em cima (intereixo − pegada), não a base da
  vigota; sem diferença quando o bloco tem a mesma largura embaixo e em cima.
- `aplicacoes/trelicada_desenho.py`: na planta, a vigota com a nervura de cima (9 cm na sapata de 13 × 3 cm); relação
  de blocos com a largura total do bloco (D-449 itens 8 e 9).
- Bloco padrão do escritório EPS 40 × 100 (largura total em cima, 36 embaixo, intereixo 49; D-449 item 9):
  `enchimentos.itens_do_escritorio` e três critérios novos; o catálogo da janela de enchimentos lista esses itens antes
  do TQS.
- Testes: `test_massa_da_trelica_pelo_catalogo_do_fabricante` e `test_vigota_na_planta_com_a_nervura_de_9_cm_e_sapata_de_13`, `test_bloco_padrao_do_escritorio_40_x_100`
  (cálculo à mão no próprio teste); testes de lajes e enchimentos passando.

Pendências: nenhuma desta fila.
