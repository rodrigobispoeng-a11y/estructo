## 11/12/2026 — pilha mesclada pelo topo

Pedido do coordenador (pilha VI.10b3: #1321 → #1326 → #1329 → #1331 → #1340): do #1326 ao #1331 os PRs conflitam com a
main desde o #1293 e o #1318; o #1340, no topo, já trouxe a main e resolveu os conflitos.

O que mudou (`tools/ci/fila.py`):
- montando o lote, se um elo da pilha não entra (conflito), a fila tenta o topo: se o commit do topo contém todos os de
  baixo que ficaram de fora, entra só ele («entrou pelo topo da pilha»);
- ao mesclar um empilhado com PRs de baixo ainda abertos, a fila só segue se o topo contém cada um deles; então muda a
  base para a main, mescla o topo e fecha os de baixo com um comentário («entrou na main pelo #N»).
`tests/test_fila_ci.py`: 2 testes novos.
