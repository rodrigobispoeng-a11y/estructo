## 14/11/2026 — P.7g «atualizar detalhamento» e revisão automática

Pedidos DOC-20 e DOC-21 (13/11/2026).

- `emissao.Folha` ganha o histórico `revisoes` (`RevisaoFolha`: número, data, descrição, emitida) e as alterações
  pendentes `alteracoes` ([natureza, tipo, nome]). `registrar_alteracao` marca a folha emitida como «Atualizar»;
  `descricao_das_alteracoes` escreve «Alterado detalhamento das vigas V101, V110 e V115» (nomes em ordem natural,
  singular e plural, artigo pelo tipo); `atualizar_detalhamento` gera a revisão seguinte aguardando emissão; `emitir`
  grava a pendente ou gera a seguinte (a primeira é «Emissão inicial da prancha»).
- Invalidação: o modelador marca todas as folhas emitidas com o tipo e o nome do elemento (fôrma) ou anotações; um
  documento de detalhe alterado marca só as folhas com vista dele; mexer numa vista marca a folha dela (D-345).
- Carimbo: a tabela de revisões usa o histórico (inclusive a revisão pendente). Arquivo: o histórico vai e volta;
  folha emitida antes, sem histórico, continua válida.
- Tela: faixa vermelha na aba da folha com o que mudou e o botão «Atualizar e confirmar» (grava na alteração das
  configurações, como a lista de emissão); na lista de emissão, a linha em vermelho com «● Atualizar detalhamento» e o
  botão «Atualizar detalhamento».
- Docstrings dos testes de P.7a, P.7c e P.7e com os oráculos do afastamento de 10 mm (estavam com os valores antigos).

Testes: `tests/test_atualizar_detalhamento_p7g.py` (descrição do pedido, ciclo emitir/alterar/atualizar/emitir,
arquivo, invalidação por detalhe, vista e modelador, aba, lista e janela principal).
Capturas: `docs/capturas/P7g-aba.png`, `P7g-lista.png`, `P7g-carimbo.png`.
Pendências: D-345 (aberta), D-341, D-343, D-344.
