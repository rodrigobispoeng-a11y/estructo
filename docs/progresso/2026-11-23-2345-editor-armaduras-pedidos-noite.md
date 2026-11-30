## 23/11/2026 — Editor de armaduras: pedidos da noite (conjunto do ferro, seleção, escala, laje)

Pedidos do Eng. Rodrigo de 23/11/2026, 19h17–19h45 (Cuiabá), todos no editor de armaduras.

O que mudou:
- O ferro é um conjunto: o Delete apaga a elevação, o croqui, o corte, os textos e a faixa juntos, num só desfazer
  (`comandos_documento.apagar_conjunto`). A viga grava o conjunto (`ObjetoDesenho.conjunto`). Sapata, bloco, pilar,
  muro e escada ainda não gravam: o conjunto é deduzido pela marca do ferro e pelo «N<k>» dos textos. Os círculos
  das barras cortadas desses elementos ficam fora. Na laje cada faixa é um ferro com a chamada nele.
- Juntar/mesclar ferros: uma descrição só, centrada no ferro novo.
- A tabela de ferros inserida aparece fora da plotagem e se move (grip e F4).
- Texto da faixa: a tela põe o texto pela linha de base, e o vão de 1,5 mm é medido até o traço da letra.
- Caixa de seleção (janela e cruzando). Com vários ferros selecionados, bitola e dobras para todos.
- Título editável com dois cliques. Seletor de escala do detalhe: vai para a prancha, e os textos acompanham.
- Grip da faixa: só o traço curto de chamada do próprio ferro acompanha (a face da viga na laje fica).
- Laje: grip no meio da linha da faixa para deslocá-la ao longo do ferro; faixa vazia verde com seta aberta.
- Ponta do ferro arrastada perto de uma borda para no cobrimento. Sem cobrimento no documento: 3,0 cm (viga, CAA II).
- Espaçamento e quantidade da faixa: um recalcula o outro (n·s constante).
- Barra lateral com largura fixa.
- Troca de planta da laje na mesma janela, gravando a edição e mantendo o zoom.
- Escolha do nível sai do topo para o quadro «Níveis» (aba Exibir).
- Prévia da hachura retangular mostra o retângulo inteiro.
- Formas travadas capturáveis ao desenhar (ponto médio, perpendicular e mais próximo com ferramenta ativa).
- Botão TAG: descrição do ferro com chamada, seta nascendo no ferro; dois cliques quebram o texto em duas linhas
  centradas (e juntam de novo). A TAG vai ao DXF e ao PDF (seta cheia, patamar, linhas centradas). A validação do
  documento aceita o estilo «ferro» só na Chamada; antes desta correção a chamada não ia para o DXF.
- Troca de escala reposiciona os textos em relação à linha mais próxima (até 15 mm de papel), escala k.
- Linhas auxiliares na tela com o tipo de linha da plotagem (traço longo, traço curto).
- Miniaturas com as cores da prévia principal (fundo preto).

Testes: só os dos itens (tests/test_apagar_conjunto_ferro.py, test_editor_pedidos_23_11_noite.py,
test_faixa_grip_leader.py, test_mover_linha_faixa_laje.py, test_ferro_encaixa_no_cobrimento.py,
test_espacamento_quantidade_faixa.py, test_adicionar_a_faixa.py, test_anotacoes_no_editor.py,
test_editor_laje_visualizar.py, test_hachura_cad.py, test_tag_do_ferro.py e afins). Suíte completa só depois do ok.
Falhas que já existiam antes deste lote: test_chamadas_planta (título da planta) e test_nivel_planta_desnivel.

Pendências: gravar o conjunto nos geradores de pilar, sapata, bloco, muro e escada (incluir os círculos do corte).
