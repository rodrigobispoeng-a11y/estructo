## 24/12/2026 — PG.63: o pórtico sai da memória enquanto os pilares são calculados

- **Problema:** no notebook, com a PG.59, a OBRA-7 parou nos pilares por falta de memória. O processo principal sozinho tinha
  7,9 GB, com um job do CI ao lado. Medido na nuvem: o pórtico ocupa 2,9 GB, a 2ª ordem dos pilares (FAVt) o leva a 5,1 GB, e ele
  ficava parado enquanto os lances e a listagem por bitola eram calculados.
- **Correção:** `pilares_do_modelo.esforcos_do_dimensionamento` separa o que lê o pórtico do cálculo dos lances, que só usa os
  esforços. Com pouca memória livre (a mesma regra das vigas e das flechas) o pórtico sai do processo principal e volta do arquivo
  dele para as fundações, com as contas do FAVt já feitas. Com o P-Δ ele fica, porque os casos dele não estão no arquivo.
- **Medida na nuvem** (OBRA-7, 3 processos, pórtico e vigas lidos do último global): pico somado nos pilares e na listagem
  11,9 → 8,0 GB; menor memória livre 3,6 → 6,8 GB. O tempo (1.938 s) não se compara com o da PG.59 (1.581 s): os testes rodaram ao
  lado. Os 1.328 resultados dos lances e as 701 linhas da listagem (`39397ed20630`) são idênticos aos da main (e499b3f).
- **Medida no notebook** (24/12, 16 GB, 3 processos, com os PG.60 a PG.62; jobs do CI ao lado no pórtico e nos blocos): o global
  completo, com pilares e fundações, termina em 4.095 s sem erro de passo (pórtico 878 s, vigas 1.533, pilares e listagem 1.580,
  blocos 949). O principal tem 4,6 GB quando os processos dos pilares abrem (7,9 na PG.59). Pico somado de 11,0 GB, nos blocos.
- **Vigas contra a main:** na nuvem, 44c0fe8 com e sem os PG.60 a PG.63 dá as mesmas 408 vigas (`844f29519b72`); a diferença
  para as medidas de 23/12 (`961bb33f921d`) vem dos cálculos que entraram na main depois.
- **Fila:** o principal chega a 9,2 GB na 2ª ordem dos pilares e a 7,5 GB nos blocos, com o pórtico de novo na memória.
- **Testes:** `test_pilares_sem_o_portico_pg63.py` (oráculo: o mesmo global com o pórtico na memória; nenhum pórtico vivo quando os
  lances começam) e os arquivos de teste que usam o global, o pórtico e os pilares.
- **Para outra frente:** na OBRA-7 a 2ª ordem dos pilares leva mais de 8 min, quase tudo no FAVt dos três pórticos. As vigas já
  calculam parte dele no processo do pórtico, e o arquivo não a traz.
