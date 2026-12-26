## 24/11/2026 — Editor de armaduras: retorno do teste local (PR #614)

Retorno do Eng. Rodrigo depois de testar o PR #614 no computador dele:

- Ferramenta Estribo: passa a gravar o croqui padrão do escritório (`ferramentas_ferro.croqui_do_estribo`): no pilar o
  `pilar_detalhe.croqui_estribo` (perna inclinada e ganchos); nos outros detalhes o estribo normal da viga
  (`viga_desenho.forma_estribo_normal`, extraído de `_pontos_forma`). O C é o do estribo real, declarado (esquemático).
- Faixa do pilar não muda mais o quantitativo de outros lances: as faixas irmãs são achadas pela marca do estribo e,
  sem outra faixa, só o croqui na altura da faixa editada muda (`pecas_do_ferro._quantidade_do_croqui`).
- Apagar barra em pilar gravado sem conjuntos (documentos antigos) leva os símbolos da seção do lance dela
  (`comandos_documento._simbolos_do_lance_sem_conjunto`, nível 224, pela distância vertical).
- Quebrar ferro: a chamada da barra em pé fica em pé, ao longo do trecho mais longo (`ferro_desenho.representacao`),
  e a peça nova é defasada uma fila (passo da fila do detalhe) para o lado, automaticamente.

Testes: `tests/test_editor_pedidos_24_11_tarde.py` (novos casos), `tests/test_ferramentas_ferro.py` (dois testes
antigos passaram ao formato novo do estribo, pedido do Eng. Rodrigo), mais os testes de apagar/juntar/forma do ferro.

Pendente: nenhum desta rodada.

Complemento (Eng. Rodrigo «Concordo»): o croqui do grampo do pilar («2x36 N3», «36 N3») acompanha a faixa do estribo
do lance (`pecas_do_ferro.faixas_irmas` chama `_quantidade_do_croqui`, que agora aceita «GxQ»). Os testes de grips do
estribo passam a criar o estribo real direto (a ferramenta grava o croqui padrão); «Quebrar ferro» entrou na lista de
ferramentas do teste de nomes.
