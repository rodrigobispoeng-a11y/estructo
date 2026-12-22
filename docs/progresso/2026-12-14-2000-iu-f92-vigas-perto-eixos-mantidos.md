## 14/12/2026 — IU.F92: vigas refeitas só com o que está perto; eixos de locação mantidos

Continuação do IU.F91 (Eng. Rodrigo, 14/12/2026: «trabalhe nesses cortes de tempos até atingirmos as metas de
desempenho avançada»).

O que mudou:
- `planta._vigas_perto_do_que_mudou.refeitas_de`: a conta das vigas da roda recebe só os pilares e as lajes cuja caixa
  chega a `MARGEM_VIZINHANCA` (1 m) de uma viga da roda, na mesma ordem. Toda leitura deles nas contas das vigas passa
  antes por uma caixa (`_pilares_perto`, `_caixas_longe`, `_na_caixa`, ponto no pilar do X) e fica a menos de 0,6 m;
  os de longe só custavam a triagem. Sem caixa (sem contorno): entra. Roda vazia: nada a refazer.
- `_desenhar_eixos`: no redesenho por partes os eixos ficam na cena quando os valores lidos saem iguais (eixos visíveis
  com nome e pontos, cor, bolha, estilo, escala, plotagem), todos ou nenhum; ficam fora do «resto» e entram nos
  desenhos mantidos (o estilo da seleção só os repassa se a seleção deles mudou). Escondidos pelo modelo de vista:
  saem. A figura refeita sem cota mantida entra antes do primeiro eixo mantido (as figuras ficam abaixo deles, como na
  planta inteira); a cena guardada do pavimento conta os itens deles.

Medida (OBRA-7, nuvem, 12 repetições, `privado/DESEMPENHO/pt1/ui4b.py`, P50 até o quadro; o ruído da máquina é de
~±15 ms):

| Pavimento | Comando | IU.F91 | IU.F92 |
|---|---|---|---|
| TÉRREO | grip | 262 ms | 207 ms |
| TÉRREO | mover viga | 236 | 214 |
| TÉRREO | apagar laje | 210 | 169 |
| LAZER | grip | 332 | 282 |
| LAZER | mover viga | 293 | 256 |
| LAZER | lançar pilar | 373 | 309 |

Para onde vai o resto (mover pilar no TÉRREO, sem perfilador): comando ~117 ms (figuras da planta 42, dos quais vigas
34; redesenho por partes 63) e pintura ~60 ms (o que o comando mexe de fato: a viga refeita que cruza a planta, os
grips, as cotas; ~540 textos Romans na região).

Oráculos: a conta inteira das vigas (`ESTRUCTO_CONFERIR_PLANTA`, ligado nos testes) e a planta desenhada inteira (retrato
do MS.2). Testes: `tests/test_vazios_mantidos_iu_f91.py::test_eixos_de_locacao_ficam_e_a_planta_sai_igual` e as suítes
da planta por partes. Obras: 124 comandos nos 3 maiores pavimentos de OBRA-7, OBRA-2 e OBRA-3 com a conferência das
vigas ligada, 0 diferenças (`privado/DESEMPENHO/pt1/valida_f91.py`).
