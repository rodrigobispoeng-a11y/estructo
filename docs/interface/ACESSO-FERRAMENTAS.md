# Acesso às ferramentas do Estructo — proposta

**Versão 0.1 • 05/11/2026 • Estado: aprovada pelo Eng. Rodrigo em 05/11/2026 (ADR-0003)**

O Estructo vai ter centenas de comandos, centenas de critérios e dezenas de janelas de dados, como
o TQS. Este documento inventaria como o TQS organiza isso (a partir das telas que o Eng. Rodrigo
salvou em `Estructo_v0.1\REF-TQS`, que **não** entram neste repositório público), aponta o que
vale levar do SCIA Engineer e do Revit, e propõe uma organização própria. A ideia não é copiar o
TQS, e sim manter a cobertura dele com menos caminhos para decorar.

Nenhuma tela é implementada por este documento. A reorganização do shell entra no ROADMAP como
item próprio (D.2B) depois da aprovação.

---

## 0. Resumo da proposta

Toda ferramenta do Estructo pode ser alcançada por **três caminhos**, e toda configuração tem
**um único dono**:

| Caminho | Pergunta que responde | Inspiração |
|---|---|---|
| **Pelo fluxo** — barra de etapas à esquerda (Projeto → Modelo → Cargas → Análise → Dimensionamento → Armaduras → Documentação → BIM), cada etapa com o seu ribbon enxuto | "Em que fase do projeto eu estou?" | SCIA (árvore de processo), TQS (Editar → Processar → Visualizar) |
| **Pelo objeto** — selecionou, aparece a aba contextual `Modificar \| Viga`, o inspector e o menu do botão direito com só o que vale para aquilo | "O que eu posso fazer com isto?" | Revit (aba contextual, paleta de propriedades) |
| **Pelo nome** — busca universal (comandos, critérios, elementos, vistas, tabelas) e atalhos de teclado | "Eu sei o que quero, onde está?" | Revit/Office (busca), TQS/SCIA (linha de comando) |

Configuração **perto de onde se usa, guardada num lugar só**: cada grupo do ribbon tem um botão ⚙
que abre a Central de critérios já filtrada naquele assunto. Não existe um botão "Critérios"
separado por sistema como no TQS: existe um editor de critérios com muitas portas.

Decisões propostas (detalhe na seção 8):
1. Barra de etapas vertical substitui a fila de 10 abas atual (Projeto, Modelagem, Vigas, …, BIM).
2. Ribbon de cada etapa com no máximo 7 abas (contando Ver) e grupos em ordem fixa.
3. Aba contextual por tipo de seleção, no lugar das abas "Vigas", "Pilares", "Lajes" com comandos de edição.
4. Barra de opções do comando ativo ("elemento atual" do TQS) logo abaixo do ribbon.
5. Propriedades sempre no inspector, sem diálogo modal de 9 abas.
6. Critérios: Central única + lançador ⚙ por grupo + "Por quê?" em cada valor.
7. Um botão Processar com plano de processamento, no lugar da caixa de "Processamento global".
8. Funcionalidades ativadas por projeto escondem o que não se usa (protensão, pré-moldados, …).

---

## 1. Inventário do TQS (V22, referências salvas em 05/11/2026)

### 1.1 Gerenciador
- **Abas fixas:** Sistemas, Edifício, Interfaces BIM, Ferramentas, Plotagem, Aplicativos, mais
  **uma aba contextual com o nome do sistema ativo** (TQS Formas, Pórtico-TQS, Grelha-TQS,
  TQS Lajes, TQS Vigas, TQS Pilar, TQS Fundações, Escadas-TQS, SISEs, TQS AGC&DP,
  Elementos Especiais).
- **Aba Sistemas:** 15 botões em 4 grupos — Lançamento (TQS Formas); Análise estrutural
  (Pórtico, Grelha); Dimensionamento, detalhamento e desenho (Lajes, Vigas, Pilar, Fundações);
  Sistemas especializados (Escadas, SISEs, AGC&DP, Alvest, PREO, Elementos especiais, Madeira,
  Paredes de concreto, Aplicativos).
- **Padrão das abas de sistema:** quase todas têm os grupos **Editar → Processar → Visualizar**,
  e o primeiro botão é sempre **Critérios**. É o melhor achado do TQS: o engenheiro sabe onde
  procurar em qualquer sistema.
- **Barra vertical à esquerda:** Sistemas, Edifício, Ferramentas, Editar, Processar, Visualizar,
  Plotagem, Ajuda (repete o ribbon).
- **Faixa de ícones** sob o ribbon: ~30 atalhos de sistemas (repete o ribbon de novo).
- **Árvore:** lista de todos os edifícios do disco; dentro do edifício, pastas Gerais, Plantas,
  pastas do usuário (Arquitetura, Escadas, Contenção…), Critérios, Desenhos, Listagens, Dados,
  Espacial, Pilares, Pavimentos (cada um com Vigas, Escadas, Elementos especiais, Critérios,
  Desenhos, Listagens, Dados), Fundações, Infraestrutura.
- **Painel de arquivos com miniaturas:** o que se abre são arquivos (`.DWG`, `.LST`, `.HTM`,
  `.POR`, `.GRE`, `.REP`), agrupados por tipo (Modelo estrutural, Fôrma, Grelha, Relatórios,
  Armação de vigas…).
- **Visualizador DWG**, janela de mensagens e barra com contrato, edifício, pavimento e pasta.

