## 25/11/2026 03h20 UTC — Folha da lista de emissão: Pan, enquadrar, menu, Redistribuir, Sair e salvar

Pedidos do Eng. Rodrigo (thread «EMISSÃO», 24/11 23h15 Cuiabá).

O que mudou:
- Pan com a roda pressionada: o arrasto da vista (`VistaFolha.arrastar(ponto, pixel)`) tinha o mesmo nome do Pan
  da `VistaDesenho2D` (`arrastar(dx, dy)`) e o escondia; passou a `arrastar_vista`. Dois cliques na roda enquadram a
  folha inteira (o comportamento do editor de armaduras, que agora chega à folha).
- Seção transversal sem as barras em corte na folha: `grupo_do_documento` juntava os itens do Qt de cima para baixo e
  invertia o empilhamento; a hachura cheia da seção (primeira no DXF) ficava por cima das barras e do estribo. Agora a
  ordem é a do DXF (o mesmo do DXF e do PDF emitidos, que já saíam certos).
- Delete com um detalhe escolhido tira o detalhe da folha (o atalho global de Delete da janela engolia a tecla).
- Menu do botão direito sobre o detalhe: Abrir no editor, Mover, Copiar, Excluir. Mover/Copiar como no CAD: o
  detalhe segue o cursor a partir do ponto clicado, clique esquerdo coloca, Esc cancela.
- «Redistribuir» (`montagem.redistribuir`): reorganiza as vistas que já estão na folha pela regra da montagem
  automática (ordem natural do nome, ou maior primeiro com «Otimizar a área útil»), mantendo escala e recorte; um
  Ctrl+Z desfaz.
- «Sair e salvar»: grava o projeto (pede o arquivo se for o primeiro) e fecha a aba da folha.

Testes: `tests/test_folha_navegacao_25_11.py` (novo) e `tests/test_folha_p7c.py` (só o nome `arrastar_vista`).
Capturas: `docs/capturas/emissao-*.png`.

Pendências: validação visual do Rodrigo.

## 03h35 UTC — segunda rodada (pedidos de 23h27–23h31 Cuiabá)
- Alinhamento ao mover (`folha.alinhar`): bordas e centros dos desenhos vizinhos, a 8 px de tela; linhas auxiliares
  tracejadas enquanto alinhado; ao soltar (arrastar, Mover, Copiar) o desenho fica na posição alinhada.
- «Adicionar detalhe típico»: vários de uma vez na biblioteca (Ctrl/Shift, OK); cada um vira documento do projeto
  e entra como detalhe da prancha: faixa livre do pé (área reservada, se houver), senão onde couber, senão do lado de
  fora à direita do papel. Vista inteira fora do papel não sai no DXF, no PDF, na relação do aço nem na escala do
  carimbo (`folha.vistas_impressas`).
- Conflitos (`folha.conflitos_da_folha`): desenho fora da prancha, sobre outro desenho, sobre o carimbo, sobre área
  reservada ou sobre a relação do aço. O detalhe fica todo em vermelho e a folha não salva, não «sai e salva», não
  emite (Emitir pula com aviso; «Emitir escolhidas» da lista também). O típico inteiro fora do papel não é conflito.

## 03h45 UTC — exclusão com confirmação e tarja «Desenho fora do projeto»
- Delete/Excluir na folha pede confirmação; o detalhe de armadura que fica sem nenhuma folha ganha a tarja diagonal
  vermelha «Desenho fora do projeto» (nível 251, mesma geometria da tarja IGUALADO), na mesma diferença da exclusão.
- A tarja nunca vai à folha (`na_folha`), a montagem automática não traz o desenho de volta, a árvore mostra ⛔ «fora
  do projeto»; inserir o desenho numa folha de novo tira a tarja.

