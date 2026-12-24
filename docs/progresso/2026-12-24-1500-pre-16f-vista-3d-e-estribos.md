## 24/12/2026 — PRE.16f — Vista 3D da peça e estribos na elevação armada

- **O que mudou:** a fôrma da viga e do pilar pré-moldados ganha a vista 3D com as alças, o símbolo do centro de gravidade e a posição dele; a elevação armada da viga mostra cada
  estribo e cada camada de laço.
- **Critérios novos:** «vista 3D com alças e centro de gravidade no desenho de fôrma» e «estribos e laços um a um na elevação armada da viga», os dois ligados.
- **Conferência:** arestas visíveis de uma caixa e de um pilar redondo e centros de gravidade à mão (`tests/test_vista_3d_peca_pre16f.py`).
- **Revisão:** a primeira rodada reprovou: centro de gravidade sem o consolo da lateral da viga e estribo da suspensão na face do dente; também a quina riscada onde o
  consolo continua a face do pilar e o consolo aberto no pilar redondo. Corrigido com teste.
- A segunda rodada achou, na vista 3D, linhas que sumiam com consolos em faces vizinhas, mais largos no topo do pilar e oblíquos. Corrigido com teste e repetida a
  comparação do revisor (imagem de profundidade independente): 48 pilares e 12 vigas, só com diferença em consolos que se atravessam.
- **Pendências:** D-2824 (viga que dobra em planta sai sem a vista 3D; alças da viga calha).
- **Capturas:** `docs/capturas/pre-16f-viga.png` e `docs/capturas/pre-16f-pilar.png`.