### 1.2 Sistemas (o que cada aba contextual oferece)
| Sistema | Editar | Processar | Visualizar |
|---|---|---|---|
| Pórtico-TQS | Critérios, arquivo, dados de pórtico, imperfeições geométricas | Geração do modelo, pórtico NLFG, planta de cargas, esforços, estabilidade global, relatório de esforços | Visualizador de pórticos, NLFG, análise sísmica/dinâmica, estabilidade global, relatórios |
| Grelha-TQS | Critérios, arquivo, dados de grelha, entrada gráfica | Geração do modelo, extração do desenho, esforços (por carregamento), conversão grelha → MEF | Visualizador de grelhas, grelha não linear, análise dinâmica, relatórios |
| TQS Lajes | Critérios | Grelha/MEF, lajes protendidas, processo simplificado | Editor gráfico, edição rápida de armadura, editor de protendidas, calculadoras, tabela de cabos, faixas |
| TQS Vigas | Critérios, equivalência, subprojeto, dados de vigas | Dimensionar/detalhar/desenhar, MetalCheck, VPRO | Editor gráfico, edição rápida de armadura, diagrama de solicitações, relatório |
| TQS Pilar | Critérios, equivalência, bitolas/área, editor de seções, subprojeto | Dimensionar/detalhar/desenhar, arranque, MetalCheck | Edição rápida, arranques, editor gráfico, relatório |
| TQS Fundações | Critérios, grupo de desenhos, subprojeto, dados e equivalência de sapatas e blocos | Sapatas, blocos | Editor gráfico, edição rápida, relatórios |
| Escadas-TQS | Critérios | Dimensionar/detalhar/desenhar, processo simplificado | Editor gráfico, calculadora de flexão composta, relatórios |
| SISEs | Importar projeto, combinações, sondagens, critérios, editores de fundações | Modelo fundação + estrutura, exportar | Pórticos, resultados, desenhos de verificação, relatórios |
| AGC&DP | Critérios, grupos de desenho, desenho paramétrico, telas soldadas | Desenho paramétrico, lista de ferros, biblioteca de ferros, telas | Editor gráfico, relatórios, telas |
| Elementos especiais | Critérios | Reservatório, blocos de transição | Relatórios |

### 1.3 Modelador estrutural (EAG)
- Programa à parte, com **menu clássico e ribbon ao mesmo tempo** (os mesmos nomes nos dois) e
  uma faixa de ícones com seletor de **Pavimento** e **Nível** sempre visível.
- **17 abas:** Editar, Exibir, Desenhar, Blocos, Modificar, Cotagem, Modelo, Pilares, Vigas,
  Lajes, Fundações, Inclinados, Cargas, Anotações, Preo, 3D, Instalações. Cerca de **240 botões**
  visíveis contando os pequenos.
- **Grupo "Elemento atual"** à esquerda das abas de elemento: campos com os dados que o próximo
  elemento vai receber (viga: número, b, h, DFS, revestimento, carga, referência; pilar: número,
  b1, h1, ângulo, revestimento, referência de inserção; laje: número, h, DFS, carga). Muito bom
  para produtividade, mas fica dentro da aba, não acompanha o comando.
- Grupos das abas de elemento misturam criar, editar trecho, apoios, furos e integração
  (MetalCheck): Vigas = Elemento atual, Inserção, Trecho (segmentar, quebrar, unir, ajustar
  face, mover face, viga × viga, retificar), Apoio (cruzamentos, ligação forçada, articulação),
  Furo, Editar, MetalCheck.
- **Editar** junta coisas de natureza diferente: desfazer, área de transferência, localizar e
  substituir, comparar desenhos, atributos de desenho e plotagem, aceleradores e abreviações de
  teclado, modos ortogonal/grade/captura, níveis de desenho.
- **Modelo:** pavimento atual, regerar, referência externa, copiar planta, transformação global,
  renumerar, modos de captura, filtro, parâmetros de visualização, **consistência da planta**,
  processar o pavimento, visualização 3D.
- **Linha de comando** e mensagens na parte de baixo; o ambiente é de CAD (fundo preto,
  camadas, blocos, cotagem, hachuras) mesmo quando o assunto é engenharia.

### 1.4 Propriedades dos elementos
Diálogos modais com muitas abas, abertos por "Alterar":
- **Pilar (9 abas):** Identificação, Seção (retangular, L, U, circular, poligonal, perfil, com
  figura cotada), Modelo, Grelha/Pavimento, Pórtico, Detalhamento, Cargas, Plantas/Seções, BIM.
- **Viga (8 abas):** Identificação, Inserção, Seção/Carga (com figura de NV, H, L, DFS, EXC e
  seções catalogadas), Modelo, Intersecções, Temperatura/Retração, Detalhamento, BIM.
- **Fundação:** dados gerais (vigas apoiam, pilar fictício, cálice, rebaixo, contorno
  poligonal) e abas Sapata, Bloco, Tubulão com prévia gráfica em planta e corte.

O que funciona: figura cotada ao lado dos campos, catálogo de seções. O que dói: diálogo modal
esconde o desenho, não mostra o efeito antes do OK, e a mesma informação fica espalhada por abas.

### 1.5 Critérios
- Um editor por sistema, aberto pelo botão Critérios de cada aba, com árvore
  (`Concreto\Concepção\Modelador\{Geometria, Cargas, Vigas, Pilares, Lajes, Escadas,
  Instalações}`), pesquisa, botão de informação por parâmetro e relatório.
- Só a parte do Modelador tem **cerca de 100 parâmetros**; os de Pórtico, Grelha, Vigas,
  Pilares, Lajes e Fundações somam várias centenas.
- Vários parâmetros aparecem com o código interno (EXTFIX, EXTMIN, EXTHVG, REDMOV, LEPMOV,
  COMPIS, COMPII, VINPIS, VINPII): o engenheiro precisa saber o código para ler a listagem.
