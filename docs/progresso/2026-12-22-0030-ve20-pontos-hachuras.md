## 22/12/2026 — VE.20: pontos e valores das hachuras pelo núcleo compilado

- Item: VE.20 (`docs/roadmap/40-ve.md`), empilhado no VE.19 (#1914).
- Medida (pickle `privado/DESEMPENHO/VE/o7-portico-04-06-main-e8ad710.pk`, CPU sem perfil, P50 de 20 trocas, mesmo
  container, VE.19 × VE.20): 06-LAZER 38 → 29 ms, 04-TÉRREO 19,6 → 16,9 ms. Desde a main do VE.18: 51 → 29 ms e
  24 → 17 ms.
- O que mudou: `nucleo/src/hachuras.rs` (as contas de `atores_diagramas` por elemento, na mesma ordem, sem fma; o
  float32 pelo `as f32`, arredondamento ao mais próximo como o numpy); `_nucleo_hachuras` em
  `estructo_ui/janelas/visualizador_esforcos.py` (aceita núcleo antigo sem a função). No núcleo das cores (VE.19), a
  contagem das âncoras sem o `ceil` da biblioteca C (truncado + 1 se abaixo de x; no alvo base sem SSE4.1 o `ceil` é
  chamada de função): 280 mil cores 4,6 → 3,0 ms; teste novo nas âncoras e nos vizinhos de 1 ulp.
- Conferência: `tests/test_hachuras_nucleo_ve20.py` (oráculo: as contas em numpy de antes, escritas no teste; atores de
  uma grelha real com e sem o núcleo), no job do núcleo do CI; `igual_diagramas.py` 360 casos iguais à main.
- Pendências: o que sobra na troca da 06-LAZER (~29 ms) é espalhado (linha do diagrama ~1 ms × vários passos, vtk);
  perfil por linha antes de escolher o próximo.
