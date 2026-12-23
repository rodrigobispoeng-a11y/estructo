## 23/12/2026 — PG.59: pilares da OBRA-7 sem copiar a memória do principal

- **Problema:** as medidas da PG.57 e da PG.58 iam só até as vigas. Com os pilares, na nuvem, a OBRA-7 chegou a 13,5 GB somados
  e a quase 13 GB de arquivo de troca. Os processos dos pilares nascem do principal (fork), com a memória dele partilhada; a cada
  coleta de lixo completa, o Python escreve em todos os objetos herdados e o Linux faz uma cópia deles para o filho.
- **Correção:** o processo de trabalho congela o que herdou (`processos_trabalho.congelar_herdados`, `gc.freeze`). O coletor só
  visita o que o próprio filho cria. No Windows o filho nasce vazio e quase nada muda.
- **Listagem por bitola (LISPIL) no global:** o arranjo equivalente de cada bitola de cada lance rodava no processo principal, um
  lance por vez. Nos pilares-parede cada arranjo passa pelas faixas da 15.9.3, e na OBRA-7 isso levava perto de 20 min. Agora
  vai aos processos com o As,nec (`_bitolas_no_processo`), a mesma conta.
@@MEDIDA@@
- **Testes:** `test_filho_nao_copia_o_pai_pg59.py` (sem a correção o filho copia 50 MB; com ela, menos de 10) e os arquivos de teste
  que usam a LISPIL.
