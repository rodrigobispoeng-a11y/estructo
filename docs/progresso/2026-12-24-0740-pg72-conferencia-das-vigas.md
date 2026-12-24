## 24/12/2026 — PG.72: a conferência das vigas guardadas entre globais

- **Problema:** na OBRA-7 passavam ~185 s entre as flechas e o fim do global. É a gravação das vigas na memória entre globais
  (PG.56): a ida e volta do pickle era conferida pelo texto (`repr`) de todos os números, que levava ~90 % do tempo e segurava
  a trava do Python, ao lado do detalhamento.
- **Correção:** `memoria_global._mesmo_conteudo` compara o SHA-256 do pickle sem identidade dos dois lados (valores exatos,
  tipos e ordem). Se os bytes diferem ou há ciclo, decide o `repr`, como antes. A marca de uma peça que saiu da armação, que o
  pickle perde e o `repr` mostrava, entra na comparação à parte.
- **Medida na nuvem** (14 plantas da OBRA-7 lidas do arquivo): 129 → 21 s, sem nenhuma ida ao `repr`. O global completo e o
  notebook não foram medidos.
- **Arquivo guardado:** muda em bytes e fica menor (nas três plantas comparadas, 3 a 8 %), porque o `repr` abria os diagramas
  compactados antes de guardar. O conteúdo que volta dele é igual ao da main nessas três plantas.
- **Testes:** `test_conferencia_da_memoria_pg72.py` (diferenças de um algarismo, tipo, ordem e matriz grande; ciclo; marca
  perdida; vigas de um global sem processos) e os da memória entre globais.
- **Revisão independente:** aprovada; a ordem dos atributos da armação feita no próprio processo foi acertada por ela.
- **Roteiro:** `tools/bench/conferencia_vigas_pg72.py`.
- **Fila:** flechas; medir PG.70 a PG.72 no notebook.