## 03h50 UTC — espaçamentos à mão
- Menu «Espaçamentos» na barra da folha (23h40: menu próprio, não uma linha fixa; «Aplicar» grava): entre desenhos ↔ e ↕ e até a borda (os critérios de pranchas
  `espacamento_horizontal`, `espacamento_vertical`, `afastamento_moldura`), com predefinições nomeadas
  (`estructo/desenho/espacamentos_folha.py`, arquivo `espacamentos-folha.json` na pasta das bibliotecas, ao lado dos
  detalhes típicos) e «Salvar como…». Mudou um valor ou escolheu uma predefinição: pergunta se reorganiza a folha
  (Redistribuir).

## 6ª rodada (25/11/2026, 23h40 Cuiabá): desenho fora do projeto pela árvore e nomenclatura das folhas
- Botão direito no ⛔ (Itens da pasta): «Voltar para a folha de origem» (o documento guarda `folha_de_origem` ao sair
  da folha; volta e a folha se reorganiza pela numeração, `folha.voltar_para_folha`, um Ctrl+Z) e «Pôr em folha nova»
  (`folha.folha_nova_para`: conteúdo pela categoria, nome padrão, primeiro formato preferido em que o desenho cabe).
- Documentação › Folhas › «Nomenclatura das folhas»: por conteúdo, nome padrão (com {planta}) e formatos em ordem de
  preferência (`CriteriosPranchas.nomes_folhas`, `formatos_folhas`); «Criar folha» passa a sugerir os dois. A janela
  dos critérios de distribuição não apaga mais campos que ela não mostra (`replace`).
- Testes: tests/test_folha_fora_do_projeto_25_11.py (7). Capturas emissao-14 a emissao-16.
- Pendente (pedidos da mesma noite): fase da folha na lista de emissão (estudo preliminar, básico, executivo,
  liberado para obra); folhas montadas só em «Gerar detalhamento», com escolha livre do que gerar.

## 7ª rodada: fase da folha e tarja «projeto não liberado»
- `Folha.fase` (estudo preliminar, projeto básico, projeto executivo, liberado para obra; padrão executivo, hipótese);
  lista de emissão com a coluna «Fase» e «Trocar fase» nas escolhidas.
- Tarja do escritório (bloco «TARJA-NÃO-LIBERADO» do TARJA.dxf enviado pelo Eng. Rodrigo, só o bloco, em
  `estructo/desenho/dados/tarja-nao-liberado.dxf`, gravação no repositório autorizada por ele) sobre o carimbo até
  «Liberado para obra»: tela, DXF (bloco na camada NAOLIBERADO) e PDF (cores do desenho). Critérios
  `tarja_nao_liberado` e `camada_nao_liberado`.
- Os fixtures das saídas antigas (P.7a, P.7c, P.7l) passam a criar a folha liberada para obra: o que eles conferem
  (camadas, cores, posições) não muda; a tarja tem teste próprio. Nenhum oráculo mudou.

## 8ª rodada: Gerar detalhamento, «(com erro)», revisão na liberação e fase no código
- Documentação › Folhas › «Gerar detalhamento» (`desenho/gerar_folhas.py`): escolha livre (fôrmas, armaduras de
  fundações, pilares, vigas, lajes, escadas, contenções) e pavimentos; usa a folha não emitida do mesmo conteúdo e
  pavimento ou cria com a nomenclatura; continuação; uma ação do desfazer. O processamento global não cria folhas
  (nunca criou: as 26 folhas do exemplo vêm do script do modelo).
- Propriedades da folha: «(com erro)» em vermelho ao lado do elemento em conflito na folha ou com erro da Central no
  elemento ligado ao detalhe (`propriedades_folha.erros_dos_elementos`).
- `emissao.trocar_fase`: passar a «Liberado para obra» põe a folha emitida em «Atualizar» com «Liberado para obra» na
  revisão; as outras trocas não geram revisão.
- Decisão do Eng. Rodrigo (cartão, 25/11/2026): a fase no código da folha. Padrão `{disciplina}-{fase}-{pavimento}-
  {numero:02d}` (EST-PE-TER-09; EP, PB, PE, LO); projeto salvo com o código antigo do padrão passa ao novo ao abrir.
  As expectativas de código dos testes P.7b, P.7c, P.7f e P.7l mudaram por essa decisão (critério aprovado por ele).
