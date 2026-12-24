## 24/12/2026 — PG.60: o pórtico sai da memória enquanto os pilares são calculados

- **Problema:** no notebook, com a PG.59, a OBRA-7 parou nos pilares por falta de memória. O processo principal sozinho tinha
  7,9 GB, com um job do CI ao lado. Medido na nuvem: o pórtico ocupa 2,9 GB, a 2ª ordem dos pilares (FAVt) o leva a 5,1 GB, e ele
  ficava parado enquanto os lances e a listagem por bitola eram calculados.
- **Correção:** `pilares_do_modelo.esforcos_do_dimensionamento` separa o que lê o pórtico do cálculo dos lances, que só usa os
  esforços. Com pouca memória livre (a mesma regra das vigas e das flechas) o pórtico sai do processo principal e volta do arquivo
  dele para as fundações, com as contas do FAVt já feitas. Com o P-Δ ele fica, porque os casos dele não estão no arquivo.
- **Medida na nuvem** (OBRA-7, 3 processos, pórtico e vigas lidos do último global): pico somado nos pilares e na listagem
  11,9 → 8,0 GB; menor memória livre 3,6 → 6,8 GB. O tempo (1.938 s) não se compara com o da PG.59 (1.581 s): os testes rodaram ao
  lado. Os 1.328 resultados dos lances e as 701 linhas da listagem (`39397ed20630`) são idênticos aos da main (e499b3f).
- **Falta:** medir no notebook o global com os pilares.
- **Testes:** `test_pilares_sem_o_portico_pg60.py` (oráculo: o mesmo global com o pórtico na memória; nenhum pórtico vivo quando os
  lances começam) e os arquivos de teste que usam o global, o pórtico e os pilares.
- **Para outra frente:** na OBRA-7 a 2ª ordem dos pilares leva mais de 8 min, quase tudo no FAVt dos três pórticos. As vigas já
  calculam parte dele no processo do pórtico, e o arquivo não a traz.
