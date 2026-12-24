## 24/12/2026 — GD.28: a folha é pintada uma vez ao abrir, e as fôrmas grandes e a locação da OBRA-7 abrem na meta

- **Problema:** as plantas de fôrmas grandes e a locação da OBRA-7 passavam de 0,3 s para abrir. O Qt pedia a pintura da janela no
  meio da montagem da aba, antes de assentar os tamanhos e as mudanças da cena, e estes pediam outra: a planta inteira
  pintada duas vezes.
- **Correção** (`TelaInicialMixin._uma_pintura_ao_abrir`): a área das abas não pinta enquanto a folha se monta; os pedidos de
  tamanho e da cena que ficaram na fila se resolvem antes, e ela pinta uma vez, já no lugar. Se a montagem falhar, a
  pintura volta do mesmo jeito.
- **Medida** (nuvem, janela real com xvfb, locação e 13 fôrmas, main e ramo alternados, média de 2 rodadas), até a folha pintada:
  locação 306 → 242 ms, fôrmas grandes 281 → 244 e 270 → 249 ms, média das 14 folhas 227 → 198 ms. Pior abertura isolada
  321 → 280 ms.
- **O roteiro de medida mudou:** `abrir_folhas.py` somava uma repintura forçada por ele mesmo (10 a 70 ms), que ninguém pede ao abrir a
  folha; agora ela sai à parte. Pela conta antiga, os números são: média 256 → 223 ms, pior abertura 353 → 327 ms (duas
  fôrmas acima de 0,3 s numa das duas rodadas). Os 0,32 a 0,51 s do GD.27 são pela conta antiga.
- **Telas iguais:** as 14 folhas, pixel a pixel, nas quatro rodadas.
- **Roteiro mais rápido:** `PREPARO_SO=1` prepara só as folhas medidas (a obra inteira levava 3 min, agora 47 s), e a espera
  usa o laço de eventos de verdade. As quatro rodadas acima foram assim, com o mesmo roteiro dos dois lados: só as folhas
  medidas e as perspectivas na memória. Com a obra inteira preparada, a main deu 336 a 384 ms nas mesmas folhas (conta antiga).
- **Não medido no notebook** (reservado para outra medida).
- **Testes:** `test_gd28_folha_pintada_uma_vez.py` (oráculo: a abertura de antes, a mesma tela).