- Não há indicação de quais valores foram alterados do padrão nem de quais resultados dependem
  de cada um.

### 1.6 Tabela de tipos de cargas
Uma tabela por tipo (por área de laje, por área de parede, linear de parede, concentrada), com
título, descrição, permanente e variável em tf, e um navegador das tabelas da NBR 6120 ao lado
para importar valores. Fica num arquivo do edifício (`TABCAR.DAT`).

### 1.7 Processamento global
Caixa única com marcações por sistema (Planta de formas, Grelhas, Pórtico espacial, Lajes,
Vigas, Pilares, Fundações, Escadas, Incêndio, Metálicas, Outros), cada um com 3 a 6 opções, mais
"Limpar", "Forçar reprocessamento" e três atalhos (Somente esforços, Esforços e armaduras,
Pré-moldados). O engenheiro precisa saber o que marcar; o programa não diz o que está
desatualizado.

### 1.8 Combinações
Listagem de texto com 117 combinações e 17 casos simples, matriz de coeficientes e seis grupos
por finalidade (ELU1 vigas e lajes, ELU2 pilares e fundações, FOGO, ELS, COMBFLU fluência,
LAJEPRO flechas de protendidas). Os coeficientes de ELU aparecem divididos por γf = 1,4 (o TQS
analisa com valores característicos e multiplica no dimensionamento), o que confunde quem lê a
listagem sem saber disso.

### 1.9 Balanço
| Manter (é bom no TQS) | Evitar (é o que pesa) |
|---|---|
| Padrão Editar → Processar → Visualizar com Critérios primeiro | Três programas/janelas (gerenciador, modelador, editores) com contextos separados |
| "Elemento atual" com os dados do próximo elemento | O mesmo comando em 3 ou 4 lugares (menu, ribbon, faixa de ícones, barra vertical) |
| Seletor de pavimento e nível sempre visível | 17 abas no modelador; abas de elemento misturando criar, editar e integrar |
| Consistência da planta antes de processar | Propriedades em diálogos modais de 8 a 9 abas |
| Critérios com pesquisa e explicação | Um editor de critérios por sistema; códigos internos à vista; nada indica o que foi alterado |
| Tabela de cargas com consulta à NBR 6120 | Processamento por caixas de marcar sem saber o que está desatualizado |
| Grupos de combinações por finalidade | Navegação por arquivos (DWG, LST) em vez de objetos |

---

## 2. O que levar do SCIA Engineer e do Revit

| Ideia | Origem | Como entra no Estructo |
|---|---|---|
| Árvore/barra de processo na ordem do trabalho (estrutura, cargas, cálculo, resultados, dimensionamento, relatório) | SCIA | Barra de etapas (3.3) |
| Funcionalidades ligadas por projeto; o que está desligado não aparece | SCIA | Funcionalidades (3.12) |
| Painel de propriedades sempre visível, editando a seleção (inclusive múltipla) | SCIA e Revit | Inspector (3.7), já existe base em B.6 |
| Relatório de engenharia vivo, ligado ao modelo | SCIA | Memorial por elemento e edifício (PLANEJAMENTO 7.4), na etapa Documentação |
| Aba contextual `Modificar \| <tipo>` que aparece ao selecionar | Revit | Aba contextual (3.5) |
| Barra de opções do comando ativo | Revit | Barra de opções (3.6), junto com o "elemento atual" do TQS |
| Tipo × instância (Type Selector, editar tipo) | Revit | Tipos de elemento no inspector (3.7) |
| Navegador do projeto: vistas, folhas, tabelas, famílias | Revit | Navegador (3.11) |
| Lançador no canto do painel do ribbon para as configurações daquele assunto | Revit e Office | Lançador ⚙ por grupo (3.8) |
| Atalhos de duas letras, barra de acesso rápido personalizável | Revit | Atalhos (3.9) |
| Modelos de vista, visibilidade e filtros | Revit | Aba Ver fixa (3.4) |

---

## 3. Arquitetura proposta

### 3.1 Regras
1. **Um comando, um lugar fixo.** Cada comando tem um único lugar no ribbon da sua etapa. Pode
   aparecer também na aba contextual, no menu de contexto e na busca, que são caminhos
   derivados, nunca outra cópia do ribbon. Sem menu clássico paralelo nem faixa de ícones.
   Exceção fora das etapas: o Arquivo. As Ferramentas (FER-01, D.2N, 07/11/2026) eram um menu superior; desde
   09/11/2026 são a etapa 11 da barra (FER-03, pedido do Eng. Rodrigo).
2. **Grupos em ordem fixa** em toda aba: `Criar · Modificar · Verificar · Processar · Resultados ·
   Relatório`, com ⚙ no canto de cada grupo que tiver critérios. Grupos vazios não aparecem, mas
   a ordem dos que existem não muda (herança do Editar → Processar → Visualizar do TQS).
3. **Nada some sem aviso.** Comando de funcionalidade desligada aparece na busca com "ativar
   funcionalidade"; comando sem efeito naquele contexto fica desabilitado com o motivo na dica.
4. **Contexto preservado.** Trocar de etapa mantém pavimento, seleção, câmera e inspector
   (contrato 3.3 do PLANEJAMENTO).

