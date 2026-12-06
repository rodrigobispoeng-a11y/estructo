## 06/12/2026 — LP.5a: cabos em planta das lajes protendidas

Frente «Lajes protendidas», fatia LP.5a (thread «Lançar os cabos em planta das protendidas»), empilhada no PR da LP.4c
(#1035).

O que mudou:
- `modelo/protensao_lajes.py`: `CaboLaje` (guardado em `Pavimento.cabos_laje`, comandos com desfazer, arquivo,
  validação, template e ponte TQS fora da fatia), `cabos_da_rpu` (um por feixe no espaçamento da RPU, número da RPU,
  ancoragens pela RPU), `ancoragens_invertidas`, `ancoragem_na_ponta`, `dica_do_cabo`, `consistencia_dos_cabos`.
- `lajes/cabos_planta.py`: alongamentos por ponta pelo atrito (9.6.3.3.2.2) e `gerar_todos` pela elevação de cada RPU.
- Editor, aba «Cabos» como o EAGLPRO: Gerar todos (pergunta antes de regerar), Alterar dados («Dados de Cabos»),
  Inserir ativa/passiva, Inverter ancoragens (clique, «L» linha, «W» janela; Enter conclui), Parâmetros de cabos
  (numeração, 1 ou 2 direções); Geral › Visualizar › Cabos; dica do cabo sob o cursor (e no rodapé). Os botões da
  LP.5b (Inserir cabo, pontos, intermediária) e a Vista espacial (LP.8) ficam desligados. 11 ícones novos lp_*.svg.
- D-1232 (hipóteses); próxima dúvida D-1233.

Testes: `tests/test_lajes_protendidas_cabos.py` (oráculos à mão do alongamento: reto, puxado dos dois lados e com
curvatura parabólica; cabos da RPU, ancoragens, inverter, arquivo, desfazer, consistência, Gerar todos pela elevação) e
3 testes novos em `tests/test_lajes_protendidas_editor.py`.

Pendências: LP.5b (edição dos cabos, interferências, 2 direções cruzando); conferir D-1232 no TQS (alternada, dupla).

Correção (06/12/2026, pedido do Rodrigo «verifique o desenho do cabo lado a lado com capturas»): o desenho do cabo em
planta foi refeito pelas medidas das capturas do EAGLPRO (`cabos_planta.linhas_do_cabo`): cordoalhas tracejadas a 8 cm,
paralelas por 65 cm e convergindo em 50 cm; ativa com placa 36 cm fora da ponta e cunha de 23 cm por cordoalha;
passiva com a placa na ponta. D-1232 item 4 atualizado.

Regras do Rodrigo (06/12/2026 15h40 Cuiabá): a seta da RPU marca a ponta ativa e os cabos a seguem, salvo os invertidos
(trocar a ancoragem da RPU leva os cabos junto, num comando só, com os alongamentos da elevação); até 4 cordoalhas, uma
flecha por cordoalha; acima de 4, uma flecha com «nC» na frente dela (D-1151, D-1232).
