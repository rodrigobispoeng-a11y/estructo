## 24/12/2026 — PG.71: 2ª ordem global dos pilares da OBRA-7 em matrizes

- **Problema:** com o PG.70, a 2ª ordem global (FAVt do pórtico principal, do enrijecido e do VTN) passou a ser a maior parte
  da etapa dos pilares: 103 s na nuvem e mais de 8 min no notebook.
- **O que custava:** 80 % era montar uma tupla por barra, por caso e por conjunto de pontos (180 mil barras, 21 vezes) para os
  deslocamentos locais. Os pórticos auxiliares ainda liam as cargas de novo a cada caso de vento, e o coletor de ciclos do
  Python percorria o pórtico inteiro a cada passada.
- **Correção:** `gama_z_em_vetores` faz uma vez o que só depende da barra e tira o resto das matrizes dos resultados
  (`Tabela`) e das cargas; `mapa_do_auxiliar` guarda as cargas do pórtico durante as combinações; o coletor fica parado
  durante as somas. Se algum número foge do float do Python, vale a conta barra a barra de antes.
- **Medida na nuvem** (pórtico da OBRA-7 lido do arquivo, um fio de álgebra): esforços do dimensionamento 103 → 30 s; 57.360
  esforços e os avisos idênticos aos da main. O notebook não foi medido.
- **Testes:** `test_gama_z_em_vetores_pg60.py` ganhou a comparação em bytes com a conta barra a barra, com e sem momento
  concentrado, e os arquivos de teste de γz, FAVt, deslocamentos e flechas.
- **Também vale para** a 2ª ordem das vigas, que usa as mesmas somas no processo do pórtico.
- **Revisão independente:** aprovada (800 pórticos sorteados, 18.400 saídas iguais em bytes às da main).
- **Roteiro:** `tools/bench/segunda_ordem_pg71.py`.
- **Fila:** ~185 s entre as flechas e o fim do global; flechas.
