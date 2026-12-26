## 25/12/2026 — IU.EX2: elementos metálicos na cor do layer

Pedido do Eng. Rodrigo de 25/12/2026: «Mostre os elementos metálicos em cores de acordo com a layer».

- No 3D e nas vistas de trabalho do aço cada peça sai na cor da amostra da caixa de layers. Trocar a função ou o perfil troca a cor na hora.
- As arestas do aço levam a cor da peça, mais escura; no wireframe, a cor cheia. Com a aresta cinza, a barra fina quase não mostrava a cor.
- Cor dada pelo usuário ou pelo organizador e o mapa de aproveitamento continuam por cima. A cor do layer não vai para a vista salva.
- O concreto, a planta de lançamento, as pranchas, o DXF e o IFC não mudam.

Testes: `tests/test_cores_do_aco_por_layer.py`. Capturas: `tools/bench/capturar_cores_do_aco.py`.
