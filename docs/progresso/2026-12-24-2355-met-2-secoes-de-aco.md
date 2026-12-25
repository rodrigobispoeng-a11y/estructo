## 24/12/2026 — MET.2: propriedades das seções de aço e catálogos de soldados e tubos

Data: 24/12/2026 23h55 (Cuiabá). Frente MET, dúvidas D-3040..3049.

**O que mudou**
- Pacote novo `estructo/aco`: `materiais.py` (aços do Anexo A da NBR 8800:2024, E, G, γa1 e γa2), `parede_fina.py` (propriedades de linha média
  aberta, com ramificação, sem converter unidade) e `secoes.py` (`secao(nome)`, em metros).
- `perfis_metalicos.py`: 683 perfis novos. CS (122), CVS (132) e VS (174) da NBR 5884; tubos quadrados e retangulares (166) e circulares (89)
  da tabela da Tuper. As listas dos objetos paramétricos continuam com as famílias de antes: nenhuma tela muda.

**Conferência**
- W e HP: 85 perfis contra o catálogo do TQS do escritório (fora do repositório). Maior diferença em ix 0,3 % e em iy 0,5 %; o raio tirado da
  área fica a 3 % do raio do catálogo. No teste, sete perfis contra a tabela publicada, com zx, zy e torção.
- CS, CVS e VS: as 428 medidas e designações iguais às do catálogo do TQS; no teste, CS 350 × 128 e CVS 850 × 355 contra tabela publicada.
- U, Z e Ue: empenamento e centro de cisalhamento contra as fórmulas fechadas. Tubos e I monossimétrico: conta à mão.
- U laminado contra o AISC, tabela 1-5: centroide relido em duas tabelas na internet; torção, empenamento e r0 citados do manual, sem reler o original.

**Pendências**
- O raio de dobra dos U e Ue é o interno igual à espessura; o gerador dos dobrados da MET.7 pode substituí-lo (falta a NBR 6355, D-3041).
- Fichas de norma (MET.1) entram junto com o motor da MET.3 e da MET.4.
