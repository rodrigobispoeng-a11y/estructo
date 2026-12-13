## 13/12/2026 — IU.F82 Comando do modelador sem montar os documentos guardados

Achado ao repartir o comando do modelador (3º ranking de desempenho, parte A.3): no OBRA-7, o 1º comando depois de
abrir a obra montava e conferia os 509 documentos de desenho que o M10 (D-1950) deixa guardados sem montar.

Quem montava:
- `comandos._instantaneo` (rollback do `Historico.executar`): `list(lista)` de cada lista do edifício percorria a
  `ListaDocumentos`, que monta cada item ao entregá-lo.
- `tag_inteligente.tags_afetadas` (tags vivas, CD.4): percorria todos os documentos para achar as tags do que mudou.

O que mudou:
- `_instantaneo`: `list.copy(lista)` (itens crus). O documento ainda não montado não muda no comando (o comando monta
  antes o que altera) e volta como estava no rollback; os campos dos `Pendente`s não entram no instantâneo de tudo.
- `tags_afetadas`: o documento guardado sem tag para os ids que mudaram (vínculos lidos das anotações do dicionário
  guardado, o mesmo que a montagem copia) fica sem montar; com tag, é montado e segue como antes. Dicionário fora da
  forma esperada: monta, como antes.

Testes (oráculos do caminho antigo): `test_documentos_sob_demanda_m10.py::test_comando_do_modelador_nao_monta_os_documentos`
(mover, desfazer, refazer e comando recusado sem montar; documentos iguais aos montados pelo caminho antigo) e
`test_tag_viva_05_12.py::test_tag_viva_de_documento_guardado_sem_montar` (o documento com a tag da V1 é montado e a tag
fica «V1»/«14/50» e volta a «14/40» no desfazer, oráculo à mão do arquivo; o documento sem tag dela fica sem montar).

Medida (nuvem, só o comando, OBRA-7): 1º mover pilar depois de abrir 2.951 → 1.087 ms (o resto é a 1ª validação e
importações, que na janela já rodaram ao abrir); 2º e 3º iguais (116–124 ms); documentos montados 509 → 0.
