## 25/12/2026 — IU.F167: o desenho acompanha o mouse no arrasto

**O que mudou**
- Achado ao testar a IU.F166: 50 movimentos de 2 px para o lado levavam a planta 150 px para o lado e 50 para baixo. O arrasto passava pelo centro da vista, e o
  arredondamento do Qt somava até 1 px por eixo a cada movimento.
- Agora a tela rola os pixels que o mouse andou, e a fração (tela em 125 % ou 150 %) fica para o movimento seguinte. Vale para a planta, os editores e as folhas.

**Oráculo** (`tests/test_nucleo_desenho2d.py`): a soma dos passos, à mão, em janelas de largura par e ímpar.

**Tempo** (edifício-modelo, 1600 × 900, P50 do passo): 4,5–5,2 → 3,9–4,4 ms.

**Pendências**
- Não conferido no notebook.
