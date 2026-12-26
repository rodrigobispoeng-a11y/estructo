# ADR-0003 — Arquitetura de acesso às ferramentas
Estado: Aprovado por Eng. Rodrigo em 05/11/2026 (as dez decisões da seção 8, sem ajustes); revisão 1 em 07/11/2026 (disposição da janela, ver abaixo) | Proposto em: 05/11/2026 | Gate: G00 (Fase D, antes do aceite da interface D.3)

## Problema
O programa final terá centenas de comandos e de critérios, como o TQS (só o modelador do TQS V22
tem 17 abas e cerca de 240 botões; só os critérios do modelador são cerca de 100). A fila atual de
10 abas fixas do ribbon (B.2) não escala: cada tipo de elemento vira uma aba, e criar, editar,
processar e configurar ficam misturados. O Eng. Rodrigo pediu uma forma melhor de acessar as
ferramentas, mesclando ideias do SCIA Engineer, do TQS e do Revit, sem copiar o TQS.

## Alternativas consideradas
1. **Ribbon por disciplina, estilo TQS** (uma aba por sistema/elemento, Critérios em cada uma).
   Familiar, mas repete comandos e critérios por sistema e cresce sem limite.
2. **Ribbon por tarefa, estilo Revit** (abas Estrutura, Anotar, Analisar, Gerenciar, Modificar +
   aba contextual). Escala bem para edição, mas não mostra o fluxo de cálculo nem o que está
   desatualizado.
3. **Árvore de processo, estilo SCIA** (navegação pelo fluxo do cálculo). Mostra a ordem do
   trabalho, mas esconde a edição gráfica atrás de menus.
4. **Proposta: fluxo + contexto + busca.** Barra de etapas na ordem do trabalho (SCIA), ribbon
   enxuto por etapa com grupos em ordem fixa (padrão Editar → Processar → Visualizar do TQS),
   aba contextual e barra de opções (Revit), inspector não modal com tipo × instância,
   Central de critérios única com lançador ⚙ por grupo e busca universal.

## Evidências
- Inventário de 40 telas do TQS V22 (Gerenciador, sistemas, Modelador, diálogos de propriedades,
  critérios, tabela de cargas, processamento global, listagem de combinações), resumido em
  `docs/interface/ACESSO-FERRAMENTAS.md` seção 1. As telas ficam fora do repositório público.
- Mecanismos já prontos no Estructo: ribbon declarativo (`estructo_ui/ribbon.py`), registro
  central de comandos com pesquisa e atalhos (B.4), painéis com layout salvo (B.3), inspector
  declarativo (B.6), critérios como objeto com origem e escopo (C.7).

## Restrições
PLANEJAMENTO 3 (Conceito A, contrato de interação), 7.2 (critério como objeto), 8.3
(invalidação por dependência); Windows; PySide6 (ADR-0002); nenhum texto ou tabela de norma
transcrita no repositório; nenhuma tela do TQS no repositório.

## Escolha proposta
Alternativa 4, descrita em `docs/interface/ACESSO-FERRAMENTAS.md` (seções 3 e 5), com as dez
decisões da seção 8 daquele documento.

## Consequências
- O ribbon da B.2 é redeclarado por etapa; o registro de comandos ganha etapa, contexto de
  seleção, critérios associados e palavras-chave.
- A tela de critérios da C.7 vira a Central, com filtro por assunto e vínculo com as etapas.
- A D.1 vira Arquivo → Preferências.
- Novo item D.2B no ROADMAP (reorganização do shell), antes do aceite D.3.
- Limites de crescimento verificados por teste (etapas, abas, grupos, comandos na busca).

## Revisão 1 — 07/11/2026 (pedido do Eng. Rodrigo)
Ao ver a tela do D.3, o Eng. Rodrigo recusou a barra de etapas vertical à esquerda e a área
central dividida em Planta e 3D. Mudou só a disposição; as dez decisões continuam valendo.
- **Barra de etapas:** sai da esquerda e vira uma faixa horizontal logo abaixo da barra azul,
  acima do ribbon (mesmas 8 etapas, `Ctrl+1` a `Ctrl+8`). Muda a decisão 1 só na posição.
- **Lateral esquerda = painel Edifícios:** árvore de edifícios (Projeto › Edifícios › Edifício ›
  Pavimento › Formas, Pilares, Vigas, Lajes; depois Critérios, Materiais, Seções e os demais
  nós) e, numa **coluna ao lado** (painel "Itens da pasta"), os itens da subpasta selecionada em
  lista vertical, miniatura e nome em cada linha, como o Gerenciador do TQS (ajuste do mesmo dia).
  Clicar numa miniatura seleciona o item na árvore; duplo clique abre o editor dele.
- **Área central = vista principal única:** mostra o item escolhido na árvore (3D da estrutura,
  3D do pavimento, planta de formas ou o grupo de elementos). Sem seleção, a estrutura inteira.
- **Clique na vista abre o editor:** planta de formas, edifício e pavimento abrem o modelador
  (etapa Modelo); vigas, pilares e lajes abrem o editor gráfico do elemento (etapa Armaduras).
  A Planta + 3D simultâneo do objetivo G05A passa a ser o arranjo **dentro do modelador**, não a
  tela inicial.
- Enquanto não houver renderer (ADR do G02), a vista e os editores ficam "em construção" e as
  miniaturas são esquemas fixos por tipo, não o modelo do usuário.

## Revisão 2 — 07/11/2026 (estudo Estructo × TQS, recomendações adotadas)
O Eng. Rodrigo adotou as recomendações do estudo comparativo com o Gerenciador do TQS (Claude Doc
"Estructo × TQS: estudo do layout da tela inicial"). Muda o comportamento da Revisão 1:
- **Editor em aba da mesma janela (1a):** a área central é um conjunto de abas; "Início" é a vista
  principal e não fecha. Abrir um editor cria (ou reabre) uma aba "Vigas • Torre › Tipo",
  "Modelador • Torre › Tipo" etc. Não há janela separada como no TQS.
