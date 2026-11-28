## 29/11/2026 — T.6b: divergência da tabela de ferros do TQS na Central de avisos

- `tqs/conferencia.py`: `avisos_da_tabela` (frente do modelo na Central, origem «importação do TQS»): um erro TQS-TAB
  por posição dos detalhes gravados no edifício que não confere com a tabela de ferros do TQS (o mesmo `comparar` do
  T.6a: aço, ø, quantidade, C ± 1 cm), com o link do elemento. Não gera detalhe novo.
- `posicoes_divergentes(edificio, elemento)`: os N divergentes, para o T.7 não os converter em ferro do editor (não há
  ainda o passo de conversão; a marca fica pronta para ele).
- Leitura do item: no DWG nativo a posição já é ferro do detalhe; «não vira ferro» vale para o editor (T.7). O detalhe
  continua desenhado como o TQS o desenhou, com o erro na Central.
- Testes: `tests/test_tqs_tabela_central_t6b.py` (3; oráculo: a tabela escrita à mão contra a S1 importada).
