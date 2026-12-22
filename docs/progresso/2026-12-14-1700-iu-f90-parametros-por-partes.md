## 14/12/2026 — IU.F90: parâmetros de visualização pela planta por partes

Continuação do IU.F89 (pedido do Eng. Rodrigo, 14/12/2026: «abrir os parâmetros de visualização trava a tela por
alguns segundos»). Com as linhas de fundo paradas, o OK com um item mudado ainda refazia a planta inteira: os
parâmetros estavam no contexto do redesenho por partes (MS.2), e qualquer mudança apagava a cena.

O que mudou:
- `Estilos.parte` anota, enquanto uma figura é desenhada, cada parte do esquema que ela leu e o resultado
  (`_partes_lidas`). O redesenho guarda isso com a figura e a mantém se todas essas partes saem iguais agora (uma
  conta por parte no redesenho). Os parâmetros saíram do contexto. Todo efeito dos parâmetros passa por `parte`.
- A figura refeita sem figura mantida depois dela vai para antes da primeira cota mantida (antes ia para o fim da
  cena, por cima das cotas; a planta desenhada inteira põe as cotas depois de todas as figuras). O mesmo valia para
  os comandos quando a última figura era refeita.

Medida (2 maiores pavimentos de cada obra, os 42 itens ligando e desligando, `definir_parametros_visualizacao`):

| Obra | main P50 / P95 | IU.F90 P50 / P95 | iguais à planta inteira |
|---|---|---|---|
| OBRA-7 | 1.434 / 3.881 ms | 95 / 1.212 ms | 168 de 168 |
| OBRA-3 | | 26 / 160 ms | 168 de 168 |
| OBRA-2 | | 52 / 386 ms | 168 de 168 |
| OBRA-10 | | 26 / 205 ms | 168 de 168 |

O P95 é de itens que mudam quase toda figura (mostrar lajes, cubetas, faces das vigas): refazer é o resultado certo.

Oráculo: a mesma planta desenhada inteira numa vista nova com os mesmos parâmetros (o retrato do MS.2: tipo, Z, dados,
caixa, caneta, pincel e texto de cada item, na ordem de empilhamento). Teste: `tests/test_parametros_por_partes_iu_f90.py`
(42 itens × 2 no edifício-modelo). Roteiro das obras: `privado/DESEMPENHO/pt1/valida_f90.py`.