- **Início só para ver (3a):** clique simples na árvore ou na coluna seleciona e mostra; abrir o
  editor é duplo clique (na vista, na árvore ou no item da coluna) ou o botão "Abrir no
  modelador / Abrir no editor" da vista. Clique simples na vista não abre mais nada.
- **Pasta muda a etapa (2a):** clicar (com o mouse) numa pasta da árvore leva à etapa e à aba
  dela: Edifício, Pavimentos e pavimento → Modelo; Espacial → Análise; Pilares, Fundações,
  Vigas, Lajes, Escadas → Dimensionamento, na aba do elemento. Seleção feita pelo programa
  (busca, abrir projeto) não troca a etapa.
- **Árvore como no TQS (4a):** Edifício › Espacial, Pilares, Fundações, Pavimentos › pavimento ›
  Vigas, Lajes, Escadas. Pilares e fundações ficam no edifício porque atravessam pavimentos; a
  planta de formas é o próprio pavimento (abre o modelador).
- **Coluna Itens da pasta:** mostra os produtos da pasta (desenhos, relatórios, listagens,
  plantas), não repete as subpastas da árvore. Seções recolhíveis com contagem, campo de busca,
  caminho clicável no topo (a pasta "Pavimentos" fica de fora para caber) e marca de estado por
  item (✓ em dia, ⚠ desatualizado, ✎ editado, ○ sem cálculo). Enquanto não houver cálculo, as
  seções de armação aparecem vazias ("nenhum item ainda"). Miniaturas de 72 px.
- **Perfis de área de trabalho:** no Início aparecem Itens da pasta e uma barra de estado de
  navegação (Edifício, Pavimento, Item); no editor aparecem Propriedades e a barra de desenho
  (linha de comando, X/Y/Z, capturas). Propriedades deixa de aparecer no Início.
- **Fundo da vista (5a):** branco por padrão; opção "Fundo escuro nas vistas" nas Preferências.

## Revisão 3 (07/11/2026): etapas Geotecnia e Protensão
Decisão do Eng. Rodrigo no cartão de 07/11/2026 (opção "Etapas 9 e 10 sempre visíveis"), para os pedidos TIP-02 e
TIP-03 (docs/interface/PEDIDOS-07-11-2026.md):
- A barra passa de 8 para **10 etapas**, sempre visíveis: 9 **Geotecnia** (sondagens, muros de arrimo, cortinas de
  estacas; onde o MuroCalc entra) e 10 **Protensão** (vigas protendidas isoladas; FNSvigas e VigaCalc). Limite do
  teste: `LIMITES["etapas"] = 10`.
- Atalhos `Ctrl+9` (Geotecnia) e `Ctrl+0` (Protensão).
- As duas começam em casca: os comandos avisam "em construção" até os motores do G13.
- A protensão de elementos do edifício continua em Dimensionamento › Protensão; a etapa 10 tem ids próprios
  (`protensao_isolada.*`), para não haver um comando em dois lugares.
- Rejeitadas: etapas só para edifícios do tipo especial (recomendada, não escolhida) e abas dentro das etapas atuais.

## Revisão 4 (09/11/2026): etapa Ferramentas
Pedido do Eng. Rodrigo em 09/11/2026 (FER-03, docs/interface/PEDIDOS-09-11-2026.md): o menu superior Ferramentas
(FER-01, D.2N) vira a etapa **11** da barra, sempre visível, com os grupos Modelo, Editores e Modelos de desenho.
`LIMITES["etapas"] = 11`. Sem atalho Ctrl+número (Ctrl+1 a Ctrl+0 ficam com as 10 primeiras; editável em Atalhos).

## Revisão 5 (16/11/2026): grupo Interface sai da aba Ver
Pergunta do Eng. Rodrigo em 16/11/2026 (thread «Interface e funções»): a aba Ver aparece em quase todas as etapas;
tirá-la ou movê-la? Decisão no cartão: **manter a aba Ver em todas as etapas, sem o grupo Interface**. A aba Ver fica
com Janelas, Vista e Consultar (o que se usa em qualquer etapa). O grupo Interface (painéis, tema, restaurar layout,
minimizar ribbon, área máxima) passa a abrir a aba da etapa 11 Ferramentas; tema e restaurar layout também ficam no
menu Arquivo. Atalhos e ids dos comandos não mudam.

## Revisão 6 (24/12/2026): abas quase vazias reunidas (R.13)
Pedido do Eng. Rodrigo em 24/12/2026 («otimização na interface do programa»). Projeto, Cargas, Análise, Armaduras e
Documentação ficam com uma aba, e no BIM IFC e Coordenação viram uma. Quando falta largura, os botões pequenos ficam
primeiro só no ícone, da direita para a esquerda, e só depois o grupo vira menu. Aba sem comando pronto tem o nome em cinza;
os comandos em construção continuam à vista (decisão de 06/12/2026). Com a planta aberta, o pavimento se troca só na linha dela;
o seletor do topo volta nas outras guias e fica quando há mais de um edifício. Ids e atalhos dos comandos não mudam.

## Condição de revisão
Rever se o teste dos 20 comandos (seção 6 do documento) falhar no protótipo, ou se alguma etapa
precisar de mais de 7 abas.

**Revisão de 09/11/2026 (decisão do Eng. Rodrigo):** a etapa Modelo ganha a aba Desenho (formas de construção,
textos e símbolos) e o limite passa a `LIMITES["abas_por_etapa"] = 8` (contando a aba Ver). Ver D-45.
