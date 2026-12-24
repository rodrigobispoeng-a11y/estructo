## 24/12/2026 — K.9d7: barras das escadas com viga em 3D

**O que mudou**
- «Ferros em 3D» na janela das escadas especiais, para os cinco tipos. O degrau em balanço e a viga central, que eram recusados, agora têm a vista com o concreto e
  os avisos de colisão (`colisao/escada_especial_3d._com_viga`, D-2804).
- IFC: as barras das escadas em balanço e espinha de peixe do modelo saíam meia largura para o lado (60 cm numa escada de 1,20 m). Corrigido na exportação, então
  vale também para os detalhes já gravados.
- «Ferros em 3D» do balanço do modelo dava «trecho 2 curto demais para as dobras» quando a barra lateral passava poucos milímetros da mudança de direção: agora ela vai
  reta até a ponta.

**Oráculos** (`tests/test_escadas_com_viga_3d_k9d7.py`): posição das barras, dos estribos, dos U e do concreto pela geometria, à mão no teste; verificação de colisões sem aviso em
cinco conjuntos de medidas; no IFC, as barras dentro da largura dos degraus e da viga.

**Pendências**
- Visual aprovado pelo Eng. Rodrigo em 24/12/2026. Capturas `docs/capturas/K9d7-*.png`, por `tools/bench/capturar_k9d7.py`.
- Já existia: na espinha de peixe do modelo, um dos U da ligação do último degrau sai 3 cm da face da viga de chegada, com 6 cm de barra fora do concreto (a vista acusa). É do detalhe da D-2722.
