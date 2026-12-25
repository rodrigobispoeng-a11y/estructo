## 25/12/2026 — IU.F166: retângulo branco na planta com a tela ampliada

**O que mudou**
- Com a escala da tela acima de 100 %, parte da planta ficava em branco depois de um arrasto ou de uma mudança em pontos separados, até o próximo redesenho.
- Causa: a pintura em pedaços (IU.F132) passava ao Qt o recorte em pixels do aparelho, e o Qt multiplica pela escala outra vez. Parte do pedaço ficava fora do
  recorte. Devolver o recorte lido do Qt também o estragava, pelo mesmo motivo. Agora o recorte fica em pontos da janela.
- Em 100 % nada muda.

**Oráculo** (`tests/test_pintura_em_pedacos_f132.py`): a mesma sequência pintada de uma vez e em pedaços, pixel a pixel, em 125 %, 150 % e 200 %. Antes: 45 a 66 mil
pixels diferentes; agora, zero.

**Tempo** (edifício-modelo, janela de 1600 × 900, passo do arrasto, P50): em 100 %, igual dentro do ruído (4,7–5,7 contra 4,5–5,2 ms); em 200 %, 9 → 12 ms, porque a faixa
que ficava em branco agora é pintada.

**Pendências**
- Não conferido no notebook.
