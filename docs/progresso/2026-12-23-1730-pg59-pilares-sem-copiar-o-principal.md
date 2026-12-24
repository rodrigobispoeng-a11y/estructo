## 23/12/2026 — PG.59: pilares da OBRA-7 sem vazamento nem cópia da memória do principal

- **Problema:** as medidas da PG.57 e da PG.58 iam só até as vigas. Com os pilares, na nuvem, a OBRA-7 chegou a 13,5 GB somados
  e a quase 13 GB de arquivo de troca. Os processos dos pilares nascem do principal (fork), com a memória dele partilhada; a cada
  coleta de lixo completa, o Python escreve em todos os objetos herdados e o Linux faz uma cópia deles para o filho.
- **Causa principal, um vazamento:** a seção guarda o `EluNucleo` do Rust, que guarda funções Python, que guardavam a seção. O
  coletor de lixo não enxerga dentro da classe do Rust, e nenhuma seção verificada saía da memória até o processo fechar: 8 mil
  presas e perto de 2 GB num só processo. As funções passam a usar uma cópia leve da seção, sem o núcleo, e o ciclo some. Vale
  também para o Windows. Lição: classe do Rust que guarda função Python não pode fechar um ciclo com quem a guarda.
- **Cópia do principal (só no Linux):** o processo de trabalho congela o que herdou (`processos_trabalho.congelar_herdados`,
  `gc.freeze`), e o principal também fica congelado enquanto os filhos dos pilares trabalham (`sem_copiar_o_principal`); a
  primeira coleta dele copiava 1,5 GB. Sozinho, o congelamento dos filhos não bastava.
- **Listagem por bitola (LISPIL) no global:** o arranjo equivalente de cada bitola de cada lance rodava no processo principal, um
  lance por vez. Nos pilares-parede cada arranjo passa pelas faixas da 15.9.3, e na OBRA-7 isso levava perto de 20 min. Agora
  vai aos processos com o As,nec (`_bitolas_no_processo`), a mesma conta.
- **Medida na nuvem** (OBRA-7, pilares com 3 processos, com pórtico e vigas lidos do último global; main e499b3f × PG.59):
  pilares e listagem 2.160 → 1.581 s; pico somado 13,5 → 11,9 GB, e a main ainda usou arquivo de troca; o maior processo de trabalho
  4,5 → 2,5 GB; menor memória livre 1,2 → 3,6 GB. As 701 linhas da listagem por bitola são idênticas (`39397ed20630`).
- **Conferência dos lances:** 1.326 dos 1.328 resultados são idênticos por inteiro. Nos outros dois a armadura e as verificações
  são as mesmas; muda só o texto do motivo de 12 arranjos recusados. Já era assim na main: o motivo guardado (PG.22) depende de o
  processo ter calculado o mesmo lance antes sem o filtro das faixas do pilar-parede.
- **Falta:** medir no notebook o global com os pilares.
- **Testes:** `test_filho_nao_copia_o_pai_pg59.py` (sem a correção o filho copia 50 MB; com ela, menos de 10) e os arquivos de teste
  que usam a LISPIL.