### 3.2 Composição da janela
> **Revisão 1 (07/11/2026, ADR-0003):** a barra de etapas passou para uma faixa horizontal logo
> abaixo da barra azul; a lateral esquerda é o painel **Edifícios** (árvore) com a coluna
> **Itens da pasta** ao lado (miniatura + nome por linha, como no TQS); o centro é uma **vista principal única** do item escolhido na árvore, e o clique
> nela abre o modelador (formas, edifício, pavimento) ou o editor gráfico (vigas, pilares,
> lajes). O esquema abaixo é o da aprovação de 05/11/2026; a disposição atual é:
>
> **Revisão 2 (07/11/2026, estudo Estructo × TQS):** o centro virou abas ("Início" + um editor por
> aba); o Início só mostra (duplo clique ou "Abrir no …" abre o editor); clicar numa pasta da
> árvore troca a etapa; Pilares, Fundações e Espacial ficam no edifício e Vigas, Lajes, Escadas
> no pavimento; a coluna mostra os produtos da pasta em seções, com busca, caminho e estado;
> Propriedades e a barra de desenho só aparecem no editor; fundo escuro opcional nas
> Preferências. Detalhes no ADR-0003, Revisão 2.
> ```
> │ ≡ Arquivo │ ESTRUCTO | Obra │ Etapa › Aba │ Pavimento [▾] │ 💾 ↶ ↷ │ 🔎 Buscar… │ Processar │
> │ 1 Projeto │ 2 Modelo │ 3 Cargas │ 4 Análise │ 5 Dimensionamento │ 6 Armaduras │ 7 Doc. │ 8 BIM │
> │ Ribbon da etapa                                                              │Modificar|tipo│
> ├ Edifícios ──────┬ Itens da pasta ┬──────────────────────────────┬ Propriedades ─┤
> │ ▾ Obra           │ Torre›Tipo›Vigas│ [Início] [Vigas • Tipo ×]     │ (só no editor)│
> │   ▾ Edifícios    │ 🔎 Buscar…     │ Vista principal:              │               │
> │     ▾ Torre      │ ▾ Armação (n) ✓│ Vigas • Torre › Tipo          │               │
> │       Espacial…  │ ▾ Relatórios   │ [Abrir no editor]             │               │
> │       ▾ Pavimentos│ ▾ Listagens   │ (duplo clique abre)           │               │
> │         ▾ Tipo › Vigas, Lajes, Escadas                                            │
> │   Critérios …    │                ├ Ocorrências │ Processamento │ Comandos ───────┤
> ```

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ ≡ Arquivo │ Projeto ▾ │ Pavimento [03-TIPO ▾] Nível [+8,40 ▾] │ ↶ ↷ 💾 │ 🔎 Buscar…  │ ▶ Processar │
├────┬───────────────────────────────────────────────────────────────────────────────────┤
│ 1  │ Ribbon da etapa: [Modelo] [Pilares] [Vigas] [Lajes] [Fundações] [Instalações] [Ver] │Modificar|Viga│
│Proj│ ┌Criar─────────⚙┐┌Pavimento──┐┌Verificar─⚙┐                                         │
│ 2  │ │Pilar Viga Laje ││Copiar...  ││Consistência│                                         │
│Mod●│ └────────────────┘└───────────┘└────────────┘                                         │
│ 3  ├───────────────────────────────────────────────────────────────────────────────────┤
│Carg│ Barra de opções: Tipo [V 25/60 ▾] b [25] h [60] DFS [0] Ref [Eixo ▾] p [0,00 tf/m]   │
│ 4  ├──────────────┬──────────────────────────────────────────────┬─────────────────────┤
│Anál│ Navegador    │  Planta                │  3D simultâneo       │ Inspector           │
│ 5 ⚠│  Modelo      │                        │                      │  Tipo / Instância   │
│Dim │  Cargas      │                        │                      │  ▸ Identificação    │
│ 6  │  Vistas      │                        │                      │  ▸ Seção            │
│Arm │  Folhas      │                        │                      │  ▸ Modelo e análise │
│ 7  │  Tabelas     │                        │                      │  ▸ Cargas           │
│Doc │  Relatórios  │                        │                      │  ▸ Detalhamento     │
│ 8  │              ├──────────────────────────────────────────────┤  ▸ BIM              │
│BIM │              │ Ocorrências │ Processamento │ Comandos        │                     │
├────┴──────────────┴──────────────────────────────────────────────┴─────────────────────┤
│ tf · m │ X 12,40 Y 3,85 │ Capturas ▾ │ Ortogonal │ Resultados: 2 desatualizados ⚠      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```
A barra superior ganha o seletor de **Pavimento/Nível** (do TQS) e o botão **Processar**. A
faixa da esquerda é a barra de etapas, com o estado de cada uma (● atual, ⚠ desatualizada, ✖ com
erro, ✓ em dia), ligado à invalidação por dependência (PLANEJAMENTO 8.3).

### 3.3 Barra de etapas
| # | Etapa | Para quê | Substitui no TQS |
|---|---|---|---|
| 1 | Projeto | Dados, edifício, pavimentos, materiais, seções, durabilidade, incêndio, normas, funcionalidades, critérios, bibliotecas | Aba Edifício, editores de critérios, Ferramentas |
| 2 | Modelo | Lançamento físico com 3D simultâneo, referências, eixos, níveis, instalações, consistência | Modelador (EAG) |
| 3 | Cargas | Cargas em planta, casos, combinações, vento, desaprumo, tabela de cargas | Aba Cargas do modelador, tabela de cargas, listagem de combinações |
| 4 | Análise | Modelos analíticos (pórtico IV/VI, grelha, MEF), processamento, resultados, estabilidade | Pórtico-TQS, Grelha-TQS, parte de TQS Lajes |
| 5 | Dimensionamento | Uma aba por tipo de elemento (vigas, pilares, lajes, fundações, outros, protensão), todas com os mesmos grupos | TQS Vigas, Pilar, Lajes, Fundações, Escadas, Elementos especiais, SISEs |
| 6 | Armaduras | Editor de armaduras, colisões, reconciliação após novo cálculo | Editores gráficos e edição rápida de armadura, AGC&DP |
| 7 | Documentação | Vistas, pranchas, anotação, tabelas, memoriais, emissão | Plotagem, Cotagem, Desenhar, Blocos, Anotações |
| 8 | BIM | IFC, federação, BCF, importação do TQS | Interfaces BIM, BCF |
| 9 | Geotecnia | Sondagens, perfil do solo, muros de arrimo, cortinas de estacas (TIP-02; casca até o G13, MuroCalc) | — |
| 10 | Protensão | Vigas protendidas isoladas: lançamento, perdas, dimensionamento, detalhamento (TIP-03; casca até o G13, FNSvigas/VigaCalc). A protensão dentro do edifício continua em Dimensionamento › Protensão | — |
| 11 | Ferramentas | Compactar e restaurar o modelo; editores de folhas e de listagens; modelos de carimbo, notas e blocos de detalhes (FER-01, FER-03, 09/11/2026; sem atalho Ctrl+número) | Aba Ferramentas do gerenciador |

Clicar numa etapa troca o ribbon e o arranjo das vistas (perfil de área de trabalho), nunca abre
outro programa. Atalho: `Ctrl+1` a `Ctrl+9`, e `Ctrl+0` para a 10ª etapa (rev. 3).

### 3.4 Ribbon de cada etapa
A última aba de toda etapa é **Ver** (igual em todas): janelas, vista 3D, cortes, isolar/ocultar,
visibilidade e filtros, modelos de vista, ortogonal/perspectiva, consultar (distância, área, CG,
inércia por pontos). [D.2M, 07/11/2026, no estilo da aba Vista do Revit] Grupos: **Interface** (Interface do
usuário, que liga e desliga os painéis; Tema claro/escuro; Restaurar layout) · **Janelas** (Vistas lado a lado:
só planta, planta e 3D, planta e elevação; Vista 3D em janela separada) · **Vista** (Vista 3D, cortes,
isolar/ocultar, visibilidade e filtros, Parâmetros de visualização com os modelos de vista, Chamada de detalhe) ·
**Consultar**. Cada janela do modelador escolhe o seu modelo de vista na própria barra.

| Etapa | Abas (antes de Ver) | Grupos principais |
|---|---|---|
| 1 Projeto | **Projeto** · **Critérios** · **Bibliotecas** | Projeto: Dados (obra, edifício, pavimentos, corpos e juntas) · Materiais e seções · Durabilidade e incêndio · Normas · Funcionalidades. Critérios: Central de critérios · Alterados do padrão · Comparar com biblioteca · Relatório. Bibliotecas: Aplicar/salvar · Tabela de cargas · Camadas CAD (LAYERST) · Modelos de prancha |
| 2 Modelo | **Modelo** · **Pilares** · **Vigas** · **Lajes** · **Fundações** · **Instalações** | [D.2L, 07/11/2026, abas de lançamento por elemento, como pedido em MOD-11 a MOD-13] Modelo: Pavimentos · Planta · Elementos · Configurações · Consistência (consistência da planta, processar o pavimento, verificar, conectividade) · Visualização · Eixos (eixos, inserir, editar) · Modificar (mover, copiar, rodar, espelhar, selecionar semelhantes). Pilares: Criar (pilar, pilares nos cruzamentos de eixos) · Dados (dados do pilar, seções por planta, vínculos e molas) · Modificar (ângulo e ponto de inserção, renumerar) · Verificar (interferências). Vigas: Criar (viga, alinhada pela face inferior ou superior) · Dados (dados, furos) · Geometria (dividir, unir, retificar pelos eixos, inverter, mover e ajustar face) · Ligações (viga × viga, articular extremos, ligação forçada com pilar, cruzamentos). Lajes: Criar (laje, abertura, furo em capa) · Dados (dados, carregamentos, vinculações) · Capitéis e nervuras · Radier. Fundações: Criar (fundação, estacas) · Dados (dados, cota de topo ou base, alterar) · Pré-dimensionar · Importar. Instalações: furos e shafts, interferências ⚙. Os comandos ainda não implementados avisam "em construção" |
| 3 Cargas | **Cargas** · **Casos e combinações** · **Ações horizontais** | Cargas [D.2L]: Criar (pontual, distribuída, adicional em laje, por área sobre viga-faixa) · Elementos (ler cargas, cargas em pilares, peitoris, empuxo, carga móvel, importar concentradas) · Cobertura e reservatórios (plano de cobertura com tipos de cobertura metálica, de madeira ou de alumínio, catálogo de reservatórios; distribuição de carga só no G05) ⚙. Casos e combinações: casos · grupos por finalidade · gerar · matriz · relatório ⚙. Ações horizontais: vento · desaprumo e imperfeições · sismo · temperatura e retração ⚙ |
| 4 Análise | **Modelos** · **Resultados** · **Estabilidade** | Modelos: pórtico (IV/VI), grelha, MEF de lajes, parâmetros ⚙, gerar · Processar. Resultados: diagramas, deformada, reações, mapas, planta de cargas. Estabilidade: γz, α, P-Δ, não linear, dinâmica ⚙ |
| 5 Dimensionamento | **Vigas** · **Pilares** · **Lajes** · **Fundações** · **Outros** (escadas, reservatórios, blocos de transição) · **Protensão** (só com a funcionalidade ligada) | Em todas, os mesmos grupos: Critérios ⚙ · Dados (equivalência, subprojeto, grupos) · Processar (todos, selecionados) · Resultados (solicitações, verificações, "Por quê?") · Relatório e memorial |
| 6 Armaduras | **Editor** · **Colisões** · **Revisão** | Editor: barras, conjuntos, edição rápida, telas, biblioteca de ferros ⚙. Colisões: verificar, propostas de resolução por situação (D-03), marcadores. Revisão: reconciliação após novo cálculo, comparar revisões |
| 7 Documentação | **Vistas** · **Folhas** · **Anotar** · **Tabelas** · **Emitir** | Vistas: formas, cortes, elevações, detalhes. Folhas: pranchas, carimbo, revisões. Anotar: cotas, textos, etiquetas, hachuras, blocos. Tabelas: quantitativos, lista de ferros, resumo de materiais. Emitir: DWG, DXF, PDF, lote ⚙ |
| 8 BIM | **IFC** · **Coordenação** · **TQS** | IFC: exportar, importar, federar ⚙. Coordenação: BCF, conflitos entre disciplinas. TQS: importar modelo (G04T), comparar com baseline |

Comparação de tamanho: o modelador do TQS tem 17 abas numa mesma janela; a etapa mais cheia do
Estructo (Documentação ou Dimensionamento) tem 6 a 7, e o que é específico de um objeto sai para
a aba contextual.

### 3.5 Aba contextual `Modificar | <tipo>`
Aparece à direita das abas da etapa quando há seleção, colorida com o verde de seleção, e some ao
limpar a seleção. Para seleção de tipos diferentes, mostra só os comandos comuns e um filtro por
tipo.

| Seleção | Grupos |
|---|---|
| Viga | Tipo (trocar, editar tipo) · Trecho (segmentar, quebrar, unir, ajustar face, mover face, retificar) · Apoios (cruzamentos, ligação forçada com pilar, articulação) · Furo · Analisar (dimensionar só esta, "Por quê?") |
| Pilar | Tipo · Seção (trocar forma, ângulo, ponto fixo) · Pavimentos (nasce, morre) · Pilar-parede (faixas) · Furo · Analisar |
| Laje | Tipo · Bordos (fechamento, vínculos) · Aberturas (furo, shaft, recorte, capitel) · Nervuras (inserir, copiar, distribuir) · Radier (estacas) · Analisar |
| Fundação | Tipo (sapata, bloco, tubulão) · Estacas · Pré-dimensionar (selecionadas) · Cotas (topo, base) · Analisar |
| Barra de armadura | Forma da barra · Conjunto · Hospedeiro · Colisões · Reconciliar |
| Vista ou folha | Escala · Modelo de vista · Recorte · Etiquetar tudo |

**Comando de criação ativo (D.2R, 07/11/2026, como o Revit):** ao clicar em Pilar, Viga ou Laje aparece a aba
`Modificar | Colocar <tipo>` no lugar da contextual de seleção, com Selecionar (Modificar, que encerra o comando
como o Esc) e Desenhar (modos de inserção: pilar por ponto, em interseção de eixos e vários em janela; viga por
linha, em cadeia e entre pilares; laje por contorno, ponto interno e retângulo). Os dados do elemento ficam na
barra de opções (3.6) e no painel Propriedades, sem diálogo. Ao encerrar, volta a aba em que o usuário estava.

O menu do botão direito mostra os comandos mais usados da aba contextual, mais Propriedades,
Selecionar semelhantes, Isolar, Ver no 3D, Ocorrências deste elemento e "Por quê?".

### 3.6 Barra de opções do comando ativo
Faixa fina entre o ribbon e as vistas, visível só enquanto um comando está ativo. Mostra os dados
que o próximo elemento vai receber, como o "Elemento atual" do TQS, mas acompanha o comando em
qualquer aba e usa os mesmos campos do inspector (componentes da B.5, com unidade de
apresentação e validação):
- Viga: tipo do catálogo, b, h, DFS, referência (esquerda, eixo, direita), carga linear, nível.
- Pilar: tipo, forma, dimensões, ângulo, ponto de inserção, revestimento, nasce/morre.
- Laje: tipo, h, DFS, carga, vínculos padrão.
- Fundação: tipo, dimensões, cota.

`Enter` aceita, `Esc` cancela o comando, `Tab` passa entre os campos sem tirar o foco do desenho.

### 3.7 Inspector: tipo e instância
- As abas dos diálogos do TQS viram **seções recolhíveis** do inspector, sempre visível e não
  modal: Identificação · Seção · Modelo e análise (vínculos, grelha, pórtico) · Cargas ·
  Detalhamento · Documentação (plantas e seções) · BIM. Campo de filtro no topo do inspector.
- **Tipo × instância** (Revit): "V 25/60" é um tipo do catálogo do projeto; a viga é uma
  instância que pode sobrepor valores. Sobreposições ficam marcadas, como os overrides de seção da
  C.5.
- Cada valor mostra a **origem** (padrão, critério, biblioteca, usuário), como já fazem C.4 a C.7.
- Figura cotada ao lado dos campos de seção e prévia ao vivo na planta e no 3D antes de aplicar.
- Diálogo modal só para assistentes (novo projeto), "Editar tipo" e confirmações que não se
  desfazem.

### 3.8 Configurações em três camadas
| Camada | O que guarda | Onde se acessa | Item |
|---|---|---|---|
| **Preferências do programa** (por usuário e máquina) | Unidades de apresentação, idioma dos rótulos, tema, atalhos, pastas, recuperação automática, perfis de área de trabalho | Arquivo → Preferências | D.1 |
| **Critérios do projeto** (escopo escritório → edifício → pavimento → elemento) | Todos os parâmetros de cálculo, modelagem, detalhamento e desenho | Central de critérios (etapa Projeto) **e** lançador ⚙ de cada grupo, que abre a Central filtrada no assunto; "Por quê?" em cada resultado leva ao critério que o originou | C.7 |
| **Bibliotecas do escritório** | Materiais, seções, conjuntos de critérios, tabela de cargas, camadas CAD, modelos de prancha, atalhos | Etapa Projeto → Bibliotecas | C.8, D.2 |

Regras da Central de critérios:
- A árvore segue as etapas e os tipos de elemento (Modelo › Geometria, Cargas, Vigas…;
  Análise › Pórtico, Grelha; Dimensionamento › Vigas, Pilares…), não os programas.
- Filtros prontos: **alterados do padrão**, **afetam resultados atuais**, **normativos** (com o
  item da norma), **do escopo deste elemento**.
- Nome por extenso; o código interno (quando houver equivalência com o TQS, ex. EXTHVG) aparece
  só como dado auxiliar para a validação do G04T.
- Cada critério declara as etapas que invalida; alterar um critério marca as etapas na barra.

Tabela de cargas: a consulta à NBR 6120 aponta tabela e item e aceita valores digitados ou
importados de uma biblioteca do escritório. As tabelas da norma **não** são transcritas no
repositório (direito autoral).

### 3.9 Busca, atalhos e linha de comando
- **Busca universal** na barra superior (`Ctrl+F`, já existe para comandos na B.4), com
  resultados agrupados: Comandos · Critérios · Elementos (digitar "P12" ou "V3" seleciona e
  enquadra) · Vistas e folhas · Casos e combinações · Ajuda. Comandos mostram o atalho e o caminho
  ("Modelo › Pilares › Criar").
- **Atalhos:** uma letra para os criadores mais usados (P pilar, V viga, L laje, já na B.4) e
  sequências de duas letras para o resto (estilo Revit, ex. `C O` copiar, `M V` mover), todos
  configuráveis com detecção de conflito.
- **Linha de comando** opcional na aba Comandos da área inferior (herança TQS/SCIA), aceitando
  os mesmos identificadores e apelidos da busca.
- **Barra de acesso rápido** personalizável ao lado de salvar/desfazer.

### 3.10 Processar com plano
Um botão **Processar** (`F5`) na barra superior. Antes de rodar, mostra o **plano**: o que está
desatualizado, por quê (a alteração que causou) e o que vai rodar em ordem (ex.: "V12 alterada →
grelha do 03-TIPO → pórtico → pilares P4 e P5"), com tempo estimado. Perfis prontos
(Só esforços, Esforços e armaduras, Completo) e "Forçar reprocessamento" ficam em opções
avançadas. É o "Processamento global" do TQS, mas o programa decide o que marcar a partir da
invalidação por dependência (PLANEJAMENTO 8.3); o engenheiro pode desmarcar etapas.

### 3.11 Navegador do projeto
*(Rev. 1, 07/11/2026: a árvore começa por Edifícios › Edifício › Pavimento › Formas, Pilares, Vigas, Lajes, com as miniaturas da subpasta embaixo e a vista principal mostrando o item escolhido.)*
A árvore da esquerda mostra **objetos, não arquivos**: Modelo (edifício › pavimentos › elementos
por tipo), Cargas (casos, combinações), Análise (modelos, resultados), Vistas, Folhas, Tabelas,
Relatórios e memoriais, Referências (DWG/IFC). Arquivos DWG, DXF, PDF e listagens são saídas
geradas pela etapa Documentação, não o meio de navegar. A lista de obras fica na tela inicial
(Arquivo → Abrir), não na árvore do projeto aberto.

### 3.12 Funcionalidades e perfis
- **Funcionalidades por projeto** (SCIA), na etapa Projeto: concreto armado (sempre), protensão,
  fundações profundas, lajes nervuradas/treliçadas, pré-moldados, alvenaria estrutural,
  incêndio, sismo, instalações, mista aço-concreto. O que está desligado sai do ribbon e da
  Central de critérios. Escopo inicial (vigas, pilares, lajes maciças) = só o essencial ligado.
- **Perfis de área de trabalho** (layout de painéis da B.3): Lançamento, Conferência,
  Detalhamento, Documentação. Cada etapa sugere um perfil; o usuário pode fixar o seu.

---

## 4. Mapa TQS → Estructo

| No TQS | No Estructo |
|---|---|
| Gerenciador: aba Sistemas | Barra de etapas |
| Gerenciador: abas Edifício, Ferramentas | Etapa Projeto; Arquivo → Preferências; menu superior Ferramentas (FER-01, D.2N) |
| Gerenciador: Interfaces BIM | Etapa BIM |
| Gerenciador: Plotagem | Documentação › Emitir |
| Gerenciador: Aplicativos e sistemas especializados (Alvest, PREO, Madeira, Paredes de concreto) | Funcionalidades; fora do escopo inicial |
| Gerenciador: árvore de edifícios e painel de arquivos | Navegador do projeto (objetos) e tela inicial (lista de obras) |
| Gerenciador: janela de mensagens | Área inferior: Ocorrências e Processamento |
| Gerenciador: barra contrato/edifício/pavimento | Barra superior (projeto, pavimento, nível) e barra de estado |
| Barra vertical e faixa de ícones | Não existem (um comando, um lugar) |
| TQS Formas › Modelador | Etapa Modelo (mesma janela, 3D simultâneo) |
| TQS Formas › Processamento global | Botão Processar com plano |
| Pórtico-TQS, Grelha-TQS | Análise › Modelos, Resultados, Estabilidade |
| TQS Lajes | Análise (grelha/MEF) e Dimensionamento › Lajes |
| TQS Vigas, TQS Pilar, TQS Fundações, Escadas-TQS, Elementos especiais | Dimensionamento › uma aba por tipo, grupos iguais |
| SISEs | Dimensionamento › Fundações (interação solo-estrutura, funcionalidade) |
| AGC&DP, editores gráficos, edição rápida de armadura | Etapa Armaduras |
| Modelador › Editar (desfazer, área de transferência) | Barra superior e atalhos |
| Modelador › Editar (localizar, substituir) | Busca universal |
| Modelador › Editar (atributos, aceleradores, abreviações) | Preferências e atalhos |
| Modelador › Editar (ortogonal, grade, captura) | Barra de estado |
| Modelador › Exibir, 3D | Aba Ver (fixa) e vista 3D simultânea |
| Modelador › Exibir › Listar (distância, área, CG, inércia) | Ver › Consultar |
| Modelador › Desenhar, Blocos, Cotagem, Anotações | Documentação › Anotar (no modelo, só cotas temporárias) |
| Modelador › Modificar | Modelo › Modificar e aba contextual |
| Modelador › Modelo (pavimento, referência, copiar planta, renumerar) | Modelo › Pavimentos, Planta e Elementos |
| Modelador › Modelo (consistência da planta) | Modelo › Consistência e painel Ocorrências |
| Modelador › Pilares, Vigas, Lajes, Fundações (inserir; inclinados ficam para o G05A) | Modelo › Pilares, Vigas, Lajes e Fundações › Criar |
| Modelador › Pilares, Vigas, Lajes… (trecho, apoio, furo, alterar) | Aba contextual `Modificar \| <tipo>` |
| Modelador › "Elemento atual" | Barra de opções do comando ativo |
| Modelador › Cargas | Etapa Cargas |
| Modelador › Instalações | Modelo › Instalações |
| Modelador › Preo | Funcionalidade pré-moldados (futuro) |
| Modelador › Anotações › BCF | BIM › Coordenação |
| Diálogos "Dados de pilares/vigas/fundação" | Inspector (seções recolhíveis, tipo × instância) |
| Botão Critérios de cada sistema | Central de critérios + lançador ⚙ por grupo |
| Tabela de tipos de cargas | Projeto › Bibliotecas e Cargas › Cargas ⚙ |
| Listagem de combinações | Cargas › Casos e combinações (matriz visual, grupos por finalidade, coeficientes reais com γf mostrado à parte) |

---

## 5. Regras de crescimento
Para o ribbon não virar o do TQS daqui a três anos:
- No máximo **10 etapas** (eram 8 até a rev. 3 do ADR-0003, 07/11/2026), **7 abas por etapa** (contando Ver), **8 grupos por aba** e **3 botões
  grandes por grupo**; o resto vai em botões pequenos ou listas.
- Todo comando novo declara no registro (B.4): etapa, aba, grupo, tipos de seleção em que vale
  (para a aba contextual), critérios associados (para o ⚙) e palavras-chave (para a busca).
- Comando que não cabe nas regras vai para a aba contextual ou para a busca, não para uma aba nova.
- Aba nova só com justificativa no PROGRESSO (o PLANEJAMENTO 3.2 já pede "necessidade comprovada").
- Teste automático confere os limites e que todo comando aparece na busca.

## 6. Como medir
- **Teste dos 20 comandos:** o Eng. Rodrigo lista 20 tarefas frequentes do TQS; no protótipo,
  cada uma deve ser achada em até 2 cliques a partir da etapa certa ou com 1 busca.
- **Critérios:** de qualquer grupo com ⚙, chegar ao critério certo em 1 clique; de qualquer valor
  calculado, chegar ao critério que o originou pelo "Por quê?".
- **Sem modal de propriedades:** nenhuma propriedade de elemento exige diálogo modal.
- Capturas de cada etapa comparadas com o Conceito A (`design/conceitos/`).

## 7. Impacto no que já existe
- **B.2 (ribbon):** a fila de 10 abas vira barra de etapas + ribbon por etapa. O ribbon já é
  declarativo (`estructo_ui/ribbon.py`, `ABAS`), então muda a declaração, não o mecanismo.
- **B.4 (registro de comandos):** o `Comando` ganha os campos `etapa`, `contexto` (tipos de
  seleção), `criterios` e `palavras`. Os ids atuais (`modelagem.viga`, `projeto.criterios`…)
  podem ser mantidos com apelidos.
- **B.6 (inspector):** a descrição declarativa ganha seções recolhíveis e a marcação tipo ×
  instância.
- **C.7 (critérios):** a tela vira a Central; falta o filtro por assunto (para o ⚙) e o vínculo
  critério → etapas invalidadas.
- **D.1 (configurações):** vira Arquivo → Preferências, com os perfis de área de trabalho.
- PLANEJAMENTO 3.2 a 3.4 atualizados para apontar para este documento ([v0.6]).

## 8. Decisões para o Eng. Rodrigo
1. Barra de etapas vertical (8 etapas) no lugar das 10 abas fixas atuais. *(Rev. 1, 07/11/2026: a barra passou para uma faixa horizontal no topo.)*
2. Cargas como etapa própria (alternativa: aba dentro de Modelo, como no TQS).
3. Dimensionamento com uma aba por tipo de elemento e grupos iguais (alternativa: uma etapa por
   tipo de elemento).
4. Aba contextual `Modificar | <tipo>` ao selecionar.
5. Barra de opções do comando ativo no lugar do grupo "Elemento atual".
6. Inspector não modal com tipo × instância no lugar dos diálogos de propriedades.
7. Central de critérios única com lançador ⚙ por grupo.
8. Processar com plano (substitui o Processamento global).
9. Atalhos: uma letra para criadores + sequências de duas letras; linha de comando opcional.
10. Funcionalidades por projeto escondendo o que não se usa.

Aprovadas (com ou sem ajustes), a reorganização entra como D.2B no ROADMAP, quebrada em
sub-itens, antes do aceite da interface (D.3).
