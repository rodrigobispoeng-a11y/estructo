## 24/12/2026 — PG.67 e PG.68: o pico de memória do pórtico da OBRA-7

- **Problema:** com a PG.66 o maior pico do global da OBRA-7 no notebook passou a ser o do pórtico (6,9 GB no processo dele). Medido
  por etapa na nuvem, eram dois: a que resolve os casos (4,1 GB em uso e 7,1 GB reservados) e a última, que junta os três
  pórticos e faz a 2ª ordem das vigas (5,8 GB).
- **O que é reservado e não se usa:** a SuperLU reserva 3,4 GB para os fatores do pórtico e usa 0,5. No Linux isso não conta na memória
  em uso; no Windows entra no «private bytes», que é o número medido até aqui no notebook, sem ocupar memória física.
- **PG.67, resolver sem o snapshot:** o snapshot (1,2 GB em objetos do Python, que não voltam ao sistema depois de soltos, porque
  sobra alguma coisa viva em cada bloco) é lido por um processo que deixa em arquivo os elementos e as cargas de cada caso; o
  processo que monta, fatora e resolve só lê isso. O fator de um conjunto de rigidez sai antes da montagem do seguinte. A conferência
  dos pivôs lia `lu.U`, e a scipy guardava uma cópia inteira de L e U junto do fator (0,5 GB): agora se esvazia. Vale também para
  o espaço grosso do bloco. Os eixos das barras ficam num dicionário só para os três pórticos.
- **PG.68, 2ª ordem das vigas:** os índices de cada pórtico saem antes do seguinte e o FAVt do enrijecido e do VTN usa os deslocamentos
  já guardados, como a PG.65 fez nos pilares.
- **Medida na nuvem** (OBRA-7, cada etapa sozinha):

  | Etapa | Antes | Agora |
  |---|---|---|
  | Resolver o principal, em uso | 4,1 GB | 2,4 GB |
  | Resolver o principal, reservado | 7,1 GB | 5,6 GB |
  | Juntar e 2ª ordem das vigas, em uso | 5,8 GB | 3,3 GB |
  | Os três pórticos, tempo | 129 s | 133 s |
  | 2ª ordem das vigas, tempo | 84 s | 64 s |

  Cada cópia do pórtico nos processos seguintes: 2,5 → 2,1 GB; arquivo de 0,99 para 0,93 GB. O maior pico do pórtico passa a ser o da
  última etapa (3,3 GB), e o da montagem é de 2,9 GB.
- **Conferência:** os 17 casos dos três pórticos bit a bit, o hash de tudo o que vai no arquivo do pórtico (`df02111cb3dcfa6b`) e os
  fatores das vigas (`66e81a31ab0addc8`) iguais aos da main (5f599f9).
- **Junto com a PG.71 a PG.73 (#2162):** as contas de matriz de lá param o coletor do Python, e os índices soltos ficavam na memória
  (4,4 GB na última etapa). Com o `gc.collect()` depois de soltar os índices, a etapa fica em 2,9 GB e 38 s, com os mesmos dois hashes.
- **Revisão independente:** aprovada. Ficou da revisão: caso com temperatura ou retração no mesmo grupo de rigidez é resolvido à
  parte, e o grupo continua com o ganho.
- **Não medido:** o global completo e o notebook.
- **Testes:** `test_portico_preparado_pg67.py` (oráculo: `resolver_snapshot` de cada caso, bit a bit, e o erro de mecanismo) e o de um
  pórtico por vez em `test_favt_por_portico_d2623.py` (contas à mão do arquivo).
- **Roteiros:** `tools/bench/portico_etapa_pg67.py`; `memoria_processos.py` mostra no Windows também o pico em uso.
- **Fila:** medir no notebook; as pilhas de rigidez (0,4 GB) fora da memória durante a fatoração.
