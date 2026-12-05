## 05/12/2026 — Título e dimensão da viga a partir da face do apoio

- Pedido do Eng. Rodrigo (05/12/2026 11h35 Cuiabá, thread «Completar o detalhe ampliado»): o título e a dimensão
  da viga ficam a partir da FACE do apoio (pilar ou viga que a recebe), como se a viga começasse nela, e não da ponta
  do eixo dentro do pilar.
- `planta.recuo_ate_a_face` (raio × contorno) e `rotulo_da_viga(..., apoios)`: o ponto do título recua até a saída
  do eixo do apoio que contém a ponta e soma a folga de 0,15 m. Apoios = pilares da planta e as outras vigas que cruzam
  a ponta (as quase paralelas, < 20°, como a continuação de um alinhamento, ficam fora). Recuo limitado a 75 % do trecho.
- Teste `tests/test_titulo_viga_face_apoio.py` (oráculo à mão: P1 20 × 40 → título da V1 em x = 0,25; V2 sobre a V1
  de 14 cm → y = 0,22). Captura antes/depois em `capturas-titulo-viga-face-05-12/`.
