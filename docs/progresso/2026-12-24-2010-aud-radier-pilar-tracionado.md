## 24/12/2026 — AUD: radier com pilar tracionado em parte das combinações

- Erro: `radier.verificar_puncao` tirava em silêncio as combinações de ELU em que o pilar arranca o radier. Só havia aviso quando todas eram de
  tração; com uma de compressão e outra de tração (vento), o radier saía aprovado sem que ninguém soubesse do arrancamento.
- Correção: o pilar tracionado em alguma combinação entra no que não foi verificado, como já acontecia com a estaca, e o radier não aprova. A
  punção das combinações comprimidas não muda.
- Recalcular: radiers com pilar que traciona em alguma combinação de ELU; o aço não muda, mas passam a sair como não verificados.
- Teste: `tests/test_radier_se4.py::test_pilar_tracionado_em_uma_combinacao_fica_registrado`.
