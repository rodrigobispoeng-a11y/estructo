## 20/12/2026 — IU.F155: conta das vigas por partes igual à inteira depois do grip em viga inclinada

Frente do modelador, item 2 da fila do HANDOFF (diferenças da conta por partes que a main já tinha). Com
`tools/bench/igual_planta.py` AJUSTAR=1 (150 comandos aleatórios, sementes 153 e 1531), a main dava diferenças em
OBRA-1, OBRA-2 e outras duas obras. As duas investigadas tinham a mesma causa:

- OBRA-1 TÉRREO, grip na V25 inclinada esticando na mesma reta: o canto da outra ponta, arredondado a 6 casas, passou
  de −6,105711 para −6,10571; a V13, que encosta nesse canto, ficava com as faces vistas da vez anterior.
- OBRA-2 COBERTURA, grip na V111 inclinada: o ângulo do apoio dela na V143, a 6 m da ponta, 1,123302714075443 ×
  1,1233027140754153.

O IU.F118 marcava como mexido só o pedaço ganho ou perdido quando o lado fica na mesma reta; no lado inclinado a
direção, refeita com o comprimento novo, muda no último algarismo.

**O que mudou:** `planta._pedacos_do_lado`: só o lado na horizontal ou na vertical (antes e depois) fica com o pedaço;
o inclinado conta inteiro (com os vizinhos, como o lado que muda de direção). `_vertices_mudados`: na 2ª passada, os
vértices do contorno da viga mexida que mudaram também põem na conta as vigas que chegam a eles (de perto ou não).

**Provas:** `tests/test_vigas_por_partes_inclinada_iu_f155.py` (pedaços e vértices conferidos à mão; grip numa viga
inclinada comprida igual à conta inteira). `igual_planta.py` AJUSTAR=1, OBRA-1, OBRA-2, OBRA-3, OBRA-7 e outras duas obras
importada, sementes 153 e 1531: diferenças da conta das vigas 14 → 0. Grip sem custo a mais (`vigas_da_roda.py`,
A/B: OBRA-7 LAZER 12,1 → 11,7 e esticando 6,1 → 6,0; OBRA-2 COBERTURA 9,1 → 9,1; OBRA-1 TÉRREO 3,6 → 3,5 ms): as vigas
compridas da OBRA-7 estão na horizontal ou na vertical.

**Pendências:** OBRA-1 semente 1531 ainda dá uma diferença nas linhas do pavimento de baixo (IU.F121, depois de apagar
uma viga no 02-SUPERIOR): um pedaço de 5 mm de uma aresta da planta de baixo que fica sobre a borda da cobertura (a
folga), escondido na conta inteira e visível na guardada, sem nenhum contorno mudado a menos de 1,3 m: empate do Clipper
com a aresta colinear à borda; sem efeito visível. Roteiro novo `tools/bench/vigas_apagar_perfil.py` (a conta das vigas
depois de apagar uma viga, com cProfile): apagar V423 no LAZER faz 28 alvos (18 cruzam a V423, 14 encostam nas lajes
L407 e L419 que abrem), ~20 ms sem tela.
