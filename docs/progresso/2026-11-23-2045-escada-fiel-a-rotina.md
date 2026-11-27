## 23/11/2026 — Escada lisa fiel à rotina de escadas (D-541) e chamada do estribo do dente

- Pedido do Eng. Rodrigo: o detalhe de escada segue fielmente a rotina de escadas dele (lisa.lsp 1.9). A armação
  (`escada_lisa._armar_com_apoios`) e o corte A-A (`escada_desenho._corte_da_rotina`) foram refeitos pela rotina:
  posições, ganchos, numeração, quantidades, distribuição com ganchos, dobras deslocadas na vertical, medidas e chamadas.
- Oráculo: a E1 à mão e 8 casos rodados no simulador da rotina (fora do repositório); chamadas idênticas e barras do
  corte coincidindo. Comparações lado a lado em `/mnt/project-files/estructo/editor-armadura/escada-rotina/`.
- `Ferro.chamada_abaixo_mm` e `chamada_trecho` (chamada da rotina, 3,5 t abaixo do trecho mais longo);
  `espacamento_chamada` passa a valer também no formato do escritório quando o ferro não tem faixa.
- Muro: chamada do estribo do dente na horizontal embaixo do croqui, duas linhas com a quebra depois do espaçamento
  (`Ferro.chamada_quebra_no_comprimento`).
- Pendências: confirmar o contorno contínuo, a planta e o gancho do pé para cima (D-541); patamares do próprio lance
  (P.6g4), escada em U e leque.
