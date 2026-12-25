## 24/12/2026 — Título da laje sempre dentro do contorno

Pedido do Eng. Rodrigo (24/12, na captura da treliçada em U: «O título da laje deve ficar dentro do contorno da laje»).

- Nas plantas de armadura positiva, negativa e de cisalhamento, no fundo do editor de lajes e na planta de cabos, o nome e o «h=» iam
  para o centro da caixa da laje, que na laje em U ou L pode cair no vão da reentrância. Agora a caixa do texto inteira fica dentro do
  contorno; quando o centro não serve, vale o ponto do título da fôrma ou o primeiro lugar livre dentro da laje.
- As lajes em que o título já cabia no centro não mudam.

**Testes:** `tests/test_titulos_lajes_10_12.py` (laje em U com a reentrância em cima e de lado, nas quatro plantas) e os 881 testes das
plantas de lajes.

**Reemitir:** plantas com lajes em U ou L em que o título saía fora da laje.
