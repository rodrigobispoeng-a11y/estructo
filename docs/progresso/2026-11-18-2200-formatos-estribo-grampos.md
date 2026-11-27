## 18/11/2026 — Formatos de estribo, grampos em isométrica e pilar nascendo (pedidos do Eng. Rodrigo)

- 6 ramos: 1 externo + 2 internos («N4/N5» na linha de estribos; formas em escada; corte com o padrão do escritório).
  Oráculo do teste de 6 ramos atualizado pela mudança de critério do Eng. Rodrigo (D-413).
- Estribo fechado (lado de cima sobreposto, C = normal + b) nos vãos com torção; estribo aberto com as pontas para
  dentro e para baixo e a largura embaixo; estribo em C (opção, 2 peças por posição, C = 2b + h, oposta tracejada).
- Grampos de ancoragem desenhados em perspectiva isométrica; grampo também no negativo do apoio extremo (D-414).
- Pilar nascendo: a face de cima da viga não passa sob o pilar de mesma largura; o arranque termina 0,1 cm de papel
  antes da quebra (oráculo do arranque atualizado: 0,65 → 0,60 m).
- PDF e DXF com as 11 variações em /mnt/project-files/estructo/fatia-viga-continua/variacoes/ (fora do repositório).
- Testes: tests/test_vigas_*.py e tests/test_fatia_viga_*.py passando.

Pendências: D-413 (largura do interno 46 × 47, gancho do aberto, quando usar o C), D-414.
- (19h10 UTC) Arranjo das barras extras simétrico entre os ramos (`_extras_simetricos`); perna sobreposta do estribo fechado atravessando toda a largura.
- (19h12 UTC) Estribo aberto: dobra das pontas mais larga (1/4 da largura, mínimo 0,12 cm de papel).
- (19h15 UTC) Grampos dos positivos entre a elevação e a 1ª fila de positivos; grampo do negativo com a inclinação para o vão; chamada ao lado da linha a 45°.
- (19h20 UTC) Tipo de estribo no editor de armaduras: `Viga.tipo_estribo` + menu «Tipo de estribo…» do detalhe
  (refaz pelo cálculo); estribo em C como o exemplo «2x9 N10» (abas a 0,8 da largura, peça oposta tracejada longa,
  largura em cima e embaixo; comparação lado a lado em variacoes/estribo-C-lado-a-lado.png); grampos sempre com a
  isométrica para a direita e para cima, valor da largura do lado de fora; «3x1» = 3 grampos; mudança de seção na
  face do pilar do lado do trecho alterado (entrada da viga).
- (19h22 UTC) Chamada do grampo quebrada depois da bitola (C= embaixo, centrado); grampos dos positivos um pouco mais acima.
