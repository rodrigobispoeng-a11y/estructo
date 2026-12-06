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
  «nC», número do feixe, cotas, linhas adicionais, título 4 mm e escala), com colocador de
  textos sem colisões; níveis 226–230. Detalhador `cabos_lajes` no grupo das lajes do processamento global.
- Critério novo `lajes_prot_cotas_cruzamentos` (padrão Não).
- Editor, aba Cabos › Outros: «Linhas adicionais» (ícone lp_linhas_adicionais), cotas de altura na tela (texto paralelo a
  cada cabo); Parâmetros de cabos com «Cotas em cruzamentos c/ cabos» e «… com linhas de cotagem» ligados.
- Testes: `tests/test_lajes_protendidas_prancha.py` (10, oráculos à mão).
- D-1234 (hipóteses); próxima dúvida D-1235.

Ajustes pedidos pelo Eng. Rodrigo ao ver a 1ª versão (06/12/2026):
- planta plotada só com os cabos (sem RPU nem RTE);
- elevação a 50 cm das pontas e a cada 100 cm (critérios), texto perpendicular ao cabo;
- botão «Adicionar elevação e cotas» (ícone lp_elevacao_cotas): elevação e cotas em cadeia da distância entre os
  pontos no cabo escolhido ou no do meio de cada RPU (`CaboLaje.cotar_elevacao`, com desfazer);
- grip do cabo em planta preso a 1/12 (`lajes_prot_inclinacao_grip`); «Gerar todos» sem desvio automático
  (`lajes_prot_desviar_ao_gerar` padrão «Não»).
- retas pontilhadas perpendiculares ao feixe em cada ponto de elevação, o texto ao lado delas; correção: os textos
  girados da planta de cabos iam em graus num campo em radianos (`DesenhoPlanta.angulo`);
- editor: «Cabos principal / secundária / 2 direções» (aba Cabos › Visualizar) e botão «Camadas» (RPU, RTE, cabos,
  número, elevações, cotas, cruzamentos, linhas adicionais, diagramas); botão «Desviar em furos e pilares» retirado
  (cartão do Eng. Rodrigo).

Pendências: comparar lado a lado com a planta e a tabela de aço protendido do TQS; LP.6b (elevações das RPUs na
prancha, corte das ancoragens).
