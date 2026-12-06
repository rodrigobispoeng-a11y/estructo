## 06/12/2026 — LP.6: planta e tabela de cabos das lajes protendidas, cotas e linhas adicionais

Frente «Lajes protendidas», fatia LP.6 (thread «Fazer a LP.6 das lajes protendidas»), empilhada no PR da LP.5b
(#1042).

O que mudou:
- `lajes/cotas_cabos.py` (novo, sem Qt): cotas de altura dos cabos (pontos notáveis do perfil no cabo do meio de cada
  RPU, cruzamentos das 2 direções, linhas adicionais).
- `LinhaCotagemCabos` no pavimento (`modelo/protensao_lajes.py`): comandos com desfazer, validação, arquivo e template.
- `protensao/tabela.py`: `linhas_dos_cabos_de_laje` (cabos iguais agrupados, número da RPU, ponta por ativa, massa);
  `relacao_prancha.linhas_protensao` mantém o nome com `nomes_fixos`.
- `aplicacoes/cabos_laje_desenho.py` (novo): documento «Cabos de protensão» do pavimento (fôrma, cabos como no editor,
  contorno e rótulo da RPU, «nC», número do feixe, cotas, linhas adicionais, título 4 mm e escala), com colocador de
  textos sem colisões; níveis 226–230. Detalhador `cabos_lajes` no grupo das lajes do processamento global.
- Critério novo `lajes_prot_cotas_cruzamentos` (padrão Não).
- Editor, aba Cabos › Outros: «Linhas adicionais» (ícone lp_linhas_adicionais), cotas de altura na tela (texto paralelo a
  cada cabo); Parâmetros de cabos com «Cotas em cruzamentos c/ cabos» e «… com linhas de cotagem» ligados.
- Testes: `tests/test_lajes_protendidas_prancha.py` (10, oráculos à mão).
- D-1234 (hipóteses); próxima dúvida D-1235.

Pendências: comparar lado a lado com a planta e a tabela de aço protendido do TQS; LP.6b (elevações das RPUs na
prancha, corte das ancoragens).
