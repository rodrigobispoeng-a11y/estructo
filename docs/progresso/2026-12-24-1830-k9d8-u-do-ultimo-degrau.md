## 24/12/2026 — K.9d8: U da ligação do último degrau dentro do concreto

**O que mudou**
- `escada_viga._ligacao`: a posição e a perna dos U são conferidas contra o concreto do corte A-A, com o cobrimento (D-2805). A prancha, o 3D e o IFC usam as
  mesmas posições.
- `escada_viga_desenho.concreto_do_corte`: o contorno do corte, agora também usado no arranjo, sem as frestas de 1 µm da união.

**Testes** (`tests/test_escada_k10k2.py`): sete escadas entre vigas em que o U saía da viga de chegada, com a face calculada à mão e a conferência no 3D; quatro com
pouco lugar, em que a perna encurta; o corte sem frestas. Varredura de 328 combinações sem barra fora do concreto (`tools/bench/varrer_d2805.py`).

**Revisão independente:** achou que, em medidas extremas, o detalhe saía sem os U embora eles coubessem com a perna menor. Corrigido, com teste.

**Pendências**
- Visual aprovado pelo Eng. Rodrigo em 24/12/2026. Capturas `docs/capturas/D2805-*.png`, por `tools/bench/capturar_d2805.py`.
