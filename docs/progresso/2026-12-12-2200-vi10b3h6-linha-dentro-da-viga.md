## 12/12/2026 — VI.10b3h6 vigas do 04-TIPO_02 da OBRA-8 junto dos pilares-parede (D-2121, D-2122)

- Item: fila do VI.10b3h6 (vigas do 04-TIPO_02 × VGESFS/RELGER da rodada de 12/12) e item (2) da fila da D-1941.
- Medição: grelha do 04-TIPO_02 contra o FOR0006M.GRE/.Lst do TQS V26 e pórtico da OBRA-8 com a comparação das vigas
  (scripts na pasta privada da obra).
- Mudou (atrás do critério `grelha_nervurada_celulas_tqs`, padrão 0):
  - D-2121: a linha do centro de célula ou a nervura da nervurada que cai dentro da largura de uma viga paralela corre
    por dentro dela (não é cortada pela faixa) e as linhas que cruzam a viga ganham nó nela. Conferido no .GRE: as mesmas
    9 vigas do piso têm essas linhas no TQS e no Estructo (V308 5,42 m nos dois; V309, V312, V313, V314, V318, V325,
    V328, V901).
  - D-2122: essa linha, a mais de 5 cm do eixo da viga, atravessa o pilar até o nó do centroide (D-1931 estendida à
    nervurada): V325 × P3 como o nó 3170 do TQS. A 5 cm ou menos segue a D-1940 (G7 da viga, nó 1949 do TQS no P8).
- Resultado (critério ligado, 04-TIPO_02): 308 dentro / 216 fora → 310 / 214. V325: Vsd 85/116 → 180/237 kN (TQS
  188/245), R mín no P3 +14 → −267 kN (TQS −277), R máx +78 → −84 (TQS −170); fora 21 → 19. Grelha: V325 no P3
  +7 → −317 kN, nó do centroide 437 kN (TQS −378 / +549).
- Sobra: V333/V335/V320/V311/V315 não têm linha dentro da viga no TQS; a diferença delas é outra (fila no HANDOFF).
- Teste: `tests/test_grelha_celula_dentro_da_viga_d2121.py` (laje em L e P7 no meio da viga, oráculos à mão); os 48
  arquivos de teste da grelha passando.
