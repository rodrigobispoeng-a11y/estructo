## 19/12/2026 — SF.1: folha desatualizada e «Atualizar folha»

Pedido do Eng. Rodrigo (19/12/2026): as pranchas geradas pelo «Gerar detalhamento» ganham cotas e acabamento, mas
edições posteriores no modelador ou nas armaduras não chegavam a elas; ele quer o status «desatualizado» e que atualizar
o detalhamento leve as modificações às pranchas.

**Como era:** só a folha EMITIDA passava a «Atualizar» (revisão da emissão, P.7g). A planta, o corte e as notas da folha
são desenhos guardados (`planta_folha`), refeitos só ao emitir; o «Gerar detalhamento» de novo não mexia nas folhas que
já existiam. Os detalhes de armadura já eram vivos na folha (P.7a), mas nada dizia que a folha tinha ficado para trás.

**O que mudou:**
- `Folha.desatualizada` (lista [natureza, tipo, nome], gravada no arquivo): marcada em `invalidacao` a cada diferença,
  em qualquer status da emissão. Fôrmas, locação, cargas, cortes e perspectivas: a planta delas (ou o edifício) mudou
  (a mesma regra do D-345). Armação: um detalhe dela mudou (editor, processamento; só verificar não marca) ou a fôrma
  de um elemento detalhado nela mudou (posição no modelo, id gravado pela aplicação, nome do pilar/fundação, lajes do
  pavimento na planta de armação), lendo os documentos sem montar (M10). Os desenhos da própria folha (planta, corte,
  notas, tabela) e a disposição das vistas não marcam. Desfazer não tira a marca (conservador, como o D-21).
- Tela: coluna «Desenho» na lista de emissão (⚠ Desatualizada em âmbar com o que mudou; o vermelho segue sendo da
  revisão), ⚠ na árvore e faixa âmbar na folha aberta com «Atualizar folha».
- `atualizar_folhas` (janela principal): refaz planta, corte e notas pelo modelo de agora com a marca da emissão (EM.19:
  o que não mudou não é refeito), otimiza os textos rápidos das lajes, renderiza as perspectivas que mudaram, tira a
  marca (`invalidacao.marcar_refeitas`) e avisa a folha com desenho sobreposto. A posição, a escala e o recorte das
  vistas ficam. Hipótese conservadora: a folha de armação com fôrma de elemento mudada continua desatualizada enquanto
  o processamento global estiver pendente (os esforços e o detalhe são da fôrma antiga).
- «Gerar detalhamento»: caixa «Atualizar as folhas já geradas que ficaram desatualizadas (n de N)», marcada por padrão,
  pelas etapas e pavimentos escolhidos (`gerar_folhas.desatualizadas_das_etapas`); a emissão tira a marca das que emite.

**Medida (edifício-exemplo, `tools/bench/capturar_sf1.py`):** depois do «Gerar detalhamento», 0 de 31 folhas
desatualizadas; altura da V1 do Tipo: comando 11 ms; marcadas a planta de fôrmas do Tipo, a folha de vigas do Tipo, os
cortes e as perspectivas; «Atualizar folha» na planta de fôrmas: 3,1 s, a folha de vigas segue esperando o global.

**Testes:** `tests/test_folhas_desatualizadas_sf1.py` (16).

**Pendências:** nenhuma; ok visual do Eng. Rodrigo em 19/12/2026 («aprovado»).
