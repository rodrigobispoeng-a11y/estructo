## 09/12/2026 — OBRA-3 R02, folhas de pilares: distribuição em ordem crescente

- Pedido do Eng. Rodrigo (08/12/2026): pilares em sequência crescente, da esquerda para a direita e de cima para baixo;
  não mexer no detalhamento do pilar, só na distribuição; número de folhas pode diferir da entrega.
- `montagem.montar` (sem otimizar): depois do primeiro documento que não coube, os seguintes também vão para a
  continuação, para um pilar de número maior não preencher vão antes de um menor.
- Teste: tests/test_montagem_ordem_08_12.py.
