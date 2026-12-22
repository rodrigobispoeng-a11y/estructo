## 15/12/2026 — PV.1: produtos do pavimento no navegador, com miniatura

Pedido do Eng. Rodrigo (15/12, 04h22–04h24 UTC): ao escolher um pavimento na árvore, ver as armaduras das lajes, a
grelha ELU e a ELS, a prancha da emissão e os quantitativos do pavimento, com a miniatura. Como a pasta do pavimento no
gerenciador do TQS: os produtos entram nos itens da pasta (coluna do meio), não como nós novos na árvore, e cada um
na subpasta do seu tipo (Eng. Rodrigo, 09h33 UTC: «pranchas de vigas ficam dentro da pasta Vigas»).

O que mudou
- `navegador`: a pasta do pavimento fica só com o «Modelo estrutural». Lajes e Vigas: «Armação de …», «Pranchas»
  (folhas da emissão do pavimento pelo conteúdo, `CONTEUDOS_DA_PASTA`), relatórios e listagens. Subpasta nova
  «Grelha» (Grelha ELU e Grelha ELS, «em dia» depois do global). Plantas: «Pranchas» de fôrma, locação e cargas.
  Listagens: «Quantitativos do pavimento». `produtos_da_pasta(extras=, processado=)`; `produtos_das_folhas` (também
  na pasta Desenhos, que continua com todas as folhas).
- `miniaturas_pavimento` (novo): miniatura da grelha (barras em planta coloridas pelo maior |M| das combinações ELU
  ou pelo maior |UZ| das quase permanentes) e da folha (papel, carimbo e as linhas das vistas na posição e escala da
  folha). Só com a grelha do último global (`resultado_do_global`, RR.10): sem ela, o esquema fixo. Desenhadas na
  volta seguinte do laço de eventos (escolher o pavimento não espera); ao clicar no produto, a vista principal mostra
  a miniatura no tamanho da área (a planta viva só fica com a planta de formas escolhida).
- Duplo clique: Grelha ELU/ELS abre o visualizador de grelha no pavimento, na envoltória da finalidade (ELU:
  momento fletor; ELS: deslocamentos da envoltória quase permanente) e com «ELU»/«ELS» no título; Quantitativos abre
  a janela de Relatórios na página nova `materiais/<pavimento>` (totais e taxas, tabela do piso por grupo e bitola,
  peças do pavimento), tirada do mesmo `consumo_do_edificio` do resumo de materiais.
- Corrigido o cabeçalho do diário do RR.10 (base desta pilha), que reprovava o `test_registros_docs`.

Testes: `tests/test_pv1_produtos_pavimento.py` (8; oráculo da cor da grelha somado à mão caso a caso, quantitativos
iguais à linha do consumo), `tests/test_navegador.py` atualizado (seções do pavimento). Roteiro das capturas:
`tools/bench/capturar_pv1.py` (edifício-exemplo processado com o global e o «Gerar detalhamento»).

Grelha no visual do TQS (Eng. Rodrigo, 09h53 UTC: «as grelhas do pavimento não seguem o visual do TQS definido para o
modelo espacial; os diagramas aparecem deitados»): o duplo clique em Grelha ELU/ELS passa a abrir o visualizador de
esforços (o das capturas lado a lado com o TQS V26 de 28/11: perspectiva, diagramas em pé, fundo grafite, paleta e
legenda do TQS) na grelha do pavimento, na envoltória de máximos da finalidade (`escolher_finalidade`); o visualizador
de grelha 2D antigo não foi mexido. A miniatura é a mesma cena (`visualizador_esforcos.cena`) projetada em isométrica.
Corrigido no visualizador: com o sólido desligado e só o pavimento, a cena física não tinha nada mostrado e a câmera
isométrica não se aplicava (a grelha abria vista de cima, com os diagramas deitados); agora enquadra pela caixa dos nós
do modelo analítico.

Ok visual do Eng. Rodrigo em 15/12/2026 11h51 UTC («Aprovado»). A grelha do Estructo é uma só por pavimento (ELU e ELS são as combinações
dela); a ELS não linear das flechas (L.6) continua no botão Flechas.
