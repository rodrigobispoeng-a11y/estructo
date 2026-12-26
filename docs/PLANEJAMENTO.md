# ESTRUCTO — Planejamento integrado

**Versão 0.22 • 24/12/2026 • Documento único e evolutivo**

Este arquivo **substitui** o `PLANEJAMENTO.md` v0.4 e a especificação `Arquitetura integrada de análise estrutural.md` v1.0. O conteúdo dos dois foi fundido sem perda de requisitos; as fases 0–10 e os gates G00–G15 viraram uma única sequência (seção 16). Os acréscimos da revisão crítica de 05/11/2026 estão marcados com **[v0.5]** para facilitar a conferência; os da organização das ferramentas (inventário do TQS), com **[v0.6]**; os do padrão de desenho de armação (DXFs de exemplo do TQS), com **[v0.7]**; os pedidos de 07/11/2026 sobre modelador, vistas, documentação e emissão, com **[v0.8]**; a meta de equivalência ao TQS Pleno, com **[v0.9]**; o preparo para controle por IA via MCP, com **[v0.10]**; os objetos de volumetria (sólidos 3D sem caráter estrutural), com **[v0.11]**; o editor gráfico e de armaduras (ADR-0007), com **[v0.12]**; o dimensionamento e o detalhamento de lajes como frente própria, com **[v0.13]**; os blocos sobre estacas como frente própria, com **[v0.14]**; a importação de edifício detalhado do TQS, com **[v0.19]**; o plano de validação independente do TQS, com **[v0.20]**; as automatizações das plantas de fôrmas pedidas em 05/12/2026 (acréscimo de 05/12), com **[v0.21]**; o que estiver marcado **[proposta]** ainda depende de decisão do Eng. Rodrigo.

Este documento planeja o trabalho. Não registra como implementados recursos futuros, não certifica motores existentes, não executa validação normativa e não demonstra equivalência ao TQS. Ainda não houve execução de solver, comparação numérica com o TQS nem benchmark do visualizador.

| Parte | Seções |
|---|---|
| A. Produto | 1 Direção e objetivos • 2 Estratégia de entrega • 3 Interface Conceito A |
| B. Engenharia | 4 Fluxo e entrada • 5 Lançamento com 3D simultâneo • 6 Análise • 7 Robustez e critérios transparentes |
| C. Integração | 8 Modelo único, contratos e revisões • 9 Reaproveitamento • 10 Arquitetura e pilha |
| D. Produção | 11 Armaduras • 12 Colisão de armaduras • 13 Documentação e pranchas • 14 Visualizador 3D • 15 IFC |
| E. Execução | 16 Gates e roadmap • 17 Primeiro marco • 18 Backlog • 19 Validação contra o TQS • 20 Riscos e decisões • 21 Perguntas abertas • 22 Normas e referências • 23 Histórico |

---

# Parte A — Produto

## 1. Direção do produto

O Estructo será um aplicativo desktop para modelagem, análise, dimensionamento e detalhamento de estruturas de concreto armado e protendido. O fluxo principal será o lançamento por pavimento, com planta e modelo tridimensional ativos e sincronizados. O objetivo não é apenas obter diagramas: é preservar a coerência entre o que foi lançado, calculado, dimensionado, editado e emitido, com identidade e revisão rastreáveis do modelo físico até a prancha.

O escopo final reúne edifícios de concreto armado e protendido: pórtico espacial, estratégias equivalentes aos Modelos IV e VI do TQS, grelhas, elementos de superfície, vento, combinações, envoltórias, estabilidade, segunda ordem e construção incremental. A cobertura será liberada por capacidade validada. Recursos avançados e seus limites aparecerão explicitamente; não haverá um comando genérico de "análise completa" que ignore fenômenos não implementados.

### 1.1 Decisões confirmadas pelo usuário
- **TQS como referência absoluta** de fluxo, análise e dimensionamento e **baseline principal de validação comparativa**. A equivalência será demonstrada por casos versionados, não presumida.
- [v0.9] **Equivalente ao TQS Pleno em limitações e recursos** (decisão de 09/11/2026, seção 1.3).
- **Modelos IV e VI** contemplados, com critérios e discretização compatibilizados na comparação com o TQS.
- **Conceito A** como identidade comum das telas, com coerência de navegação, ferramentas, seleção e propriedades em todos os módulos.
- Geometria física realista, sobretudo de armaduras, e interoperabilidade IFC.
- **Trimble Connect** como referência de fluidez e qualidade do visualizador.
- ~~**Eberick** como referência de organização dos desenhos de pilares~~ [v0.15, 12/11/2026] substituído pelas **pranchas de pilares do escritório** (dois DXFs enviados pelo Eng. Rodrigo, na pasta privada; decisão D-231).
- **Revit** como referência da mecânica de vistas, anotações e pranchas associativas, dentro do fluxo principal do TQS, com acabamento diretamente no modelador.
- **Editor de armaduras do TQS** como referência de propriedades, grips, formas, distribuição, posições e tabelas, vinculadas à geometria 3D.
- Reaproveitar os componentes pertinentes dos projetos em `D:/OneDrive/PROJETOS/.PROGRAMAÇÃO`.
- Refinar este roadmap à medida que protótipos e validações produzirem evidências.

Papel de cada referência: Revit orienta a mecânica documental; as pranchas do escritório, a composição dos pilares (antes, o Eberick; D-231); Trimble, a navegação 3D; o TQS, o fluxo, a análise, o dimensionamento e o editor de armaduras. **Nenhuma referência substitui o TQS no aceite de análise e dimensionamento.**

### 1.2 Objetivos finais e como medi-los [v0.5]

Os cinco objetivos declarados pelo usuário em 05/11/2026 governam as prioridades. Cada um passa a ter dono no roadmap (gate) e métrica.

| Objetivo | Métrica de aceite | Gates responsáveis |
|---|---|---|
| O1. Robustez e segurança do TQS | Bateria CT/CT-C aprovada por grandeza; zero resultado liberado com mecanismo, não convergência ou dado inválido; catálogo de consistência com severidade; snapshot e trilha de auditoria por emissão | G00, G01, G04–G10, G15 |
| O2. 3D simultâneo ao lançamento | Latência edição→3D ≤ 100 ms por elemento e ≤ 500 ms por replicação de pavimento tipo (provisório); nenhuma divergência planta/3D/árvore/inspector nos cenários | G02, G05A |
| O3. Visualizador fluido como Trimble Connect | ~60 quadros/s com p95/p99 registrados no conjunto de 10 mil barras; seleção ≤ 100 ms; corte e isolamento sem travamento; no hardware de referência | G02, G14V |
| O4. Pranchas com eficiência Revit | Pranchas de formas e de armaduras de um pavimento geradas, revisadas e emitidas a partir do modelo, sem redesenho; tempo e cliques medidos contra o fluxo atual do escritório | G03, G11A |
| O5. Armaduras realistas, colisão e critérios transparentes | Comprimentos e massas reproduzíveis; colisões e violações de espaçamento/cobrimento detectadas nos casos CT-20 a CT-23; todo número dimensionado com "por quê?" navegável | G03, G03A, G10, G10A |

### 1.3 Meta de equivalência: TQS Pleno [v0.9]

Decisão do Eng. Rodrigo em 09/11/2026: o Estructo será **equivalente ao TQS Pleno** em limitações e
recursos disponíveis. A tabela de comparação, recurso a recurso, está em
`docs/validacao/EQUIVALENCIA-TQS-PLENO.md`. Ela foi tirada da tabela pública de pacotes do TQS
(versão 26) e mostra para cada recurso a meta, o gate e a situação.

- Os limites numéricos do Pleno são capacidade mínima, não teto. São eles:
  - 80 pavimentos;
  - 600 pilares por edifício e 80 lances por pilar;
  - 600 vigas e 1000 lajes por pavimento;
  - 21 apoios por viga;
  - 32 000 nós na grelha e no pórtico;
  - 600 elementos de fundação;
  - fck até 500 kgf/cm² em vigas e lajes e até 900 kgf/cm² em pilares.

  Eles viram casos de desempenho no G02, no G05A e no G04/G05.
- Todo recurso marcado no Pleno entra no escopo final; os opcionais do TQS (protensão, sísmica)
  viram funcionalidades opcionais. O que só existe no Advanced ou em outro pacote fica além da meta,
  sem bloquear a equivalência. É o caso dos pilares e vigas metálicos e dos pilares mistos (decisão de 09/11/2026: atualização futura, junto com estruturas de madeira; em 25/12/2026 o Eng. Rodrigo mandou implementar os perfis metálicos: ROADMAP fase MET, `docs/analise/PERFIS-METALICOS-ESCOPO.md`), da fluência e retração na análise, do Alvest, das paredes de
  concreto e dos pré-moldados. [v0.22] O edifício pré-moldado ganhou frente própria (ROADMAP fase PRE,
  `docs/analise/PRE-MOLDADO-ESCOPO.md`) e continua fora da meta de equivalência.
- Recursos que passam a ter gate:
  - análise de conforto;
  - empuxo;
  - variação de seção no vão;
  - arranque em separado;
  - escada;
  - blocos de transição;
  - telas soldadas;
  - radier estaqueado sem detalhamento;
  - interação solo-estrutura simplificada (sapatas, tubulões, estacas).
- A equivalência continua sendo demonstrada por casos (seção 19), contra a V22 plena. Esta meta não
  declara paridade de nenhum recurso.

### 1.4 Princípios de engenharia
- Toda fórmula cita norma ou referência bibliográfica. Toda verificação nova tem teste com oráculo independente; o oráculo nunca é ajustado para o código passar.
- Ambiguidade normativa ou falta de dado não é preenchida por invenção: registra-se a dúvida e adota-se a hipótese mais conservadora, marcada como tal.
- Separação entre geometria válida, regra construtiva atendida, dimensionamento aprovado e aprovação humana.
- Exemplos de demonstração nunca preenchem silenciosamente um projeto real.

## 2. Estratégia de entrega [v0.5]

O roadmap técnico (seção 16) leva muito tempo até o primeiro dimensionamento integrado. Para que cada etapa já produza algo utilizável no escritório e testável em projeto real, as entregas se agrupam em versões com valor próprio. **Decisão D-01, tomada pelo Eng. Rodrigo em 05/11/2026: começar como complemento do TQS (R1 com geometria e esforços importados) e chegar à análise própria por etapas, a partir do R3.**

| Versão | Valor para o usuário | Gates |
|---|---|---|
| R0 Fundação | Ligação viga–pilar armada, editável em 2D/3D, com prancha mínima e IFC | G00, G01, G02, G03 |
| R1 Detalhamento com esforços importados | Importar geometria e esforços do TQS (formatos textuais documentados), detalhar vigas e pilares com barras reais, ver em 3D, detectar colisões e emitir pranchas de armação | G03A, G04T, G10A (vigas e pilares) |
| R2 Modelador de pavimento | Lançamento por pavimento com 3D simultâneo, plantas de formas associativas, IFC do pavimento; [v0.13, D-130] lajes maciças detalhadas com esforços importados do TQS | G05A, G11A (formas), G10L (maciças, esforços importados) |
| R3 Análise própria linear | Pórtico espacial, ações, combinações e Modelo IV validados contra o TQS | G04, G05, G06, G07 |
| R4 Edifício completo | Modelo VI, estabilidade e segunda ordem, dimensionamento integrado, reconciliação e produção; [v0.13, D-130] lajes com esforços próprios e os demais tipos | G08, G09, G10, G10L, G11, G11A |
| R5 Capacidades avançadas | Construção incremental, reologia, protensão, dinâmica e liberação geral | G12, G13, G14, G15 |

O R1 usa o que a família já faz hoje com o TQS: leitura da listagem GREANA, dos esforços exportados e da planta de formas em DXF (CalcPunc, Nokkentved), e escrita para o editor de armação do TQS por Python (CalcPunc/PavPlus). [v0.5] A leitura por arquivos texto e DXF funciona em todas as versões. A integração por Python só existe na **V25**: na V22 e na V23 o R1 trabalha apenas por arquivos, e a volta de armaduras para o TQS fica restrita à V25. Isso também fornece a infraestrutura para extrair baselines na validação (seção 19).

[v0.19] **Entrega intermediária RT, edifício detalhado vindo do TQS (pedido do Eng. Rodrigo em 16/11/2026, D-10).** Assim que o editor de armaduras 2D, o detalhamento padrão e a emissão estiverem prontos, e antes de qualquer análise ou dimensionamento próprios, o Estructo passa a remontar um edifício já calculado e detalhado no TQS, detalhar e emitir as fôrmas por conta própria e emitir as armaduras que vieram do TQS como ferros do Estructo. Escopo, aceite e riscos na seção 13.8; gate G11T; ROADMAP fase T.

### 2.1 Modo de desenvolvimento: agentes de IA com coordenação do engenheiro [v0.5]
Decisão de 05/11/2026: a implementação será feita por agentes de IA trabalhando de forma contínua (computador ligado 24 h), com o Eng. Rodrigo validando e coordenando. Consequências para o plano:

- **Fila de trabalho = gates.** Cada gate é quebrado em itens pequenos (um por commit), no mesmo formato dos apps da família: `ROADMAP` com `[ ]`/`[x]`, `PROGRESSO` com o diário, `DUVIDAS` para ambiguidade normativa, `CLAUDE.md` com as regras permanentes.
- **Pontos de validação humana obrigatórios**, onde o agente para e espera: aprovação de cada ADR; aprovação das tolerâncias antes do primeiro caso comparativo; conferência de cada baseline TQS extraída; aceite de cada gate; qualquer mudança de oráculo, tolerância ou critério normativo.
- **Regras invioláveis para os agentes:** nunca alterar um oráculo, uma tolerância ou um baseline para o teste passar; nunca marcar item concluído com teste falhando ou pulado; não inventar valor normativo (registrar em `DUVIDAS` e adotar a hipótese conservadora marcada).
- **Revisão por lote** (como no MuroCalc): a cada 3 ou 4 itens, suíte completa e uma revisão independente; só erro de cálculo ou tela quebrada segura o commit.
- **Execução no TQS é humana.** Os agentes preparam os modelos de caso e os extratores; o Eng. Rodrigo roda os casos no TQS e entrega as listagens. Esse é o gargalo previsível do R3 em diante; os casos CT/CT-C devem ser preparados em lotes.
- **Ordem de execução do R0** (decisão de 05/11/2026): **interface primeiro**. Shell Conceito A, janelas de entrada de dados e configurações vêm antes do inventário e do protocolo TQS. Nenhuma tela mostra resultado de engenharia enquanto não houver cálculo validado. A fila concreta está em `docs/ROADMAP.md`.
- **Repositório próprio no GitHub** (`estructo`, aprovado em 05/11/2026), com integração contínua rodando a suíte a cada push.

## 3. Interface — Conceito A

### 3.1 Identidade
- Faixa superior azul-marinho, ribbon e painéis claros, fundos gráficos claros.
- Verde-petróleo para seleção e ações principais; âmbar para avisos; vermelho para erros; estado também identificado por texto e ícone.
- Ícones técnicos de uma mesma família, rótulos em português e unidades junto dos campos.
- Tipografia legível em monitores de alta densidade; tamanhos e espaçamentos em tokens compartilhados.
- Temas futuros poderão alterar as cores das áreas gráficas sem mudar hierarquia ou comportamento.
- A paleta das imagens será consolidada em tokens após revisão visual; valores exatos ainda não são decisão de produto.
- [v0.5] A identidade desktop do Estructo é própria (Conceito A). Os apps web da família (Streamlit) mantêm a sua; nenhum componente de tela é reaproveitado entre eles, apenas tokens de marca quando fizer sentido.

### 3.2 Estrutura permanente
| Região | Responsabilidade |
|---|---|
| Barra superior | Projeto ativo, salvar, desfazer/refazer e pesquisa de comandos; [v0.6] seletor de pavimento e nível, botão Processar |
| [v0.6] Barra de etapas | [rev. 07/11/2026: faixa horizontal abaixo da barra superior] Faixa vertical à esquerda: Projeto, Modelo, Cargas, Análise, Dimensionamento, Armaduras, Documentação, BIM, com o estado de cada etapa (em dia, desatualizada, com erro) |
| Ribbon | Comandos da etapa ativa, com grupos em ordem fixa e lançador ⚙ de critérios por grupo; [v0.6] aba contextual `Modificar \| <tipo>` quando há seleção |
| [v0.6] Barra de opções | Dados do próximo elemento enquanto um comando de criação está ativo (o "elemento atual" do TQS) |
| Árvore esquerda | Obras, edifícios, pavimentos, elementos, armaduras, referências e saídas; [rev. 07/11/2026] com miniaturas dos itens da subpasta embaixo |
| Área central | Planta, cortes, elevações, detalhamento, tabelas e 3D; [rev. 07/11/2026] na tela inicial, vista única do item escolhido na árvore, e o clique abre o modelador ou o editor gráfico (ADR-0003 rev. 1) |
| Inspector direito | Propriedades do objeto ou da seleção múltipla |
| Área inferior | Comandos, ocorrências, processamento e tabelas |
| Barra de estado | Unidades, coordenadas, capturas, contexto e validade dos resultados |

Abas do ribbon, em ordem única: Projeto, Modelagem, Vigas, Pilares, Lajes, Fundações, Protensão, Análise, Detalhamento e BIM. Abas adicionais só entram por necessidade comprovada.

[v0.6] **Aprovada em 05/11/2026 (ADR-0003).** Organização das ferramentas: `docs/interface/ACESSO-FERRAMENTAS.md` e ADR-0003. A partir do inventário de 40 telas do TQS V22, propõe três caminhos para qualquer ferramenta — pelo fluxo (barra de etapas, ideia do SCIA), pelo objeto (aba contextual, barra de opções e inspector, ideias do Revit) e pelo nome (busca universal e atalhos) — e configuração em três camadas (preferências do programa, critérios do projeto, bibliotecas do escritório), com a Central de critérios única aberta já filtrada pelo ⚙ de cada grupo. Substitui a fila de abas acima pela barra de etapas com ribbon por etapa (no máximo 7 abas por etapa, contando Ver) e entra no ROADMAP como D.2B. A árvore, a seleção, o pavimento e o inspector permanecem estáveis ao trocar de ambiente.

[v0.8] Pedidos de 07/11/2026 (`docs/interface/PEDIDOS-07-11-2026.md`): menu superior **Ferramentas** (compactar/restaurar modelo e editores de folhas, listagens, carimbos, notas e blocos de detalhes típicos, FER-01); aba Ver com **Interface do usuário** (ligar/desligar painéis), **Tema** claro/escuro (o escuro segue o Revit: laterais azul-aço, fundo azul quase preto) e **Vistas lado a lado** (VIS-01 a VIS-03); duplo clique no pavimento abre o modelador na etapa Modelo (MOD-01); o elemento clicado mostra os dados editáveis no painel Propriedades (MOD-02; campos do pilar e da viga em MOD-10 e MOD-11).

### 3.3 Contrato de interação
1. Seleção sincronizada entre árvore, desenho, 3D, propriedades e tabelas.
2. Mudança de módulo preserva pavimento, seleção e contexto aplicável.
3. Câmeras 2D e 3D independentes; sincronizar seleção não obriga sincronizar zoom.
4. Edição validada, com indicação inequívoca de aplicar, cancelar e dados inválidos.
5. Desfazer/refazer por comando, inclusive em lote; arrastar continuamente forma um único desfazer.
6. Mesma semântica para ocultar, isolar, selecionar semelhantes e localizar.
7. Painéis acopláveis, redimensionáveis e com restauração do layout padrão.
8. Atalhos documentados e configuráveis, com padrão consistente.
9. Valores mistos na seleção múltipla explicitados; nenhuma sobrescrita silenciosa.
10. Alterações geométricas atualizam as vistas e invalidam apenas os resultados dependentes.
11. [v0.5] Todo valor calculado exibido tem acesso a "Por quê?" (seção 7.3).
12. [v0.5] Ocorrências do Verificar e colisões aparecem como marcadores na planta e no 3D, não só em lista.
13. [v0.6] Um comando, um lugar fixo no ribbon; aba contextual, menu do botão direito e busca são caminhos derivados, nunca outra cópia.
14. [v0.6] Propriedades de elemento sempre no inspector, não modal, com tipo × instância; diálogo modal só para assistentes, "Editar tipo" e confirmações irreversíveis.
15. [v0.6] Processar mostra antes o plano: o que está desatualizado, por quê e o que vai rodar (seção 8.3).

### 3.4 Mapa de telas
| Ambiente | Vista principal | Vista complementar | Inspector |
|---|---|---|---|
| Projeto | Edifícios, pavimentos e referências | Prévia geral | Dados, materiais e critérios |
| Modelagem | Planta de lançamento | Estrutura 3D simultânea (seção 5) | Elemento, seção, nível e vínculos |
| Vigas / Pilares / Lajes | Geometria e resultados do elemento | Elemento no edifício | Entradas, verificações e "Por quê?" |
| Fundações | Planta e sondagens | Fundações e terreno | Geometria, solo e vínculos |
| Armaduras | Elevação, cortes e forma das barras | Gaiola com concreto transparente e colisões | Barra, conjunto e hospedeiro |
| Protensão | Traçado em planta e perfil | Cabos e ancoragens em 3D | Tendão, sistema e etapas |
| Análise | Modelo analítico e resultados | Diagramas ou mapas | Caso, combinação e parâmetros |
| Detalhamento | Desenhos e pranchas | Origem geométrica do detalhe | Escala, marcas e apresentação |
| BIM | Modelos federados | Cortes e propriedades IFC | Classe, identificação e atributos |

Os módulos compartilham o mesmo shell; a área central se adapta ao trabalho sem criar aplicações com identidades independentes.

[v0.6] Com o ADR-0003 aprovado, os ambientes acima viram etapas da barra vertical (Vigas, Pilares, Lajes, Fundações e Protensão passam a ser abas da etapa Dimensionamento, e Armaduras e Detalhamento viram as etapas Armaduras e Documentação); o mapa completo TQS → Estructo está na seção 4 de `docs/interface/ACESSO-FERRAMENTAS.md`.

[v0.8] Duas etapas especiais pedidas em 07/11/2026 (TIP-01 a TIP-03): **Geotecnia** (sondagens, muros de arrimo pelo MuroCalc, contenções em cortina de estacas) e **Protensão** (vigas protendidas isoladas pelo VigaCalc/FNSvigas). Também exigem criar um edifício; a lista de tipo do edifício ganha "Muro de arrimo / contenções" e "Somente protensão de vigas isoladas". O edifício ganha ainda as áreas **Anotações**, **Compatibilização** (por disciplina: EST×HID, EST×ARQ, EST×ELE…), **Memorial** e **Lista de emissão**.

### 3.5 Referências visuais aprovadas
As imagens são estudos de composição e interação, não capturas de software nem resultados verificados. Cotas, seções, barras, diagramas e valores são ilustrativos. A imagem escura da exploração inicial permanece no histórico, mas não orienta a identidade.

- Modelagem física — `design/conceitos/estructo-modelagem-clara-v01.png`: lançamento em planta com estrutura 3D sincronizada.
- Armaduras e IFC — `design/conceitos/estructo-armaduras-ifc-v01.png`: barras, formas, marcas e inspector apontando para as mesmas ocorrências do 3D e do IFC.
- Modelo analítico — `design/conceitos/estructo-modelo-analitico-conceito-a-v01.png`: relação entre geometria física, malha, vínculos, eixos locais e hipóteses.
- Ações e combinações — `design/conceitos/estructo-acoes-combinacoes-conceito-a-v01.png`: origem, distribuição, direção e participação nas combinações.
- Resultados — `design/conceitos/estructo-resultados-conceito-a-v02.png`: diagramas e deformada com caso, combinação, revisão e elementos (usa baseline JSON ilustrativo; não representa importação de formato proprietário TQS).
- Plantas e pranchas — `design/conceitos/estructo-plantas-pranchas-conceito-a-v01.png`: acabamento e composição de folhas sem explodir os vínculos.
- Pilar: pranchas de pilares do escritório (DXFs na pasta privada `pilares-referencias/`, D-231); a imagem do Eberick deixou de ser referência em 12/11/2026.
- Prompts das telas: `design/conceitos/prompts-analise-detalhamento-v01.json`.

---

# Parte B — Engenharia

## 4. Fluxo e entrada de dados

### 4.1 Sequência estrutural contínua
Obra/edifício → dados e critérios → pavimentos e modelador → verificações → processamento global → resultados e dimensionamento → edição de armaduras → plantas e emissão. Resultados e edição de armaduras podem retornar ao modelador. Essa sequência segue o encadeamento documentado do TQS entre dados do edifício, Modelador, Processamento Global, subsistemas de dimensionamento/detalhamento e Plotagem; a documentação associativa é acrescentada dentro dela.

```mermaid
flowchart LR
    A[Obra e edifício] --> B[Dados e critérios]
    B --> C[Pavimentos e modelador]
    C --> D[Verificações]
    D --> E[Processamento global]
    E --> F[Resultados e dimensionamento]
    F --> G[Edição de armaduras]
    G --> H[Plantas e emissão]
    F --> C
    G --> C
```

O comando **Processar** abre um painel de escopo: gerar modelos, verificar, calcular grelhas/pórtico, calcular estabilidade, dimensionar, gerar armaduras e atualizar documentos. Dependências determinam o que precisa ser refeito. Uma execução composta pode encadear etapas, com progresso e diagnóstico de cada uma.

O retorno de um aviso ao modelador localiza o objeto e o problema, sem exigir que o engenheiro procure um número de nó transitório. O retorno de um resultado ao detalhamento mostra a combinação, a seção e a revisão usadas. "Somente atualizar desenhos" fica disponível quando as dependências de engenharia estão válidas; não é atalho para apresentar armadura antiga como atual.

### 4.2 Cadastro do edifício
O assistente inicial é curto e editável depois. Dados obrigatórios são exigidos na etapa em que se tornam necessários; um estudo pode ser salvo incompleto, identificado como tal.

| Requisito | Dados e comportamento | Critério de aceite |
|---|---|---|
| ENT-01 Projeto | Identificação, local, autores, unidades de apresentação, norte, origem e referencial altimétrico | Transformação local/global e unidades explícitas |
| ENT-02 Edifício | Uso, corpos estruturais, juntas, sistema resistente e critérios ambientais | Corpos e pavimentos independentes não se unem por coincidência de nível |
| ENT-03 Pavimentos | Cotas estruturais, alturas, níveis intermediários, tipo e ocorrências | Alterar um tipo informa quais instâncias mudarão |
| ENT-04 Materiais | Concreto, aço passivo/ativo, resistências, módulos, densidades, idades e parâmetros diferidos | Cada valor tem origem, revisão e domínio |
| ENT-05 Seções | Forma paramétrica, área, inércias, torção, áreas de cisalhamento e eixos locais | Propriedades calculadas e overrides identificados |
| ENT-06 Regras | Norma/edição, situações de projeto, limites e critérios de análise/dimensionamento | Projeto fixa versões; atualizar biblioteca não altera cálculo antigo |
| ENT-07 Apoios | Restrições, molas, recalques e condições da fundação | Condição estrutural independe da aparência de contato |
| ENT-08 Estratégia | IV, VI e outras capacidades explicitamente suportadas | Geração analítica e limitações inspecionáveis |
| ENT-09 [v0.5] Durabilidade | Classe de agressividade ambiental por elemento/região, cobrimento nominal e tolerância de execução | Cobrimento derivado da classe com item da norma; override justificado |
| ENT-10 [v0.5] Incêndio | TRRF exigido e método de verificação | Dimensões mínimas e distância ao eixo verificadas; ausência declarada se não implementado |

Haverá bibliotecas de critérios do escritório e valores específicos do edifício. O projeto guarda cópia versionada dos critérios efetivamente adotados, com diferenças em relação à biblioteca, e oferece comparação "antes/depois" com a lista de resultados que serão invalidados.

[v0.7] A edição vigente é a **NBR 6118:2023**; a de 2026 é uma **emenda** a ela (confirmado pelo Eng. Rodrigo em 05/11/2026). Onde este documento diz "NBR 6118:2026", leia-se NBR 6118:2023 com a emenda de 2026. Isso confirma a edição, mas não substitui a consulta ao texto. Edições de cargas, vento, combinações, fundações, incêndio e sismo serão conferidas nos documentos e fixadas no projeto, nunca inferidas de comentários de código ou de manuais antigos.

### 4.3 Geometria real e relações estáveis
Vigas e pilares são lançados por eixo ou face, com prévia de seção, orientação, nível e excentricidade. Lajes e paredes são superfícies com contornos, furos, espessuras e relações de apoio. Capturas apontam para eixos, faces e pontos paramétricos; a referência persistente acompanha a intenção do lançamento. Coordenada próxima não cria vínculo estrutural.

O modelador cobre elementos inclinados, mudanças de seção, pilares que nascem ou morrem, vigas de transição, apoios indiretos, desníveis, juntas, aberturas e regiões de espessura diferente. Referências IFC/DXF são vinculadas com transformação conhecida; convertê-las em objetos nativos exige comando e mapeamento explícitos.

**Verificar** mostra duplicidades, comprimentos quase nulos, superfícies inválidas, aberturas fora do domínio, nós quase coincidentes, elementos órfãos e caminhos de carga interrompidos. União automática dentro de tolerância tem prévia e relatório. Estar visualmente encostado não significa estar conectado; objetos coincidentes podem estar separados por junta ou liberação deliberada.

A geometria tem precisão adequada ao cálculo e ao CAD. O renderer pode usar origem local para coordenadas grandes; essa origem é só uma transformação de exibição, reversível e independente do cálculo e da exportação.

### 4.4 Cargas, acabamentos e aparência
A interface distingue **acabamento gráfico** (textos, hachuras, cotas, símbolos: só documentação), **camada física** (contrapiso, enchimento, revestimento: gera massa e carga quando configurada) e **aparência visual** (cor, textura, transparência: não altera nada mecânico).

| Requisito | Objeto | Efeito controlado |
|---|---|---|
| CAR-01 | Peso próprio automático | Gerado uma única vez por domínio/objeto e situação |
| CAR-02 | Permanente adicional, parede, equipamento | Carga por área, linha ou ponto, com origem física |
| CAR-03 | Variável por uso e região | Categoria, padrões de alternância, reduções e exclusões |
| CAR-04 | Temperatura, retração, recalque, deformação inicial | Ação imposta com interpretação de engenharia |
| CAR-05 | Vento, imperfeição, ação horizontal | Direção, corpo, altura, excentricidade e distribuição |
| CAR-06 | Construção e protensão | Etapa, idade e parcela aplicada/removida |
| CAR-07 | Ação importada | Unidades, eixo, ponto de aplicação, origem e natureza característica/de cálculo |

Balanço de volumes, densidades, pesos e resultantes por pavimento e corpo. Uma parede pode ser referência, geradora de carga ou elemento resistente, com papel visível. Substituir uma carga automática é operação própria, que preserva a origem; isso evita somar peso de laje física, de barras equivalentes e a mesma reação transferida.

[v0.8] Pedidos de 07/11/2026: comandos de cargas em planta (concentrada, linear, por área, adicional em laje, sobre viga-faixa, em pilares e peitoris, empuxo, carga móvel, vento) (MOD-14); **plano de cobertura** que representa uma cobertura metálica, de madeira ou de alumínio (duas ou quatro águas, telha cerâmica, metálica, de concreto…) e distribui a carga nas vigas ou pilares de apoio por área de influência (MOD-15, gate G05, teste com oráculo manual); **catálogo de reservatórios** (caixas d'água, boilers) com forma em planta e valor da carga (MOD-16).

## 5. Lançamento com 3D simultâneo [v0.5]

Objetivo O2. O 3D não é uma janela de conferência aberta depois: é parte do lançamento.

[v0.7] **Biblioteca de cargas da NBR 6120**: o Estructo lê e grava o formato de tabela de cargas do TQS (`NBR-6120-2018.DAT`, recebido em 05/11/2026: 22 tabelas, 534 cargas, permanentes e variáveis). Cada carga lançada guarda a origem (tabela, categoria, descrição, valor); atualizar a biblioteca não altera carga já lançada. O arquivo entra no repositório privado em `estructo/cargas/dados/` (D-09 resolvida em 07/11/2026). Especificação em `docs/cargas/TABELA-CARGAS.md`.

### 5.1 Comportamento
- **Três modos do 3D ao lado da planta**: pavimento ativo isolado; pavimento ativo com vizinhos esmaecidos (padrão); edifício inteiro. A troca não reinicia a câmera.
- **Prévia fantasma**: durante o arraste ou a digitação de um elemento, o 3D mostra a prévia translúcida antes da confirmação.
- **Pavimento tipo**: editar o tipo atualiza todas as ocorrências no 3D sem duplicar dados; a ocorrência editada isoladamente vira exceção visível.
- **Ocorrências no 3D**: pilar sem apoio, viga sem apoio, laje aberta, nós quase coincidentes e colisões aparecem como marcadores clicáveis.
- **Planta derivada do mesmo objeto**: a planta de lançamento é uma vista do modelo (seção 13), não um desenho paralelo.
- **Seleção cruzada**: clicar no 3D seleciona na planta e muda o pavimento ativo se necessário (opcional, configurável).
- [v0.8] **Janelas divididas** escolhidas pelo usuário: planta à esquerda e 3D ou vista/elevação à direita, todas atualizadas em tempo real; cada janela com o seu estilo de vista e modelos de vista pré-configurados (modelagem, fôrmas, verificação) (MOD-05, MOD-06).
- [v0.8] **Consistência da planta** abre a lista da auditoria; o processamento só roda sem erros impeditivos (MOD-04).

### 5.2 Requisitos técnicos
- O comando de edição publica uma **diferença** (criado/alterado/apagado, com IDs). Planta, 3D, árvore e tabelas consomem a mesma diferença. Nenhuma vista reconstrói a cena inteira.
- A geração de sólidos por elemento é local e rápida (extrusão de seção, recorte por nós). Interseções complexas (encontro viga–pilar–laje) são resolvidas em segundo plano e substituem a geometria simplificada quando prontas.
- Medições: latência edição→3D por elemento, por replicação de pavimento e por desfazer.

### 5.3 Aceite (gate G05A)
Lançar um pavimento tipo com 20 pilares, 30 vigas, lajes com furo e rebaixo; replicar em 10 pavimentos; editar um pilar no tipo e numa ocorrência; desfazer tudo. Nenhuma divergência entre planta, 3D, árvore, inspector e tabelas. Latências dentro das metas da seção 1.2 no hardware de referência.

## 6. Análise

### 6.1 IV e VI como estratégias distintas
A documentação do TQS distingue o **Modelo IV** (grelhas dos pavimentos e pórtico de vigas/pilares) do **Modelo VI** (lajes, vigas e pilares no modelo global). O Estructo usa esses nomes com a descrição do comportamento e busca paridade comparativa em cada estratégia.

| Requisito | Estratégia | Transferência e verificação |
|---|---|---|
| ANA-01 | Pavimento isolado | Grelha/placa, apoios e cargas auditáveis |
| ANA-02 | IV — grelhas e pórtico | Transferir ações das lajes ao pórtico sem duplicar peso ou rigidez |
| ANA-03 | VI — lajes no global | Contribuição vertical/lateral e recuperação nos elementos |
| ANA-04 | Placas/cascas | Capacidade adicional com gate próprio, sem rotular como reprodução do VI |
| ANA-05 | Submodelo local | Contornos transferidos, domínio e realimentação declarados |

A documentação do TQS descreve malhas de barras para as lajes, rigidezes distintas em ELU/ELS e tratamento de ligações e excentricidades. Implementar shells não produz por si só equivalência ao Modelo VI. O gerador registra largura equivalente, rigidez, torção, discretização e regras de transferência. No IV, reações das lajes são transportadas para as posições corretas no pórtico, com forças e momentos conservados; no VI, a contribuição da laje à resposta horizontal integra a formulação. Os esforços enviados aos dimensionadores correspondem ao processamento atual.

IV e VI não são testados pela igualdade entre si. Cada um é comparado ao modelo TQS correspondente; diferenças entre IV e VI são analisadas por equilíbrio, distribuição e comportamento esperado.

[v0.5] **Parâmetros de calibração do TQS a mapear explicitamente** antes de comparar edifícios (casos CT-C, seção 19.4): flexibilização das ligações viga–pilar, multiplicador de rigidez axial dos pilares (MULAXI), divisor de inércia à torção de vigas e barras de grelha, redutores de rigidez ELU/ELS por tipo de elemento, largura e espaçamento das barras de grelha, modelagem do apoio de laje sobre pilar, trechos rígidos. Para cada um: nome no TQS, valor padrão na versão do baseline, onde é editado, efeito e equivalente no Estructo.

### 6.2 Elementos, conectividade e excentricidades
O nó espacial tem translações e rotações com graus de liberdade ativos declarados. A barra de pórtico inclui axial, flexão biaxial, torção e, conforme a formulação, deformação por cisalhamento (Euler–Bernoulli e Timoshenko diferenciados no catálogo). A grelha tem seus graus mapeados ao sistema espacial. Placas/cascas exigem verificação de membrana, flexão, modos espúrios e travamento numérico antes do uso no edifício.

Seções têm área, inércias, constante de torção, áreas de cisalhamento, centroide e origem; a constante de torção de seções gerais não é a soma das inércias. Orientação local, face superior/inferior e sinal dos esforços estão no inspector e nos diagramas.

Offsets têm vetor, base, ponto físico, nó analítico e motivo de geração. Offset rígido implica cinemática e transporte de forças, inclusive momento por excentricidade. O sistema distingue offset, trecho rígido, região de rigidez aumentada, rótula, mola e deslocamento gráfico. Esforços podem ser consultados no eixo e na face de dimensionamento, com transformação explícita e sem duplicar o braço. A transformação PDelta do OpenSees é referência pública de contrato e benchmark, sem determinar o backend.

Diafragma rígido vincula só os graus previstos pela hipótese, não a flexão vertical do pavimento. Juntas e corpos independentes têm grupos distintos; grandes aberturas e transições podem pedir representação semirrígida. O programa mostra as restrições e impede vínculos redundantes ou mestres que unam torres indevidamente; a hipótese de pequenas rotações do diafragma é compatibilizada com a análise escolhida.

### 6.3 Grelhas e superfícies
O gerador de grelha trata bordos, aberturas, nervuras, maciços, capitéis, mudanças de espessura e refinamento local. Cada barra equivalente tem largura tributária e propriedades coerentes; cargas distribuídas são convertidas preservando resultantes e momentos. Apoios de pilares nas grelhas refletem a hipótese adotada e são calibráveis, sem engaste implícito.

No global integrado, nós e graus de liberdade são compatibilizados entre lajes, vigas, pilares, paredes e núcleos. A visualização analítica desliga o sólido físico e mostra malha, eixos, vínculos e carregamentos. Malha aparentemente limpa passa por checagem de conectividade e mecanismos.

Para shells, o resultado guarda esforços de membrana, momentos, torção de placa, cortantes, normais e sistemas locais. O dimensionamento usa integração por cortes/faixas com critérios documentados. Cor de contorno ou pico junto a apoio não vira armadura diretamente; singularidades e suavização são tratadas explicitamente, com estudo de malha e campo bruto preservado.

### 6.4 Ações e combinações
Ação física, padrão de distribuição e caso de cálculo são objetos distintos. A combinação referencia casos, fatores, categoria, ação principal, acompanhamentos, exclusões e situação. Registra-se a natureza característica ou de cálculo dos esforços recebidos, evitando dupla majoração ao integrar dimensionadores existentes.

O assistente de vento recebe localização, dados climáticos e fonte, edição normativa, terreno, topografia, dimensões por altura, faces e corpos, direção, sinal e vizinhança, e mostra o caminho vento de referência → fatores/perfis → pressões → coeficientes/áreas → resultantes por altura → forças equivalentes → casos e combinações. Direções oblíquas e torção são vetoriais. Ações globais, pressões locais e resposta dinâmica têm escopos diferentes; casos mutuamente exclusivos não se somam; ações de túnel de vento podem ser importadas com formato, coordenadas, unidades e correlações documentados. Regiões de incidência de vento não se confundem com grupos de diafragma. A página do TQS sobre vento cita 6123:2023 e 6123:2024 de forma inconsistente. [D-15, 08/11/2026] O Estructo segue a **NBR 6123:2023**; a comparação com o TQS V22 trata a diferença de edição como limitação ou perfil de validação.

ELU e ELS nas situações pertinentes, ações de construção, protensão e excepcionais quando implementadas. Padrões de alternância por região explícitos. Regras de redução do conjunto combinatório testadas contra enumeração completa em problemas pequenos. Combinações personalizadas têm justificativa, estado de revisão e identidade estável.

**Superposição só quando a formulação permitir.** Com rigidez linear invariável, casos compartilham fatoração e formam combinações. Mudanças ELU/ELS, contato, fissuração, P-Delta e história construtiva podem exigir resolver cada combinação completa. Não se multiplica envoltória final para imitar análise não linear.

### 6.5 Estabilidade, segunda ordem e construção
Primeira ordem e hipóteses de rigidez precedem a estabilidade. O usuário vê módulos, redutores, trechos, estado ELU/ELS e origem dos valores. Rigidez efetiva fixa é identificada como aproximação.

O relatório de estabilidade inclui gama-z e demais indicadores implementados por corpo, direção e situação. A relação γz = 1/(1 − ΔM/M1) exige definir momentos, ações verticais e deslocamentos usados; denominador inadequado, momento de referência quase nulo ou hipótese fora do domínio resultam em "não aplicável" com diagnóstico. Limites e fatores vêm do texto normativo, não deste documento.

O TQS documenta indicadores e procedimentos aproximados de segunda ordem separadamente da análise geométrica não linear, incluindo FAVt e critérios de convergência; a capacidade correspondente de cada versão será mapeada nos casos de comparação. P-Δ global e P-δ local têm cobertura declarada; transformação com P-Delta não garante toda a segunda ordem local de pilares nem efeitos de pilares-parede. Não se aplica gama-z sobre esforços já tratados por P-Delta.

Incremento numérico de carga e etapa construtiva são conceitos distintos. A etapa física especifica ativação/remoção de elementos, apoios e escoramentos, cargas, idade do concreto, protensão e compensações, e se o elemento nasce na posição de projeto ou sobre a geometria deformada. A documentação do TQS associa o efeito incremental ao Modelo VI e informa a desativação do MULAXI nesse contexto; o Estructo terá política explícita para não sobrepor correções artificiais de encurtamento axial à história representada.

Progressão: sequência elástica com ativação → módulo dependente da idade → fluência/retração → escoramento/reescoramento → protensão e perdas → acoplamento não linear. Estados materiais preservados entre etapas. Resultados distinguem deslocamento total, flecha após retirada do escoramento e incremento após uma referência (por exemplo, execução da alvenaria).

### 6.6 Solver com diagnóstico
O backend recebe um contrato neutro, sem objetos Qt nem dependência do renderer. Matrizes esparsas, restrições consistentes, escalonamento e fatoração adequada; nunca inversão explícita da matriz global. Solver próprio ou externo é escolhido por domínio, precisão, escala, licença e evidência de comparação com o TQS.

A montagem identifica mecanismos, restrições contraditórias, nós soltos e mau condicionamento, relacionando os diagnósticos aos objetos físicos. Molas artificiais, se oferecidas para investigação, são explícitas e nunca transformam um mecanismo em resultado liberado. Reações e forças recuperadas participam dos balanços.

Na não linearidade, estado de tentativa, resíduo, tangente, incremento e commit/rollback são separados. Redução de passo e line search ajudam a convergir sem alterar o modelo de engenharia. Critérios de convergência incluem resíduo e incremento com normalização dimensional (forças e momentos não compartilham tolerância sem escala); energia é complementar; forças de penalidade não contaminam a norma.

"Não convergiu" bloqueia a transferência para o dimensionamento executivo. O último estado convergido pode ser investigado como parcial. A execução registra parcela de carga alcançada, iterações, tolerâncias, rollback e causa. Convergência numérica não se confunde com estabilidade física nem com atendimento das verificações.

### 6.7 Resultados e dimensionamento por estados concomitantes
A consulta de esforços retorna N, Vy, Vz, T, My, Mz com estação, eixo, combinação e etapa. Envoltórias guardam o extremo **e o vetor concomitante**.

| Requisito | Módulo | Entradas e saídas a rastrear |
|---|---|---|
| DIM-01 | Vigas | Flexão, cortante/torção, serviço, ancoragem, emendas e proposta de barras |
| DIM-02 | Pilares | N/My/Mz simultâneos, esbeltez, segunda ordem local, interação e arranjo |
| DIM-03 | Lajes | Faixas/regiões, momentos, cortantes, punção, flechas e malhas; [v0.13] frente própria com gate G10L (11.6) |
| DIM-04 | Fundações | Reações simultâneas, solo, contato, grupo e verificações estruturais |
| DIM-05 | Paredes/núcleos | Integração dos campos, regiões críticas e verificações específicas |
| DIM-06 | Protensão | Traçado, etapas, perdas, hiperestáticos, estados e armaduras complementares |
| DIM-07 [v0.5] | Incêndio | Verificação tabular ou simplificada por elemento, com TRRF e limites declarados |

O dimensionador recebe seções, materiais, critérios, efeitos já cobertos e conjuntos de ações simultâneas. Esforço bruto, integração por faixa, eventual redistribuição e esforço final usado são armazenados separadamente. Armadura requerida, armadura adotada e geometria detalhada não são um único número; o programa explica qual combinação governa cada requisito. Repetir a geometria de um pavimento não autoriza repetir seus esforços; pavimentos tipo consideram as ocorrências e a origem governante.

Dinâmica (massas, amortecimento, modos, participação) é capacidade própria. Vento dinâmico pelo método discreto do TQS é item específico de paridade, não promessa de análise temporal genérica. Sismo e estudos especiais têm gates próprios. Interação solo–estrutura admite apoios fixos, molas, matriz acoplada e recalques impostos conforme capacidade; contato sem tração exige estado não linear; a transferência fundação–superestrutura conserva referencial, forças e momentos, sem mola escalar arbitrária.

## 7. Robustez e critérios transparentes [v0.5]

Objetivo O1 e parte do O5. É o que dá ao engenheiro a confiança de assinar.

### 7.1 Catálogo de verificações de consistência
Cada verificação tem código estável (ex.: `GEO-012 Pilar sem apoio inferior`), severidade, mensagem, objetos envolvidos, ação sugerida e item de norma quando houver.

| Severidade | Efeito |
|---|---|
| Grave | Bloqueia o processamento ou a emissão |
| Média | Exige reconhecimento registrado (quem, quando, justificativa) |
| Leve | Informa; aparece no relatório |

Famílias: geometria, conectividade, cargas, critérios, analítico, solver, dimensionamento, detalhamento, colisão, documentação, emissão. O catálogo é versionado e testado (cada código tem um caso que o dispara e um que não dispara).

### 7.2 Critério como objeto
Todo critério (fatores, limites, redutores, regras de detalhamento, convenções de comprimento) é um objeto com: identificador, valor, padrão, faixa válida, unidade, item da norma ou referência, escopo (escritório, edifício, pavimento, elemento), autor e data da alteração, e lista de resultados afetados. A tela de critérios mostra o valor efetivo e de onde ele vem (padrão → escritório → edifício → pavimento → elemento), no mesmo espírito da precedência de vistas (seção 13.3). Alterar um critério mostra antes de aplicar o que será invalidado.

[v0.17] **Regra geral do Eng. Rodrigo (13/11/2026): tudo o que é configurável é critério.** Todo elemento ou
comportamento com mais de uma configuração possível, por norma ou por decisão do engenheiro, é editável na Central de
critérios e gravado nos arquivos de critérios, divididos em categorias. Entram, além dos critérios de norma: aparência
(cores, fontes, altura e cor de texto), layout (tamanho de folha, carimbo, espaço livre entre desenhos), interface,
modelagem, fôrmas, desenho, cada elemento (vigas, pilares, lajes, fundações, muros, escadas) e as preferências do
usuário (por exemplo, a lista de bitolas disponíveis para o detalhamento). A lista pode ficar extensa; a otimização
para deixar só os relevantes vem depois. Consequências: (1) o critério deixa de ser só numérico e passa a ter tipo
(número, escolha, lista, texto, cor, fonte); (2) a Central organiza as categorias em grupos (Interface e aparência,
Layout e emissão, Modelagem, Análise e norma, Elementos, Desenho e detalhamento, Preferências do usuário); (3) as
configurações que hoje vivem em arquivos próprios (esquema de plotagem `.LAYER`, estilos de armação, parâmetros de
visualização, unidades, distribuição de pranchas) aparecem na Central como categorias, sem mudar o arquivo de origem;
(4) todo item novo nasce com os seus valores configuráveis no catálogo, nunca como constante solta no código. ROADMAP
P.8.

### 7.3 "Por quê?" em todo resultado
Qualquer número calculado (armadura requerida, flecha, γz, comprimento de ancoragem, espaçamento de estribos) abre uma árvore de explicação: combinação governante → esforços concomitantes → critérios usados → fórmula com item da norma → valores intermediários → resultado. A mesma árvore alimenta o memorial.

### 7.4 Memorial por elemento e por edifício
Gerado da mesma trilha de explicação, no padrão editorial da família (`PADRAO-MEMORIAL-PDF`): capa, critérios, hipóteses, verificações com fórmulas e itens, hipóteses conservadoras assumidas e pendências. Serve para responder a análises técnicas de projeto.
[v0.8] O memorial é gerado do modelo e depois editado e completado pelo engenheiro com dados, capturas e informações do projeto; as partes geradas continuam ligadas à revisão de origem (MEM-01).

[v0.18] **Memorial único (pedido do Eng. Rodrigo, 13/11/2026).** Os memoriais que hoje existem nos apps da família
(FundaCalc, FNSvigas, CalcPunc, SapataCalc, MuroCalc, Nokkentved e os que vierem) são juntados num memorial único do
Estructo, que cobre todos os elementos do edifício. Regras:
1. **Padrão resumido.** O memorial de cálculo e descritivo do edifício mostra, por elemento, só o resumo das
   verificações (o que foi verificado, o resultado, a razão solicitação/resistência e o item da norma), sem os pormenores
   do cálculo. Hipóteses gerais, materiais, critérios e combinações aparecem uma vez, no início.
2. **Detalhado por seleção.** O engenheiro pode exportar o memorial detalhado de um ou mais elementos selecionados (na
   árvore, na planta ou na lista), com o mesmo grau de detalhe dos apps isolados hoje (passo a passo, fórmulas e itens).
3. **Uma estrutura para todos.** Cada motor (sapata, alavanca, muro, punção, bloco, viga, pilar, laje, escada) entrega
   ao memorial as mesmas peças: identificação, dados, verificações com resultado e item, hipóteses conservadoras,
   pendências e o detalhe passo a passo. O memorial monta o resumo e o detalhado a partir delas, no padrão editorial da
   família (`PADRAO-MEMORIAL-PDF`). As frentes de vigas (D-280 em diante) e de blocos (Q.10) e a de pilares (U.15) já
   preveem memorial; todas usam esta estrutura.
4. **Configurável.** O nível de detalhe padrão, as seções incluídas, o agrupamento (por pavimento ou por tipo de
   elemento) e o formato (PDF e o texto editável) são critérios da categoria Emissão (7.2 [v0.17]).
5. **Emissão.** O memorial entra no fluxo de emissão (13.6, DOC-15 a DOC-23): fica ligado à revisão do modelo, passa
   a «atualizar» quando um elemento dele muda e, ao ser emitido, gera revisão com os elementos alterados.
ROADMAP P.9.

### 7.5 Trilha de auditoria e travas
Cada emissão guarda: revisão do modelo, critérios, snapshot e build do solver, resultados, reconhecimentos de ocorrências médias, aprovações e autor. Emissão executiva exige zero ocorrência grave e todas as médias reconhecidas. O programa não emite como "executivo" um elemento cujo cálculo esteja obsoleto.

[v0.8] **Anotações** por edifício (ANO-01 a ANO-04): capturas feitas no detalhamento, no 3D ou no modelador, com categoria, descrição, data, autor e status (pendente, em análise, resolvido…). Entram na validação final do modelo e podem ser exportadas em relatório de compatibilização para outras disciplinas; a área de Compatibilização separa as pendências por disciplina, cada uma com relatório próprio.

---

# Parte C — Integração

## 8. Modelo único, contratos e revisões

### 8.1 Cinco modelos ligados
A fonte comum é semântica: objetos físicos e relações persistentes. O modelo analítico representa idealizações; a malha, a discretização; as barras, a solução construtiva; as vistas, os documentos. Malhas de exibição são derivadas e podem mudar de detalhe sem alterar cálculo ou comprimento de fabricação.

```mermaid
flowchart TD
    P[Modelo físico e critérios] --> A[Modelo analítico e malha]
    A --> S[Snapshot do solver]
    S --> R[Resultados com procedência]
    R --> D[Requisitos de dimensionamento]
    D --> B[Barras e conjuntos]
    B --> C[Colisões e regras construtivas]
    P --> V[Vistas derivadas]
    B --> V
    V --> N[Anotações e folhas]
    N --> E[Pacote de emissão]
    P --> I[IFC]
    B --> I
```

Elementos estruturais: edifícios, níveis, eixos, materiais, seções, vigas, pilares, lajes, aberturas, fundações e vínculos com identificadores persistentes. Identificador não é rótulo: renomear V12 não quebra uma cota. A associação físico–analítico é muitos-para-muitos, com orientação e intervalos ao longo da peça. Resultados não dependem só do número do nó ou elemento da malha. Referências documentais apontam para faces, eixos e pontos paramétricos estáveis.

### 8.2 Contratos
| Contrato | Campos mínimos |
|---|---|
| ProjectManifest | Versão de esquema, projeto, revisão física, critérios, unidades e referencial |
| PhysicalElement | ID, revisão, tipo, pavimento, geometria, material, seção e relações |
| AnalysisSnapshot | Revisão de origem, gerador, nós/elementos/restrições, ações, combinações, etapas e hash |
| SolverJob | Snapshot, backend/versão, capacidades, opções, estado e diagnósticos |
| ResultManifest | Job, unidades/sinais, arrays, cobertura, convergência, casos excluídos e hashes |
| ResultStation | Peça, elemento analítico, estação, eixo, combinação, etapa e vetor concomitante |
| DesignInput | Resultado, geometria, materiais, regras, estados simultâneos e efeitos cobertos |
| RebarOccurrence | ID, hospedeiro, curva exata, bitola, aço, marca, origem e comprimentos |
| ClashResult [v0.5] | Par de objetos, classe, distância/penetração, regra, local, severidade e estado |
| Criterion [v0.5] | ID, valor, padrão, faixa, unidade, referência, escopo, autor e dependentes |
| DrawingView | Fonte, orientação/faixa, escala, template, referências e overlays |
| PublicationManifest | Revisões de modelo/resultados/barras/vistas, arquivos, hashes e estado de emissão |

**[v0.5] Unidades canônicas decididas no G00, não depois.** Proposta: SI coerente (kN, m, kN·m, kPa/MPa) na análise e no dimensionamento; mm na geometria de armadura e de detalhamento; ângulos em radianos internamente. Apresentação em cm, tf ou kgf não altera os contratos; conversões ficam nas bordas, com testes dimensionais. Resultados grandes ficam em armazenamento de arrays com metadados, nunca milhões de valores num JSON de interface.

### 8.3 Invalidação pela dependência real
Cada execução usa snapshot imutável. O usuário pode continuar trabalhando; se o cálculo de r42 termina com o modelo em r43, o resultado é identificado como r42 e só é publicado como atual se as dependências forem equivalentes.

| Alteração | Invalidação |
|---|---|
| Cor/textura | Aparência e buffers |
| Posição de texto ou viewport | Vista/folha |
| Faixa de vista ou escala | Representação e anotações afetadas |
| Carga ou fator | Solver, dimensionamento e dependentes |
| Seção, vínculo, offset ou material mecânico | Analítico, solver e dependentes |
| Dobra, bitola, emenda ou disposição | Geometria da barra, colisões, verificações, quantitativos, vistas e IFC |
| Camada física com peso | Cargas/massa e dependentes |
| Classe de agressividade ou cobrimento [v0.5] | Dimensionamento, barras, colisões e vistas |
| Atualização de referência externa | Comparação de revisão e vínculos afetados |

Se a rigidez depender das armaduras, a mudança de barras entra num laço externo declarado, com limite e critério de convergência. Fora disso, ajustar uma dobra não recalcula o pórtico, e mover um texto não dispara o solver.

Jobs passam por fila, validação, geração, solução e pós-processamento, terminando em concluído, alerta, falhou ou cancelado. Artefatos parciais não viram resultado atual. Cache depende de conteúdo, versões e opções; fatoração é reutilizada só quando matematicamente compatível. Cancelamento e falha preservam o último projeto consistente.

[v0.8] Regras pedidas em 07/11/2026 (PRC-01 a PRC-04): o processamento global tem janela por grupos (fôrmas, grelhas, pórtico, lajes, vigas, pilares, fundações, escadas, incêndio, metálicas); cada pavimento pode ser processado e detalhado isoladamente com os esforços do global, **exceto** se a planta de fôrmas mudou, caso em que o global é obrigatório. Mudança na planta de fôrmas marca todas as pranchas, emitidas ou não, como desatualizadas e exige processamento global, verificação e detalhamento total; a reconciliação da seção 11.3 deixa o usuário manter os detalhes de armadura editados que o novo cálculo não alterou.

### 8.4 Persistência
Comandos transacionais com validação e rollback. Gravação atômica, recuperação e migrações testadas. O arquivo transportável é um pacote consistente; caches ficam em armazenamento local de trabalho. QUndoStack e QSaveFile são mecanismos úteis, mas não substituem o projeto de domínio. [v0.5, proposta] Pacote de projeto em SQLite (objetos, revisões, critérios) com arrays de resultados em arquivos binários versionados por hash ao lado; decisão final por ADR no G01. Migração nunca corrige silenciosamente um projeto já emitido.

## 9. Reaproveitamento dos projetos existentes

A inspeção estática encontrou bases úteis, mas não demonstrou um solver global de edifícios pronto. As origens abaixo são condições de investigação e adaptação, não módulos aceitos automaticamente.

| Projeto | Componentes candidatos | Condição de integração |
|---|---|---|
| FNSvigas / VigaCalc | Flexão, cortante, torção, ELS, detalhamento, DXF, memorial (`viga.py`, `esforcos.py`, `armacao.py`) | Entradas cm/MPa/tf/tf·m e cálculo kN/cm: conversão explícita. `esforcos.py` é viga contínua com EI constante: não promover a pórtico. `armacao.py` mede por fora com arredondamento: distinguir do desenvolvimento pelo eixo |
| FNSvigas — protensão [v0.5] | `protensao_calculo.py`, `protensao_editor.py`, `protensao_3d.py`, `protensao_ifc.py`, `protensao_dxf.py`, `desenho_protensao.py` | Inventariar escopo (vigas pós-tracionadas?), perdas e casos de referência antes de planejar o G13 |
| SapCalc / SapataCalc | Sapatas, contato, recalques, armaduras, importação, memoriais; validação, migração e fingerprint (`project.py`) | Adaptar fingerprint e migração a revisões de edifício |
| FundaCalc | Estacas, sondagens, verificações geotécnicas, blocos | Integração por domínio após auditoria; não forma sozinho um laço solo–estrutura |
| Nokkentved | Leitura de esforços do TQS (`ESFORCOS-ATUANTES`), reações em estacas, lote | Preservar simultaneidade e convenção de sinais do TQS (classe `Convencao`) |
| CalcPunc | Punção, geometria, detalhamento, DXF (`exportar_dxf.py`) | Integrar o exportador à cena documental comum |
| CalcPunc — integração TQS [v0.5] | `importacao_tqs/`: planta de formas DXF com camadas TQS, listagem `GREANA01.LST`, negativas do PavPlus, reconhecimento de pilares; `exportar_tqs.py`: detalhamento para o editor de armação do TQS (MACICOS.PY) | Base do R1 (complemento do TQS) e do extrator de baselines (seção 19). Generalizar para vigas e pilares |
| BlocoCalc | Contratos imutáveis N/mm/MPa (`schemas.py`, versão efetiva 8), adapter CalculiX (`fem/ccx.py`) | Reconciliar comentário de versão; reaproveitar o padrão de adapter de solver externo. `BlocoCalc_v1.0.1` não se confunde com `BlocoCalc` |
| MuroCalc | Contenções, edição geométrica, 3D three.js, IFC de barras e sólidos (`ifc.py`) | Revisar origem global, precisão e identificação |
| ProCalc | Referências DXF/PDF | Não demonstra motor de protensão |

Para cada componente: origem, versão, dependências, domínio de validade, convenções de sinais e unidades, testes, divergências entre cópias (há cópias dentro de `fundacalc/apps/`), casos legados reproduzíveis e contrato sem estado de interface. Não escolher automaticamente a pasta com nome de versão mais recente. Imports genéricos (`import projeto`) substituídos por namespaces inequívocos. Defaults de exemplo removidos da fronteira. Preservar os programas de origem e seus casos.

[v0.5] **Observação sobre a pilha:** todos os apps da família são Streamlit. O reaproveitamento é de motores de cálculo, desenho DXF, IFC, memorial e testes; nenhuma tela, nenhum padrão de interação e nenhum componente three.js entra no desktop sem reescrita.

Para barras, testar formas retas, dobras de vários ângulos, ganchos e estribos, distinguindo comprimento geométrico, cotado e de fabricação. Para IFC, unidades, pavimentos, hospedeiros, IDs e coordenadas grandes. Para solvers externos, erro, cancelamento e não convergência retornam corretamente ao aplicativo.

## 10. Arquitetura e pilha

| Camada | Responsabilidade |
|---|---|
| Domínio | Objetos, materiais, unidades, identificadores, critérios e revisões |
| Geometria | Curvas, sólidos, transformações, consultas espaciais e BVH |
| Aplicação | Comandos, transações, seleção, diferenças e desfazer/refazer |
| Motores | Análise, dimensionamento, colisão e regras de engenharia |
| Adaptadores | Projetos existentes, TQS (leitura/escrita documentada) e solvers externos |
| Apresentação | Shell Conceito A, vistas 2D, visualizador 3D |
| Documentação | Motor de vistas, cena vetorial, anotações, folhas e exportadores |
| Interoperabilidade | IFC, DXF, PDF e demais formatos com escopo documentado |
| Persistência | Pacote versionado, recuperação e migrações |
| Processamento | Tarefas em segundo plano, progresso, cancelamento, resultados ligados à revisão |

Python/PySide6 é a hipótese inicial. [v0.5] **Fronteiras de desempenho declaradas desde o início**, para que os contratos nasçam com arrays e não com um objeto Python por barra: (1) montagem e solução esparsa; (2) BVH e consultas de colisão; (3) renderer; (4) remoção de linhas ocultas no motor de vistas. Cada uma pode ser numpy/scipy, biblioteca compilada existente ou módulo próprio compilado, decidido por medição.

[v0.9] **Mudança em 07/11/2026:** o Eng. Rodrigo voltou à ideia inicial de **uso comercial** (software proprietário). Vale o que está abaixo só onde não contraria isto: dependências GPL/AGPL saem (LibreDWG descartado; CalculiX e Code_Aster só como programa separado, a confirmar por ADR); LGPL fica com ligação dinâmica; o DWG volta a ser decidido entre o SDK da ODA e o ODA File Converter (G03). D-02 e D-07 revistas abaixo.

[v0.5, substituído em parte pela v0.9] **Licenças.** O Estructo seria **código aberto sob GPL-3.0** (D-02 e D-07, 05/11/2026). Consequências na época:
- Com licença GPL-3.0, bibliotecas GPL passam a ser compatíveis: LibreDWG para DWG, CalculiX e Code_Aster como solvers externos. Com licença permissiva (MIT/Apache), elas continuam só como processos externos, sem distribuição conjunta.
- O SDK da ODA é proprietário e não pode ser redistribuído junto com código aberto. O DWG passa a depender do LibreDWG, cuja **escrita de DWG ainda é limitada**: risco a medir no G03 (abrir no AutoCAD e no TQS).
- OpenSees tem licença própria com restrições; continua só como referência de formulação e benchmark, nunca incorporado.
- PySide6 é LGPL, compatível com as duas opções.
- Toda dependência nova registra licença e modo de uso.

**O que nunca vai para o repositório público:**
- Saídas e modelos do TQS (V22 plena e V23 estudante). Os baselines ficam num repositório **privado** separado (`estructo-baselines`). No público entram só os casos descritos, os extratores e os relatórios de comparação sem as listagens brutas. Publicar comparações nominais com o TQS depende da revisão do EULA.
- Texto das normas ABNT, que tem direito autoral. O código cita o número do item e a fórmula, sem reproduzir o texto.
- Projetos de clientes, inclusive o edifício canônico do CT-17. Ele fica no repositório privado, anonimizado se for usado em relatório.
- Credenciais e integração com a conta do site EstructoCalc (`acesso_estructocalc.py` e afins). Os motores dos apps da família podem ser abertos (P12), mas o controle de acesso do site não entra no Estructo.

### 10.1 Controle por IA via MCP [v0.10]

Pedido do Eng. Rodrigo (10/11/2026): o Estructo nasce preparado para ser controlado por inteligência artificial pelo **Model Context Protocol (MCP)**, para modelar, gerar desenhos e executar comandos.

**Princípios (valem desde já, em todo gate):**
1. **Um caminho só.** Toda ação da IA passa pelos mesmos comandos da camada de Aplicação que a interface usa (comandos de domínio, diferenças, desfazer e refazer; hoje em `estructo/modelo/comandos.py`). A IA nunca escreve direto no modelo nem na tela.
2. **Domínio sem interface.** O pacote `estructo/` continua sem Qt, para o servidor MCP agir na sessão aberta do usuário ou rodar sem tela (processamento em lote).
3. **Comandos descritos.** Cada comando tem nome estável, parâmetros tipados e serializáveis (JSON), unidades declaradas (as da tela, convertidas na borda como hoje) e IDs estáveis. Comando novo já nasce assim.
4. **Mesmo crivo.** A ação da IA passa pela consistência (7.1), pelos critérios e pelas verificações, que recusam ou marcam como fariam com o usuário. A IA não aprova resultado, não muda critério normativo aprovado e não emite prancha: isso fica com o engenheiro.
5. **Rastro.** Cada pedido da IA entra na pilha de desfazer como uma ação só, com rótulo "IA: ...", e na trilha de auditoria (7.5) com a origem "IA". O que mudou aparece realçado na planta e no 3D, e um Ctrl+Z desfaz.
6. **Permissões.** Três níveis: *Leitura* (consulta modelo, resultados, consistência e capturas), *Proposta* (a IA monta a diferença e o usuário aceita ou recusa, com a prévia fantasma do lançamento) e *Execução* (aplica direto). Padrão: Proposta. Ação que não se desfaz (gravar por cima, apagar arquivo, emitir) sempre pede confirmação.
7. **Local por padrão.** Servidor MCP na máquina do usuário (stdio ou localhost); acesso remoto só por decisão própria.

**Superfície prevista (ferramentas e recursos MCP):** consulta (edifício, pavimentos, elementos, critérios, consistência, resultados quando houver, captura de vista); modelagem (pilares, vigas, lajes, cargas, eixos, replicação de pavimentos); documentação (vistas, pranchas, exportação DWG, DXF, PDF e IFC); processamento (análise e dimensionamento, com andamento e cancelamento); recursos com o modelo, os critérios e o catálogo de comandos.

**Dependência e decisão.** SDK Python oficial do MCP (licença a conferir no registro de licenças antes de entrar). Protocolo, transporte, permissões e mapeamento dos comandos decididos por ADR antes do primeiro servidor. **Decidido em 10/11/2026 (D-08):** os princípios valem já (custam pouco agora e muito depois); servidor de leitura e modelagem depois do G05A; documentação depois do G11A; processamento depois do G04.

Decisões de arquitetura pendentes, cada uma com ADR (problema, alternativas, evidências, restrições, escolha, condição de revisão): unidades canônicas (G00), formato de projeto (G01), renderer (G02), motor vetorial 2D (G03), kernel geométrico (G03), backend de solver (G04), perfil IFC (G03). Backend escolhido declara capacidades; parâmetro não suportado bloqueia a execução em vez de ser ignorado.

---

# Parte D — Produção

## 11. Armaduras

### 11.1 Geometria da barra
Cada ocorrência tem: identificador, marca, material, diâmetro nominal e hospedeiro; curva espacial por segmentos retos e arcos, com orientação e continuidade; raios e ângulos com convenção explícita (raio interno ou do eixo); ganchos, dobras, emendas, ancoragens e conectores; posição, cobrimento e relações de espaçamento; grupo paramétrico de distribuição com acesso às ocorrências; comprimento desenvolvido derivado da curva exata e massa por critério documentado (massa linear da NBR 7480). A malha cilíndrica de exibição deriva dessa geometria; comprimentos e quantitativos nunca vêm da malha.

[v0.5] **Dois diâmetros por bitola:** nominal (regras normativas, área, massa) e **envolvente** (nervuras incluídas, para choque físico e congestionamento). O envolvente vem de tabela por bitola (NBR 7480 ou fabricante), registrada como critério.

Protensão tem objetos próprios (tendões, bainhas, ancoragens), não é barra passiva.

### 11.2 Editor de armaduras com a produtividade do TQS
Armadura é entidade com propriedades, grips, formas, distribuição, posições e tabelas; com inspeção da origem dos esforços, revisão e regeneração por elemento (referência: Ferro Inteligente do TQS, que trata longitudinais, estribos, grampos e formas genéricas como entidades com atributos).

Separação entre requisito de dimensionamento, solução de barras e representação gráfica. Ancoragens, emendas e conectores têm objetos e verificações próprios; ancoragem resistente não é deduzida de uma barra desenhada comprida.

Operações: criar/copiar/espelhar barras, alterar pontas e dobras, editar estribos e grampos, distribuir por faixas, variar espaçamento, excluir ocorrências, ajustar emendas e conferir colisões. Prévia 2D/3D antes da confirmação. Deslocar a forma rebatida ou seu texto altera só o desenho.

Convenções de cotagem e dobra são campos de projeto/barra. O TQS distingue medidas externas, desenvolvimento no eixo e trecho simples; a comparação de quantitativos depende da mesma convenção. Comprimento exato, cotado, arredondado para fabricação e comercial são valores distintos quando necessário. Raio de dobra mínimo pelo diâmetro do pino da NBR 6118 por bitola e tipo de aço, verificado.

Marcas N1/N2 são independentes dos IDs. Agrupar exige aço, diâmetro, forma, raios e fabricação compatíveis, não só comprimento. Renumeração tem escopo e prévia; emissão pode congelar marcas. Barras variáveis têm tabela por ocorrência; exclusões e repetições de pavimentos não são contadas duas vezes.

Editar não significa verificar resistência (a documentação do AGC do TQS separa essas responsabilidades). Estados visíveis e separados: geometria válida, fabricação, colisão, resistência/serviço e aprovação.

### 11.3 Reconciliação após novo cálculo
Ciclo: gerada → editada → necessita verificação → verificada → aprovada. Verificada exige as verificações sobre aquela revisão; aprovada é ato registrado. Alterar algo aprovado revoga a aprovação nos itens afetados.

O Editor Rápido do TQS regenera desenhos e sua documentação registra riscos de perda de alterações gráficas; o Estructo trata a preservação explicitamente com três estados: **B** (base automática usada na edição), **U** (solução atual do usuário), **N** (nova proposta automática). Alterações independentes são incorporadas; conflitos de diâmetro, forma, posição, requisito ou supressão são apresentados. A correspondência usa hospedeiro, região, papel e identidade, não proximidade. Barra travada pelo usuário que ficou insuficiente permanece visível e pendente.

Anotações são preservadas por âncoras semânticas; se a barra ou face desaparecer, a referência fica órfã e pode ser reassociada, nunca recolocada no objeto mais próximo. O engenheiro compara massas, marcas, peças novas e suprimidas antes de aceitar.

### 11.4 Casos de aceite de detalhamento [v0.5, reunidos]
Pilar (pranchas do escritório, D-231): lance simples, continuidade entre lances, mudança de seção com barra dobrada ou espera, emendas, distribuição variável de estribos, seção não retangular. Viga: contínua de três vãos com negativos, porta-estribos, estribos com trechos de espaçamento variável, ancoragem em apoio extremo, viga de transição. Laje: positivas e negativas com cortes, borda livre, furo ([v0.13] ampliado na 11.6: balanço, canto, lajes de vãos e espessuras diferentes, nervurada, treliçada, lisa com punção). Conferir correspondência de barras entre vistas, comprimentos, marcas, massa e ausência de sobreposição de textos em escalas diferentes.

### 11.5 Editor gráfico e de armaduras [v0.12]
Pedido de 12/11/2026, decidido no ADR-0007 (decisões respondidas pelo Eng. Rodrigo às 00h30; ADR aprovado à 01h00):

- Editor único: núcleo 2D comum (o da planta, separado em pacote próprio) e uma aplicação por tipo de documento
  (planta de fôrmas, detalhe típico, armaduras por elemento, prancha), como o EAG do TQS.
- Os dados do Estructo são a fonte; DXF é saída, com a identidade do ferro para reabrir; DXF de fora entra como
  desenho simples e vira ferro por "Transformar em ferro". DWG direto só depois do ADR da biblioteca DWG (G03).
- Ferro inteligente com barra, distribuição e representação separadas (11.1 a 11.3); tabela e resumo ligados e sempre
  atualizados; textos de ferro em Romans, como no TQS.
- O detalhamento dos apps da família (SapataCalc, FundaCalc, MuroCalc, CalcPunc, VigaCalc com protensão) é o estilo
  que o Estructo entrega: o DXF de cada app, em casos sintéticos, é a referência de aceite da aplicação
  correspondente; pilar segue as pranchas de pilares do escritório (D-231, 12/11/2026).
- Os ferros aparecem em 3D com geometria realista ao lado do 2D, com interferências (12) e engarrafamento proposto em
  pilares e vigas.

Fases e itens: ROADMAP, Fase P.

### 11.6 Dimensionamento e detalhamento de lajes [v0.13]
Pedido do Eng. Rodrigo em 12/11/2026 (00h38): o detalhamento de lajes exige, por si só, muito esforço, e o plano tem
de tratá-lo assim. Até a v0.12 ele aparecia só como uma linha no DIM-03, um caso na 11.4 e um item da 13.5.

Plano aceito pelo Eng. Rodrigo em 12/11/2026 (00h51, L.0), com as propostas das D-130, D-131 e D-133.

**Por que é uma frente própria.** Nenhum app da família detalha lajes (o CalcPunc trata a punção e lê as negativas
do PavPlus do TQS, mas não gera positivos e negativos). A referência é só o TQS e o padrão do escritório. E a laje
junta, num só elemento, problemas que nas vigas e nos pilares ficam separados:

1. **Esforços em superfície, não em barra.** Os momentos da grelha (ou da malha) têm de ser integrados em faixas e
   regiões, com a regra de suavização dos picos junto aos pilares e da largura de cada faixa (6.3). Os momentos
   volventes (torção da placa) entram no dimensionamento por critério declarado.
2. **Região e direção.** Cada laje tem direção principal, regiões de positivo e faixas de negativo sobre cada apoio,
   que dependem do contorno, das vigas, dos furos, das bordas livres e das lajes vizinhas (continuidade, desnível,
   espessuras diferentes, rebaixo).
3. **Dimensionamento.** Flexão por faixa nas duas direções com a altura útil de cada camada, armaduras mínimas e
   máximas, bitola e espaçamento máximos, cortante sem armadura transversal e, quando faltar, armadura de
   cisalhamento; punção nas lajes lisas (motor do CalcPunc), com a armadura contra colapso progressivo; flecha
   imediata e diferida com fissuração, e abertura de fissuras. Itens da NBR 6118 a conferir na edição vigente:
   seção 19 (lajes e punção), seção 20 (detalhamento de lajes), 13.2.4 (espessuras mínimas), 13.3 e 17.3 (ELS).
4. **Solução de barras.** É a parte que mais pesa. Positivos em malha nas duas direções, negativos sobre os apoios
   com comprimento por lado, alternância, ancoragem nos apoios extremos, bordas livres (grampos em U), reforço em
   furos, armadura de canto, balanços, ligação com lajes rebaixadas, padronização de bitolas e espaçamentos,
   barras corridas ou emendadas pelo comprimento comercial, e telas soldadas como alternativa. Tudo isso por laje e
   por pavimento, com centenas de posições por planta (limite do TQS Pleno: 1000 lajes por pavimento, 1.3).
5. **Desenho.** Plantas de armação positiva e negativa separadas, cada posição desenhada uma vez com a faixa de
   distribuição entre parênteses, negativos com o comprimento de cada lado do apoio, cortes, tabela de ferros e
   resumo, e o esquema de corte das telas (`docs/desenho/PADRAO-DESENHO-ARMACAO.md`, seções 6 e 7.5).
6. **Edição e reconciliação.** O editor de lajes é uma aplicação do editor gráfico (11.5) com faixas associadas: mudar
   a faixa recalcula a quantidade, e um novo cálculo reconcilia com o que o usuário editou (11.3). O caso típico de
   perda no TQS é justamente redesenhar as lajes depois de editar.
7. **3D e interferências.** Os negativos das lajes cruzam as armaduras das vigas e dos pilares (CT-23, 12.3): alturas
   úteis por camada, cobrimento e engarrafamento sobre os apoios.

**Tipos de laje, em ordem de entrada (D-130).** Maciça primeiro (escopo da primeira versão útil, P7); depois
lisa e cogumelo (punção do CalcPunc), nervurada e treliçada (geometria pelo catálogo de fôrmas, D-95, com a nervura
como viga T e a capa como laje), e por último a protendida (G13, motor do FNSvigas). Escadas e reservatórios usam o
mesmo motor de laje, com o seu desenho.

**Fonte dos esforços (D-130 e D-131).** A grelha do pavimento (K.3, Modelo IV) é o padrão, como no TQS.
Tabelas de lajes isoladas (Czerny, Bares) servem só de oráculo nos testes e de pré-dimensionamento, nunca de
resultado. Antes do solver próprio (G04, G07), os esforços podem vir do TQS pela listagem da grelha que o CalcPunc já
lê (G04T), identificados como importados. Assim o desenho e a edição das lajes podem andar antes da análise própria.

**Como a frente se divide.** Fase L do ROADMAP, com o gate G10L (16):

- L.0 aceite deste plano e das dúvidas D-130 a D-133;
- L.1 referência: critérios de lajes do TQS V22 (`docs/inventario/TQSW.md`), DXFs de lajes do `REF-TQS\DXF EXEMPLOS`
  e pranchas de lajes do escritório (D-132), resumidos como especificação, sem copiar arquivos;
- L.2 domínio de regiões, direções e faixas de armadura, sem esforços;
- L.3 esforços por faixa (importados no R1/R2, próprios depois do G07);
- L.4 a L.6 dimensionamento: flexão, cortante e punção, ELS;
- L.7 solução de barras, a parte maior, quebrada em subitens por situação;
- L.8 aplicação Lajes no editor (Fase P), com faixas associadas e reconciliação;
- L.9 3D e interferências com vigas e pilares;
- L.10 demais tipos (lisa, nervurada, treliçada; protendida no G13);
- L.11 aceite contra o TQS com tolerâncias aprovadas antes.

**Esforço.** É a maior frente de detalhamento do plano, maior que vigas ou pilares. Ela tem gate próprio para não
travar o G10A (vigas e pilares) nem ser travada por ele. As peças comuns vêm da Fase P: núcleo 2D, ferro inteligente,
faixas, tabela, 3D e DXF. Por isso a P.1 a P.5 continuam antes da L.7 e da L.8.


### 11.7 Blocos sobre estacas [v0.14]
Pedido do Eng. Rodrigo em 12/11/2026 (08h26): solver de blocos de coroamento rígidos e flexíveis, com vários pilares
de qualquer forma, reações nas estacas por Nokkentved ou método mais avançado, bielas e tirantes visíveis e
editáveis, todas as verificações, vários métodos comparados (resultado e convergência), visualizador do bloco isolado
em 2D e 3D com as cargas da envoltória à vista e detalhamento em DXF no padrão do SapataCalc e dos DXFs de blocos do
escritório. **[proposta]** até o aceite do Q.0.

Proposta completa em `docs/blocos/PROPOSTA-BLOCOS.md`; arquitetura no ADR-0010 (Proposto); dúvidas D-200 a D-211.
Resumo:

- **Reações** por cinco métodos sobre a mesma entrada: R1 Nokkentved (porta do FundaCalc), R2 bloco rígido de 6 GL
  (Schiel generalizado, estacas inclinadas e de rigidez diferente), R3 grelha sobre molas (como o TQS, no kernel do
  ADR-0009), R4 placa sobre molas (porta do `plate.py` do SapataCalc) e R5 sólido 3D elástico; quadro comparativo
  com convergência de malha.
- **Bielas e tirantes**: treliça espacial gerada (pilar repartido em sub-regiões pela tensão linear da seção, bielas
  dentro da faixa de ângulos da 22.3.1, tirantes entre estacas, entre pilares e nas estacas tracionadas), editável,
  resolvida pelo caminho elástico e por mínimo volume de aço; Blévot e CEB-70 como conferência; integração de
  tensões do sólido e otimização topológica para comparar e visualizar.
- **Verificações** geotécnicas (NBR 6122) e estruturais (NBR 6118, 22.3, 22.7, 21.2, 19.5, 9.4, 17.3.3), cada uma
  com item, combinação crítica e "Por quê?".
- Gate próprio **G10B**, Fase Q do ROADMAP. Usa a Fase P para o desenho; não trava nem é travada pelo G10A.

### 11.8 Pilares: solver, dimensionamento e detalhamento [v0.15]
Pedido do Eng. Rodrigo em 12/11/2026 (08h35): resolver pilares pela curvatura aproximada, pela rigidez κ aproximada,
pelo pilar-padrão acoplado a N-M-1/r e pelo método geral; tratar os esforços do pórtico, a segunda ordem e os efeitos
locais e localizados; dimensionar e detalhar; ferramentas de análise local das lâminas de pilares-parede na edição de
armadura; pilares-parede discretizáveis no modelador; curvas e superfície de interação em 2D e 3D. U.0 aceito pelo
Eng. Rodrigo em 12/11/2026 (ADR-0011 aprovado).

Proposta completa em `docs/pilares/PROPOSTA-PILARES.md`; arquitetura no ADR-0011 (Aprovado em 12/11/2026); dúvidas D-220 a D-235.
Resumo:

- **Núcleo de seção comum** (`estructo/concreto/secao/`): polígonos com furos e barras, concreto até C90, integração
  analítica exata com tangente e fibras como conferência; equilíbrio, ELU pelos domínios, superfície (N, Mx, My),
  curvas Mx-My e N-M, N-M-1/r com EIsec e κ. Serve também a estacas, arranques de blocos e vigas.
- **Lance isolado** com sete caminhos sobre a mesma entrada: dispensa (λ1), curvatura aproximada, κ iterativo e direto,
  N-M-1/r, método geral (barra própria NLFG, comprimento de arco, carga-limite, convergência por refinamento) e a
  fórmula de interação da 17.2.5; método de projeto por critério e quadro comparativo.
- **Pilar-parede** em três níveis: seção inteira, lâminas e faixas da 15.9.3, modelo com malha (faixas ligadas,
  método geral do conjunto); com "Discretizado", esforços por lâmina vindos do pórtico (frente Análise).
- **Visualização**: superfície 3D no VTK com as combinações e a seta de 1ª para 2ª ordem, curvas 2D interativas.
- Detalhamento pelas pranchas de pilares do escritório (D-231) com a Fase P; contrato de esforços na base e de arranques com a Fase Q.
- Gate próprio **G10P**, Fase U do ROADMAP. Começa com esforços digitados; esforços próprios depois do G04/G06/G09.

## 12. Colisão de armaduras [v0.5]

Objetivo O5. Gate G03A (básico) e G10A (em elementos dimensionados).

### 12.1 Representação geométrica
Colisão é calculada sobre a geometria exata, nunca sobre a malha de exibição: cada trecho reto é uma **cápsula** (segmento + raio), cada dobra um **toro parcial** (ou cadeia de cápsulas com erro de corda limitado e declarado). Distância segmento–segmento é exata e barata. Uma BVH por hospedeiro e uma global aceleram a busca. O concreto (faces do hospedeiro), furos, insertos, bainhas e ancoragens de protensão entram como obstáculos.

### 12.2 Classes de ocorrência
| Classe | Definição | Diâmetro usado | Severidade padrão |
|---|---|---|---|
| C1 Interpenetração | Distância entre eixos < soma dos raios | Envolvente | Grave |
| C2 Espaçamento | Distância livre abaixo do mínimo normativo entre barras paralelas (horizontal e vertical, em função de φ, dmáx do agregado e 20 mm, conforme NBR 6118 — conferir o item na edição 2026) | Nominal | Média |
| C3 Cobrimento | Distância à face abaixo do cobrimento nominal da classe de agressividade | Nominal (e envolvente como alerta) | Grave |
| C4 Concretagem | Abertura insuficiente para passagem do vibrador ou do concreto em regiões congestionadas (critério configurável, NBR 14931 como referência) | Envolvente | Leve/média |
| C5 Fora do hospedeiro | Trecho de barra fora do concreto | Nominal | Grave |

Exceções legítimas, que não são colisão: barras em contato numa emenda por traspasse, estribo envolvendo longitudinal, feixes declarados. São reconhecidas pelo papel das barras, não por tolerância.

### 12.3 Nó viga–pilar e cruzamentos
O caso real mais comum: negativos de duas vigas ortogonais cruzando sobre o pilar, com as barras do pilar passando. O detector reconhece o padrão e o critério define **prioridade de camadas** (qual direção passa por cima), com efeito declarado na altura útil d. A alteração de d volta ao dimensionamento como "necessita verificação", nunca é absorvida em silêncio.

### 12.4 Resolução
**Resolução assistida** (decisão de 05/11/2026). Um **menu de avisos de colisão** lista os problemas por classe, elemento e pavimento; cada situação traz uma **proposta de resolução automática específica**, que o engenheiro aceita, ajusta ou recusa. Propostas por situação: cruzamento no nó viga–pilar → trocar a prioridade de camadas (com o novo d mostrado); espaçamento insuficiente → redistribuir dentro da faixa ou trocar bitola/quantidade mantendo a área; cobrimento → recuar a barra ou ajustar a dobra; barra fora do hospedeiro → encurtar ou dobrar a ponta; interpenetração com estribo ou gancho → girar o gancho ou deslocar o estribo. Cada proposta mostra antes/depois em 2D e 3D, é aplicada como comando com desfazer e gera reverificação de colisão e de dimensionamento. Não há resolução em lote sem confirmação item a item ou por grupo explicitamente selecionado.

### 12.5 Saídas
Lista com filtro por classe, elemento e pavimento; marcador no 3D e na vista 2D; câmera "ir para colisão" com corte automático; relatório no pacote de emissão; contagem por elemento no inspector.

### 12.6 Casos de aceite
CT-20 nó de pilar de canto com duas vigas e negativos; CT-21 emenda por traspasse em pilar com mudança de seção; CT-22 viga com duas camadas e estribos com gancho de 135°; CT-23 laje com negativos sobre viga e furo próximo. Cada um com colisões plantadas conhecidas (oráculo) e versão limpa sem falso positivo.

## 13. Documentação: vistas, pranchas, formas e armaduras

Objetivo O4.

### 13.1 Modelo, Vista e Folha (mecânica Revit)
A referência Revit é a separação entre elementos do modelo e anotações específicas de vista, com produção documental vinculada, refletida em três escopos visíveis: **Modelo, Vista e Folha**.

O motor de vistas seleciona objetos por nível/fase/filtro, aplica plano de corte e profundidade, extrai curvas e regiões, resolve ocultação, aplica estilos e acrescenta overlays. A saída é uma cena vetorial única para tela e impressão. Fontes, textos e espessuras têm dimensão em papel; a geometria fica em escala real. Faixas de vista distinguem corte, projeção e profundidade.

Plantas de forma, cortes, elevações, chamadas, detalhes e vistas de armadura têm orientação e convenções documentadas.

### 13.2 Templates e precedência
Templates atribuídos mantêm as vistas ligadas ao padrão; aplicar propriedades uma vez é outra operação. Propriedades controladas são identificadas. "Por que está oculto?" mostra a regra responsável. Precedência: padrão global → categoria → template → filtros → exceção por vista/objeto → inspeção temporária.

### 13.3 Cotas, etiquetas e tabelas
Cotas permanentes e etiquetas consultam referências geométricas e propriedades: alterar a seção atualiza o rótulo; cotas medem as faces/eixos associados. Cota que dirige geometria é comando de modelagem, com efeito no cálculo; cota documental é overlay. Textos complementares e exceções são rastreáveis, sem esconder divergência com a geometria real. Tabelas de aço, resumo por bitola e índice são consultas do modelo e da revisão de barras.

### 13.4 Planta de formas [v0.5]
Gerada do modelo por pavimento, com template do escritório:
- Cotas automáticas de eixos, entre faces de pilares e de vigas, e totais; cotas associativas.
- Etiquetas de vigas (`V12 15×50`), pilares (`P5 20×60`, com indicação de nasce/morre/continua) e lajes (nome, espessura, nível, rebaixo).
- Níveis, rebaixos e desníveis com hachura e simbologia, furos e shafts, vigas invertidas tracejadas.
- Indicação de cortes com vistas de corte geradas.
- Quadro de pilares e carimbo.
- Anticolisão de textos: algoritmo de posicionamento com prioridades e posições travadas pelo usuário preservadas na regeneração.
- [v0.19] **Título automático** da planta de fôrmas (pedido do Eng. Rodrigo em 16/11/2026): gerado do pavimento
  (nome, nível e escala) e posto no **canto superior esquerdo** da planta, regenerado quando o pavimento muda.
- [v0.19] **Cotagem automática** das plantas de fôrmas e de locação (pedido de 16/11/2026): cadeia de cotas **entre os
  eixos dos pilares** e cadeia de **cotas acumuladas dos eixos** a partir do eixo de origem, nas duas direções, sem
  sobreposição com elementos, textos e outras cotas. Distâncias das linhas de cota, lados, arredondamento e o que cotar
  ficam nos critérios (Central de critérios, categoria Desenho de fôrmas). O estilo segue as plantas de fôrmas do
  escritório quando o modelo chegar; até lá, as camadas e fontes do padrão de desenho (LINHACOTA, Romans).
- [v0.21] **Acréscimo de 05/12/2026: automatizações das plantas de fôrmas** (pedido do Eng. Rodrigo):
  - **Cotagem automática** reforçada como automatização do Estructo: além das cadeias de eixos (v0.19), as cotas dos
    elementos (faces dos pilares aos eixos, larguras de vigas, furos e aberturas, totais), sobre as cotas paramétricas
    já existentes (presas aos vértices). Comando «Cotar automaticamente» para o pavimento atual ou todos; a regeneração
    preserva o que o usuário fez (cota editada fica travada, cota apagada não volta). ROADMAP G.17a a G.17c.
  - **Títulos de fôrma em todos os pavimentos:** o usuário insere um título numa planta de fôrmas e o Estructo põe o
    mesmo título, na mesma posição em planta, em todas as outras plantas; cada instância pode ser apagada
    individualmente (apagar num pavimento não mexe nos outros, e a regeneração não a recria). O texto aceita campos
    (pavimento, nível, escala) resolvidos em cada planta. O título automático do canto superior esquerdo (v0.19) usa o
    mesmo mecanismo. Hipótese a confirmar: mover ou editar uma instância vinculada propaga às vinculadas; uma
    instância pode ser desvinculada. ROADMAP G.18a a G.18c.

### 13.5 Pranchas de armação [v0.5]
- **Vigas**: elevação com barras longitudinais e trechos de estribos, seções transversais, formas das barras rebatidas com marca, quantidade, bitola, comprimento; vigas contínuas quebradas entre folhas com referência.
- **Pilares** (pranchas do escritório, D-231; antes Eberick): por pilar e lance, um pilar ou grupo de pilares iguais por coluna com os lances empilhados do bloco ao último teto, seção 1:25 e elevação 1:50, quadro de detalhes construtivos e notas; identificação do pavimento e níveis inferior e superior; seção com barras, estribos e grampos e correspondência com as vistas; duas vistas longitudinais ortogonais com dimensões, arranques, continuidade, emendas e ancoragens pela geometria efetiva; trechos e transições de estribos; formas das barras junto ao detalhe com marca, quantidade, diâmetro, dimensões de fabricação e comprimento desenvolvido; cotas geométricas, de fabricação e pelo eixo distinguidas, com convenção e escala de cada vista. Hierarquia de linhas, textos e preenchimentos legível na impressão; cor não é a única forma de distinguir. Ajustes de apresentação não alteram a geometria de engenharia. O detalhe 2D fica na área central com o pilar armado em 3D ao lado; selecionar uma marca localiza suas ocorrências nas duas representações. As dimensões das pranchas de referência não são critério de cálculo.
- **Lajes**: positivas e negativas em planta com faixas de distribuição, cortes, tabela. [v0.13] Pranchas separadas de positivo e negativo, negativos com comprimento para cada lado do apoio, telas soldadas com esquema de corte; detalhes na 11.6 e no gate G10L.
- Padrão de desenho conforme NBR 7191 (conferir edição), formatos e margens da NBR 10068 e espessuras de linha da NBR 8403.
- [v0.5] **Camadas e penas seguem o padrão do TQS** (decisão de 05/11/2026). Internamente, cada entidade da cena documental tem uma categoria semântica (contorno de forma, barra, cota, texto de posição...) mapeada para a camada equivalente do TQS. Na exportação DWG/DXF, uma **tabela de conversão de camadas** leva as camadas TQS às camadas finais do CAD. Essa tabela é importada do arquivo `LAYERST.DAT` do escritório, que funciona como um CTB do AutoCAD. O arquivo fica no repositório privado até se confirmar que pode ser publicado. Há um arquivo por tipo de desenho; os dois, de **formas** e de **armaduras**, foram recebidos em 05/11/2026. [D-05, 08/11/2026] O Estructo não copia o remapeamento de camadas do TQS: os elementos (planta de fôrmas e detalhes de armadura) têm níveis pré-definidos, e um **único arquivo de configuração** converte cada nível na cor ou pena impressa e na camada do DXF, na geração da planta e na emissão de PDF e DXF. O `LAYERST.DAT` serve só para montar esse arquivo.

  Formato observado no arquivo de formas: texto CSV, uma linha por regra, `NOME,nível_TQS,campo3,cor`. São 59 regras (conferido pelo importador em 05/11/2026), mais duas linhas vazias no fim: por exemplo `VIGAS,1,0,7`, `PILARES,3,0,13`, `NOMEPIL,9,0,113`, `EIXOS,205,0,170`.
  - `NOME` é a camada final no CAD. Vários níveis TQS podem ir para a mesma camada (os níveis 60 a 69 viram todos `DESNIVEL`).
  - `nível_TQS` é o número da camada no TQS.
  - `cor` parece ser o índice de cor do AutoCAD (ACI, de 1 a 255).
  - `campo3` vale 0 em todas as linhas, menos em `SECVIGA2` (2). **Hipótese a confirmar:** é o tipo de linha (0 contínua, 2 tracejada).
  
  Os nomes coincidem com as camadas que o CalcPunc já lê na planta de formas do TQS (`NOMEPIL`, `DIMPIL`, `INSPIL`, `BURACO`, `VAZIOS`), o que confirma o mapeamento. O arquivo de **armaduras** tem o mesmo formato e 10 regras, todas com `campo3` = 0: `FERRO,6,0,160`, `FERROLONG,4,0,4`, `TEXTARM,2,0,50`, `TITULOS,7,0,124`, `INDICACAO,1,0,1`, `LINHAS,9,0,3`, `TITCORTE,5,0,113`, `HACHURA,14,0,9`, `LINHACOTA,3,0,3`, `BLOCOEPS,8,0,8`. Como os números de nível se repetem entre os dois arquivos com significados diferentes (o nível 6 é `PILHACH` nas formas e `FERRO` nas armaduras), **a tabela de conversão é escolhida pelo tipo de desenho**, nunca aplicada de forma global. A cena documental do Estructo marca cada folha ou vista como forma ou armadura.

  O importador terá teste com os dois arquivos reais: contagem de regras, destinos com vários níveis, linhas vazias (o de formas tem duas) e escolha da tabela pelo tipo de desenho.

- [v0.7] **Padrão de desenho de armação**: camadas, textos, cotas, símbolos, escalas, tabelas e prancha estão especificados em `docs/desenho/PADRAO-DESENHO-ARMACAO.md`, a partir de DXFs de exemplo do TQS V22 (que ficam fora do repositório). Achados que mudam o plano: (1) o desenho de elemento usa níveis TQS 200–255, e a numeração 1–14 do `LAYERST-armaduras.DAT` é a da **prancha de plotagem**, então a conversão do escritório se aplica à folha; (2) a chamada de barra tem ordem fixa (`quantidade  N<marca>  ø <bitola>  [C/<esp>]  C=<compr>`) e texto corrente de 2,0 mm no papel; (3) tabela de ferros por elemento com resumo por aço e bitola; (4) prancha com desenhos em linhas, tabela no alto à direita e carimbo por variáveis embaixo à direita; (5) perfil de exportação "compatível TQS". **Pilar segue as pranchas de pilares do escritório** (D-231, 12/11/2026; antes, a referência Eberick).

### 13.6 Pranchas e emissão
Arrastar uma vista para a folha cria viewport vivo; o usuário ativa, cota, anota e ajusta o recorte no contexto do papel e retorna à folha. Carimbos consultam obra, número, título, revisão e escalas; folhas multiescala não mostram escala global falsa. Chamadas entre folhas, regiões dependentes e quebras têm referências atualizáveis. [v0.5] **Montagem automática** de folhas por empacotamento de vistas, respeitando margens e posições travadas; regenerar uma folha não desfaz o arranjo manual aceito.

[v0.8] **Fluxo de emissão pedido em 07/11/2026** (`docs/interface/PEDIDOS-07-11-2026.md`, DOC-01 a DOC-14):
- Pranchas de fôrmas montadas como no Revit, arrastando a vista para a folha com carimbo e notas; botão Criar folha (a folha fica na pasta do pavimento e na lista de emissão).
- **Lista de emissão** com status por prancha: em edição, aguardando emissão, emitida, atualizar.
- **Emitir pranchas** de armadura a partir de uma seleção (todos os pilares, um conjunto…): modelo de prancha por tipo de elemento, com notas e detalhes típicos próprios; distribuição automática em A0–A4 por critérios (folha, selo, margens, espaçamentos, caderno, ordenação por sequência ou por área útil, relação e resumo do aço), como a janela Pranchas e RA do Eberick.
- Carimbo com campos do projeto e da folha, numeração "folha n de N" e nomenclatura dos critérios; espaço reservado para o **corte esquemático** nas folhas de fôrmas e de locação; catálogo de **blocos de detalhes típicos** posicionados por critério; **quantitativos** de fôrmas e concreto em tabelas paramétricas.
- **Revisões**: a primeira emissão grava "Emissão inicial da prancha" com a data; mudança posterior marca as folhas afetadas como "Atualizar"; cada reemissão acrescenta uma linha com descrição obrigatória ou gerada dos elementos alterados ("Alterado detalhamento das vigas V101, V110 e V115"), e a planta de fôrmas recebe a marca de revisão.
- **Duplo clique** num elemento da folha abre a edição dele; ao voltar, a folha e a relação de aço se atualizam.
- Pranchas de **cortes e perspectivas** a partir do 3D, com estilo por tipo de elemento, arestas, linhas ocultas e transparência.

[v0.16] **Fluxo de edição e emissão pedido em 13/11/2026** (`docs/interface/PEDIDOS-13-11-2026.md`, DOC-15 a DOC-23):
o processamento global gera os detalhes de armadura no projeto, mostrados na árvore em pastas por pavimento e categoria,
com miniaturas; duplo clique na miniatura abre o editor de armaduras do elemento; o botão **Verificar** marca o elemento
como verificado e detalhado; a folha nasce vazia, recebe os detalhes puxados por pavimento e a tabela geral de aço, e ao
ser salva fica **«aguardando emissão»**; **Emitir** converte todas as folhas (fôrmas e armaduras) nos formatos
escolhidos (DXF, PDF e, depois do ADR do G03, DWG). As folhas ficam ligadas ao modelador e aos detalhes: qualquer
edição muda a folha para **«atualizar detalhamento»**, com sinal vermelho; ao atualizar e confirmar, a revisão é
gerada automaticamente com a descrição dos elementos alterados. O elemento ou a fôrma verificado (símbolo verde) ganha
um cadeado na miniatura; reabrir e editar segue normal, mas ao concluir um aviso diz que o elemento já foi editado e
emitido, e salvar gera revisão na prancha emitida; a janela de emissão tem uma opção, desligada por padrão e com aviso,
para emitir sem gerar revisão (DOC-22, DOC-23).

Estados documentais: em elaboração, desatualizado, revisado, emitido. Um pacote contém revisões de modelo, critérios, resultados, dimensionamento, barras, colisões, vistas, templates, fontes e exportadores, com arquivos, hashes e relatório de pendências. Alterações posteriores não modificam o pacote. Estudo, revisão e executivo têm perfis de bloqueio explícitos (seção 7.5).

PDF vetorial, DXF e **DWG** saem do mesmo motor documental; [v0.7] a lista de corte e dobra também sai em **BVBS** (formato das máquinas de corte e dobra, oferecido pelo TQS); IFC sai do modelo físico e das barras (os quatro formatos são obrigatórios, decisão de 05/11/2026). RVT e arquivos internos do TQS não são presumidos. DWG exige biblioteca própria: as opções são o SDK da Open Design Alliance (pago, licença comercial), o ODA File Converter gratuito convertendo o DXF gerado (verificar se os termos permitem distribuir junto com o produto) ou LibreDWG (GPL, incompatível com distribuição fechada). Decisão por ADR no G03, com o DWG testado abrindo no AutoCAD e no TQS. Formatos suportados têm versão e matriz de teste. Acabamento feito em cópia externa não volta ao modelo.

### 13.7 Métrica de eficiência [v0.5]
Medir, num pavimento real, tempo e número de ações do "pavimento dimensionado" até "pranchas de formas e armação emitidas", contra o fluxo atual do escritório (TQS + acabamento em CAD). É a evidência do objetivo O4.

### 13.8 Importação de edifício detalhado do TQS [v0.19]
Pedido do Eng. Rodrigo em 16/11/2026 (D-10): depois que a edição, o detalhamento e a emissão estiverem prontos, mesmo sem
análise e dimensionamento, importar um edifício do TQS cujas armaduras já foram verificadas e detalhadas lá, montar no
Estructo as plantas de fôrmas, detalhar as fôrmas por ele e emitir as armaduras vindas do TQS. O Estructo **não calcula
nem verifica** nada nesse fluxo: a responsabilidade pelo dimensionamento é do TQS, e a origem fica registrada em cada
elemento, detalhe, prancha e memorial.

**Começa depois de:** Fase P (editor gráfico e de armaduras 2D, ferro inteligente, tabela de ferros única), detalhamento
padrão de cada tipo de elemento no edifício-modelo e fluxo de emissão (13.6, G11A: folhas, lista de emissão,
revisões). Não depende do G04 a G10.

**Fontes aceitas** (CLAUDE.md; desde 22/11/2026 o binário do TQS pode ser lido onde o texto não cobre, conferido contra o texto):
- **LDF** das plantas (arquivo textual de fôrmas do Modelador Estrutural), já lido para o Mod-Padrão (K.7a, K.7b, D-98).
  É o caminho principal da geometria, porque traz nós, eixos, seções e situações exatas.
- **DXF da planta de fôrmas** (F_2_2), lido pelas camadas do `LAYERST.DAT` de fôrmas (VIGAS, PILARES, NOMEPIL, EIXOS...)
  e pelas etiquetas (`V12 15×50`, `P5 20×60`). Caminho de reserva quando só há os desenhos (edifício de terceiros ou sem a
  pasta do TQS) e caminho de conferência do LDF. Reaproveita o reconhecimento de pilares do CalcPunc (`importacao_tqs/`).
- **DXF de armadura de cada elemento** (vigas V_7_4, pilares P_8_5, lajes L_3_14/L_3_15/L_3_4, sapatas Fun_4_3, blocos
  Fun_4_4, escadas E_22_2, reservatórios EE_25_1), com a tabela de ferros e o resumo de aço do próprio desenho como
  conferência. O formato dos textos e das camadas já foi estudado em `docs/desenho/PADRAO-DESENHO-ARMACAO.md`
  (79 DXFs de `Estructo_v0.1\REF-TQS\DXF EXEMPLOS`, 38 a fundo).

**Fôrmas.** Remontar pilares, vigas, lajes, eixos e níveis por pavimento; cotas e pés-direitos vêm do assistente do
edifício quando o LDF não os traz. O reconhecimento é **semiautomático**: uma janela de conferência mostra o DXF do TQS
ao fundo e os elementos reconhecidos por cima, com grau de confiança, e lista as pendências (pilar sem nome, seção
ambígua, viga sem apoio, laje aberta). Nada entra no modelo sem o aceite do engenheiro, e toda correção passa pelos
comandos de domínio (desfazer, MCP). Depois a planta de fôrmas é gerada e detalhada pelo Estructo (13.4) e comparada
automaticamente com a do TQS (contornos, cotas e etiquetas), com relatório de diferenças.

**Armaduras como ferros do Estructo (caminho bom).** Ler de cada DXF de elemento as chamadas de barra (no TQS cada campo
é um TEXT separado, na ordem `quantidade  N<marca>  ø <bitola>  [C/<esp>]  C=<comprimento>`), as polilinhas das barras
rebatidas com as medidas dos trechos, as faixas de estribos e as seções. Associar chamada e barra por proximidade e pela
soma dos trechos igual ao `C=`. Conferir cada posição contra a tabela de ferros e o resumo de aço do próprio desenho
(quantidade, bitola, comprimento e peso por bitola). As posições aprovadas viram barras do editor 2D (ferro inteligente
da Fase P), ligadas ao elemento importado, com origem «importado do TQS» e trava de cálculo: o Processar não as recalcula
nem as apaga. Tabela geral e resumo de aço só pelo `estructo/desenho/tabela_aco.py`; o desenho segue as pranchas do
escritório (`privado/REF-PRANCHAS`) e as camadas do padrão de desenho (FERRO 160, TEXTARM 50...), não o leiaute do DXF
do TQS.

**Armaduras como desenho (reserva).** O elemento cujo DXF não passa na conferência entra como detalhe-desenho: o DXF é
convertido para as camadas do Estructo e posto na folha como bloco, marcado como «desenho importado, sem ferro
inteligente». O aço dele entra no resumo apenas pelo que a tabela do TQS declara, também marcado. O engenheiro pode
promover o detalhe a ferros depois de corrigir as pendências.

**Emissão.** Os detalhes importados entram nas folhas como os nativos: puxar por pavimento, montagem automática, lista
de emissão, revisões e estados (13.6). Mudança posterior da fôrma marca o detalhe importado como desatualizado e pede
confirmação; o Estructo nunca refaz sozinho uma armadura importada.

**Fora do escopo inicial:** análise, dimensionamento, verificação normativa das armaduras importadas, colisão 3D de
barras importadas (a posição no espaço só é aproximada pelo desenho 2D) e a volta das armaduras para o TQS.

**Aceite (gate G11T).** Em 2 a 3 edifícios reais do escritório escolhidos pelo Eng. Rodrigo (um pequeno; um com laje
nervurada, pilares de seção variável ou vigas inclinadas; um com sapatas e blocos), com as tolerâncias aprovadas por ele
**antes** do primeiro caso (ponto de validação do CLAUDE.md):
1. Fôrmas: todo pilar, viga e laje reconhecido ou listado como pendência; nenhum elemento errado aceito sem aviso; a
   planta de fôrmas do Estructo sem diferença geométrica acima da tolerância contra a do TQS.
2. Armaduras: por elemento, as posições lidas iguais às da tabela do TQS em marca, quantidade, bitola e comprimento; o
   peso por bitola do resumo dentro da tolerância de arredondamento aprovada; a fração de elementos que caiu na reserva
   medida e registrada por tipo.
3. Emissão: pranchas de fôrmas e de armaduras emitidas em DXF e PDF e conferidas pelo Eng. Rodrigo nas capturas.
4. Esforço: tempo e número de ações da importação à emissão medidos num pavimento (métrica da 13.7).

Os DXFs, LDFs e pranchas desses edifícios nunca vão para o repositório: ficam em `privado/` ou no `estructo-baselines`;
no repositório só entram arquivos sintéticos no mesmo formato.

### 13.9 Procedimentos França: conferência e critérios de escritório [v0.21]

Pedido do Eng. Rodrigo (planejado em 30/11/2026, liberado em 05/12/2026; fila FR.1 a FR.9 no ROADMAP, Fase FR). Os
procedimentos internos da França & Associados (série 9xxx: checklists de desenho, critérios de detalhamento, planilhas
de punção e furos) são **referência**, não padrão (D-1060). O material tem direitos autorais e nunca vai ao repositório
(que é público); os originais ficam em `privado/franca/` (D-1061).

- FR.1: os checklists viram a conferência automática do projeto (`estructo/conferencia`): cada item sai OK, ALERTA ou
  NÃO VERIFICÁVEL; o ALERTA vira aviso na Central (origem «conferência do projeto») e a tabela completa sai no anexo do
  memorial. Só leitura do modelo e dos detalhes, sem cálculo novo.
- FR.2 a FR.9: cada regra entra como critério editável com a fonte citada, desligada quando muda resultado já aprovado
  (Lição 44); planilha não é oráculo (Lição 7); toda fórmula conferida contra a NBR 6118:2023 + Emenda 2026.
- Decisões D-1060 a D-1067 (30/11/2026) e D-1068 (05/12/2026).

## 14. Visualizador 3D — referência Trimble Connect

Objetivo O3.

### 14.1 Experiência
Fluidez, clareza espacial e precisão de inspeção comparáveis à referência. Igualdade de desempenho não é pressuposta; será medida.
- Órbita com pivô previsível, pan, zoom em direção ao cursor, enquadrar seleção.
- Vistas ortogonais e perspectiva, transições curtas, opção de reduzir animações.
- Cubo de orientação, eixos, retorno à vista anterior.
- Ocultar, isolar, transparência, filtros por pavimento e tipo.
- Planos de corte e caixa de seção com manipulação direta.
- Seleção de barras pequenas e sobrepostas, inclusive após cortes.
- Medições com capturas geométricas; medição visual distinta de geometria exata.
- Vistas salvas com câmera, cortes e visibilidade.
- Referências IFC com origem e transformação controladas.
- Fundo claro, arestas legíveis, sombreamento discreto.
- [v0.8] Vista 3D também em janela separada, com cor e transparência por elemento, corte em qualquer direção e anotações com captura gravada na pasta Anotações (VIS-05).

### 14.2 Estratégia de desempenho
- Renderização na GPU; cálculos e importações fora da thread de interação.
- Atualização incremental por diferença (seção 5.2); alterar uma barra não reconstrói o edifício.
- Instanciamento de geometria repetida sem perder a identidade individual. [v0.5] Barras como instâncias de cilindro por trecho e de toro por dobra, com LOD que vira linha espessa à distância.
- [v0.5] **Seleção por buffer de IDs na GPU** (renderização de identificadores), que é o que torna confiável escolher uma barra fina entre muitas; índice espacial no CPU para consultas e descarte.
- Níveis de detalhe; qualidade adaptativa durante a navegação, restaurada quando a câmera para.
- Importação progressiva, cache versionado e cancelamento.
- Dados exatos de engenharia separados das malhas de desenho.

Não decidir o motor por uma imagem bonita ou exemplo pequeno.

### 14.3 Caminhos técnicos
**Preferencial:** visualizador próprio integrado ao modelo do Estructo, com biblioteca gráfica escolhida por protótipo; permite edição paramétrica, funcionamento local e sincronização com o CAD. Candidatos a ensaiar [v0.5]: renderer nativo em Qt (OpenGL/Vulkan via Qt RHI ou biblioteca como VTK) e renderer web embutido (QWebEngine com three.js, que a família já conhece). O critério decisivo é a latência edição→imagem com atualização por diferença, não só o FPS.

**Embutir o visualizador oficial do Trimble Connect** [v0.5, recomendação]: retirar do caminho crítico. Exige modelo hospedado na nuvem Trimble, autenticação e licença, e não atende à atualização a cada edição nem ao uso offline. Manter o Trimble Connect apenas como verificador externo de IFC e como referência de experiência.

### 14.4 Ensaios e metas provisórias
Conjuntos: ligação isolada; pavimento; edifício; federados. Cargas sintéticas de ~1 mil, 10 mil e 100 mil barras, registrando segmentos, triângulos, objetos e transparências.

Medir na mesma máquina e resolução: tempo até primeira imagem e até interação; tempo de quadro mediano e p95/p99 num percurso repetível; latência de seleção, corte e atualização de uma barra; [v0.5] latência edição→3D de elemento e de pavimento; RAM/VRAM ao carregar e descarregar; qualidade geométrica em aproximação e estabilidade em coordenadas grandes.

Meta: ~60 quadros/s no conjunto intermediário e seleção ~100 ms, dependentes do hardware de referência. [v0.5] **Hardware de referência:** Acer Predator Helios 300, Intel Core i7, NVIDIA RTX 3070 Laptop (8 GB de VRAM), 16 GB de RAM, Windows 11. A GPU é folgada; os **16 GB de RAM são o limite provável** no conjunto de 100 mil barras e no Modelo VI de edifício grande, então memória entra como métrica de aceite e não só de registro. Uma segunda máquina, típica de escritório e sem GPU dedicada, entra no G14V. Registrar quedas e travamentos; precisão da barra e inspeção após corte têm prioridade sobre FPS médio. A comparação com o Trimble será feita quando o mesmo modelo estiver acessível nos dois ambientes.

## 15. Interoperabilidade IFC

### 15.1 Exportação
- Conjunto inicial pequeno de concreto e armaduras com semântica adequada (IfcReinforcingBar quando suportado pelo esquema escolhido).
- Preservar pavimento, material, identificação e vínculo com os elementos de origem; hospedeiro de cada barra.
- Barras derivadas das curvas exatas e das ocorrências; malhas simplificadas não determinam comprimentos.
- Esquema e perfil escolhidos por compatibilidade comprovada (proposta: IFC4 Reference View/Design Transfer, decidido no G03), sem prometer todas as versões.
- Unidades, posicionamento local/global e georreferenciamento controlados.

### 15.2 Importação e federação
Começar por referências IFC para inspeção, alinhamento e compatibilização. Converter IFC em objetos nativos é capacidade posterior, com mapeamento e relatório de limitações; sem promessa de ida e volta sem perdas. Objetos externos mantêm a origem; mudança numa referência gera comparação de revisão. [v0.5] Colisão entre armaduras e referências externas (instalações, insertos) entra depois da colisão interna, com as mesmas classes.

[v0.8] Na etapa BIM, plantas e IFC de várias disciplinas podem ser sobrepostos e manipulados (posição, visibilidade, transparência) para compatibilização (BIM-01).

### 15.3 Aceite
- Arquivo abre em visualizador independente; validação de esquema (IfcOpenShell) em etapa separada de geometria e propriedades.
- Contagem de elementos e barras confere com a origem.
- Posições, diâmetros, curvas, comprimentos, identificação e unidades comparados automaticamente dentro de tolerâncias.
- Relatório de representações convertidas, propriedades omitidas e objetos sem suporte.
- Arquivos de referência e relatórios como regressão.
- Trimble Connect como um dos verificadores visuais, além da validação automática.

### 15.4 Objetos de volumetria [v0.11]
Pedido do Eng. Rodrigo (10/11/2026 15h06): criar sólidos 3D **sem caráter estrutural**, só de volumetria, para o IFC
(e para a compatibilização). Referências enviadas: a aba Modelagem 3D do EAG do TQS e o Editor de objetos paramétricos
do TQS (capturas no projeto, fora do repositório).

**O que são.** Um tipo de objeto próprio do modelo (`ObjetoVolumetria`), separado de pilar, viga e laje: tem nome, ID,
pavimento de referência (o andar do IFC), cota de base, material de aparência, classe IFC e atributos livres. Não entra
na análise, no dimensionamento, nas cargas, nos quantitativos de concreto estrutural nem na consistência estrutural;
não apoia e não é apoiado. Aparece na árvore (grupo Volumetria de cada pavimento), no 3D, no painel Propriedades e,
em planta, como projeção tracejada que se liga e desliga nos Estilos da planta. Passa pelos comandos de domínio
(diferença, desfazer, auditoria e o caminho do MCP, 10.1), como qualquer outro elemento.

**Ferramentas** (na referência do EAG, com nomes do Estructo):
- Sólidos: caixa, cilindro, cone, extrusão de um contorno desenhado ou escolhido na planta, revolução de um perfil e
  extrusão ao longo de um caminho.
- Transformar: mover, copiar, espelhar, girar e escalar, com prévia e as capturas do modelador.
- Operações: união, diferença e interseção entre sólidos de volumetria. Dependem do kernel geométrico (ADR do G03);
  até lá, os sólidos ficam como primitivas e extrusões, sem booleanas.
- Geometria interna (adicionar, mover e remover ponto ou face, unir pontos próximos): depois das booleanas, só se o uso
  pedir.
- Atributos: adicionar e remover atributos (vão para um conjunto de propriedades do IFC).
- Objetos paramétricos: na referência do Editor de objetos paramétricos, um objeto é uma composição de partes com
  parâmetros (seção, extrusão, chanfro), transformação e replicação; fica numa biblioteca do projeto ou do escritório,
  com inserção por ponto na planta.

**IFC.** Cada sólido sai com a geometria exata da primitiva (extrusão ou revolução, não malha) quando o esquema permitir,
no `IfcBuildingStorey` do pavimento, com a classe escolhida e os atributos num `Pset` próprio. Classe padrão
**[proposta]** `IfcBuildingElementProxy`, com escolha por objeto entre as classes não estruturais do perfil IFC do G03
(por exemplo, `IfcFurnishingElement`, `IfcCovering`, `IfcBuildingElementProxy`). Nada sai como `IfcBeam`, `IfcColumn`
ou `IfcSlab`, para não fingir elemento estrutural. A exportação depende do ADR do perfil IFC (G03).

**Aceite.** Criar, transformar, desfazer e salvar cada tipo de sólido com o 3D, a árvore e o painel iguais ao modelo;
o processamento ignora os objetos de volumetria (teste); o IFC abre num visualizador independente com a contagem, a
classe, o andar e os atributos conferidos automaticamente (15.3).

---

# Parte E — Execução

## 16. Gates e roadmap únicos

Esta tabela substitui as fases 0–10 da v0.4 e a tabela de gates da especificação 1.0. A coluna "Fase v0.4" só mostra a correspondência histórica. **Um gate só é concluído com todas as evidências de aceite; concluir um gate autoriza apenas o seu domínio.**

| Gate | Entrega verificável | Evidência de aceite | Fase v0.4 | Versão |
|---|---|---|---|---|
| G00 | Inventário, protocolo TQS e decisões de base | Origens, unidades canônicas (ADR), casos, formato de baseline, hardware de referência, licenças | 0 | R0 |
| G01 | Domínio, revisões, comandos e persistência | IDs, snapshots, diferenças, desfazer, gravação atômica, testes de invalidação | 3 (parte) | R0 |
| G02 | Shell Conceito A e prova de visualização | Seleção/cortes, picking de barras, latência edição→3D, desempenho nos conjuntos 1k/10k/100k, ADR do renderer | 1, 2 | R0 |
| G03 | Geometria de barras e documentação mínima | Ligação viga–pilar, barras reta+arco, corte, cota/etiqueta, tabela, folha, PDF/DXF e IFC; ADR do motor vetorial e do kernel geométrico | 3, 4 | R0 |
| G03A [v0.5] | Colisão de armaduras básica | Cápsulas/toros, BVH, classes C1–C5, CT-20 e CT-22 com oráculo e sem falso positivo | P1 da v0.4 | R1 |
| G04T [v0.5] | Importação documentada do TQS | Geometria de formas (DXF), esforços e reações (listagens textuais) com convenção de sinais testada; usado também como extrator de baseline | — | R1 |
| G04 | Kernel linear de barras espaciais | CT-01 a CT-04 e primeira comparação TQS; ADR do solver | 7 | R3 |
| G05 | Gerador analítico e ações | Conectividade, offsets, pesos e vento auditáveis | 7 | R3 |
| G05A [v0.5] | Modelador de pavimento com 3D simultâneo | Cenário da seção 5.3 sem divergência e dentro das latências | 5 | R2 |
| G06 | Combinações e envoltórias | CT-09/10, casos simultâneos, regras rastreáveis | 7 | R3 |
| G07 | Estratégia IV | CT-C, CT-05/06, transferências e baseline TQS IV | 7 | R3 |
| G08 | Estratégia VI | CT-07/08 e baseline TQS VI | 7 | R4 |
| G09 | Estabilidade e P-Delta | CT-11, efeitos cobertos e convergência | 7 | R4 |
| G10 | Dimensionamento integrado | CT-14, paridade de requisitos, "Por quê?" e memorial por elemento | 6, 8 | R4 |
| G10A [v0.5] | Detalhamento por elemento | Casos da seção 11.4 (vigas, pilares pelas pranchas do escritório, lajes) e CT-21/23 de colisão; no R1 com esforços importados (G04T), no R4 com esforços próprios | 6, 8 | R1/R4 |
| G10L [v0.13] | Lajes: dimensionamento e detalhamento | Faixas e regiões, flexão, cortante, punção e ELS com oráculo; solução de barras e plantas de positivo e negativo nos casos de laje da 11.4 e da 11.6; CT-05, CT-23 e CT-25 (lajes) comparados com o TQS; edição com faixas associadas e reconciliação | 6, 8 | R2/R4 |
| G10B [v0.14] | Blocos sobre estacas: reações, bielas e tirantes, verificações e detalhamento | Exemplos de livro (Blévot, Schiel, bielas e tirantes gerais) com página; consistência entre métodos (R2 = R1, B3 = B1) e convergência; edifícios de teste com blocos do TQS V22 com tolerâncias aprovadas antes; DXF conferido com os do escritório | 6, 8 | R1/R4 |
| G10P [v0.15] | Pilares: 2ª ordem local por vários métodos, pilar-parede, dimensionamento e detalhamento | Oráculos pela hierarquia da D-235 (soluções fechadas, norma à mão, livros consolidados e ensaios publicados, com página); consistência entre métodos (P3 ≈ P4 no domínio do P3) e convergência do método geral; edifícios de teste com pilares do TQS V22 com tolerâncias aprovadas antes; casos de pilar da 11.4 com a referência Eberick | 6, 8 | R1/R4 |
| G11 | Edição inteligente | Reconciliação B/U/N, estados de aprovação, CT-18 | 10 (parte) | R4 |
| G11T [v0.19] | Edifício detalhado importado do TQS | Seção 13.8: fôrmas remontadas pelo LDF ou pelo DXF com conferência, planta de fôrmas do Estructo comparada com a do TQS, posições de armadura iguais às tabelas do TQS nos edifícios de teste do Eng. Rodrigo, emissão conferida; tolerâncias aprovadas antes | — | RT |
| G11A [v0.5] | Pranchas de produção | Planta de formas (13.4), pranchas de armação (13.5), montagem automática, emissão com pacote, métrica de eficiência (13.7) | 10 | R2/R4 |
| G12 | Construção incremental | CT-12, ativação e idade; depois CT-13 | — | R5 |
| G13 | Ampliação física e temporal | Reologia, protensão (FNSvigas inventariado), contato e SSI conforme casos | 9 | R5 |
| G14 | Dinâmica e estudos especiais | Modos, vento dinâmico/sismo e domínios específicos | — | R5 |
| G14V [v0.5] | Visualizador em escala | Edifício real e federação no hardware de referência; comparação com Trimble quando possível | 2, 10 | R4 |
| G15 | Edifícios canônicos e liberação | CT-17, cobertura declarada, catálogo de consistência completo, instalador, pacote reproduzível | 10 | R5 |

Dependências: G00 e G01 antes de tudo. [v0.19] G11T depende da Fase P, do detalhamento padrão de cada tipo de elemento e da parte de emissão do G11A; não depende da análise (G04 a G10). G02 e G03 comprovam experiência e associação documental em paralelo com a definição dos contratos. G03A depende de G03. [v0.13] G10L depende da Fase P (núcleo 2D, ferro inteligente, faixas e DXF), do G05A (lajes, vigas e apoios do pavimento) e, para os esforços, do G04T (importados, R2) ou do G07 (próprios, R4). G04T depende de G01 e reaproveita o CalcPunc/Nokkentved. G05A depende de G02 e G03. G04–G09 constroem a análise própria; o modelo analítico é especificado desde G01 mesmo que o solver venha depois. Dimensionadores legados podem ser adaptados e testados isoladamente antes de G10, mas só recebem esforços globais próprios depois dos gates de análise correspondentes; no R1 recebem esforços importados, identificados como tal. A sequência construtiva elástica precede reologia e não linearidade. Shells têm gate próprio. Auditoria, IFC e desempenho continuam em todos os gates.

Não há prazo fechado. Estimar esforço depois do G00 e do G02, com capacidade de desenvolvimento definida (pergunta P2), registrando risco e paralelismo possível. O primeiro marco não equivale à cobertura dos programas de referência.

## 17. Primeiro marco funcional (R0)

**Uma ligação viga–pilar armada, no shell Conceito A, editável em 2D/3D, com prancha mínima e exportável em IFC.**

1. Criar projeto, edifício e pavimento.
2. Inserir pilares e uma viga.
3. Definir concreto, seção, classe de agressividade e cobrimento.
4. Inserir barras longitudinais e estribos por parâmetros.
5. Editar uma dobra e ver a mudança no 3D, no corte, na forma da barra e no comprimento.
6. Selecionar, ocultar, isolar e cortar a ligação; selecionar uma barra fina entre várias.
7. [v0.5] Provocar uma colisão (mover uma barra) e vê-la na lista, no 3D e no corte.
8. Desfazer/refazer.
9. [v0.5] Gerar uma folha com o corte, a elevação, a tabela de aço e o carimbo; exportar PDF e DXF.
10. Salvar e reabrir com identificadores e geometria preservados.
11. Exportar IFC, validar e comparar em visualizador independente.
12. Repetir a navegação no modelo de ensaio com muitas ocorrências.

Aceite: nenhuma divergência geométrica conhecida entre representações; erros de entrada explicados; resultados de cálculo indisponíveis identificados como tal; desempenho medido, com limitações registradas. O protótipo visual não é apresentado como análise validada; o kernel numérico não é ligado a desenhos sem rastreabilidade.

## 18. Backlog priorizado

### P0 — R0
- Inventário de motores, cópias, unidades, testes e dados de referência; ADR de unidades canônicas; hardware de referência.
- Catálogo TQS e manifestos de baseline; mapa de critérios e parâmetros de calibração.
- Tokens, ícones e componentes do Conceito A.
- Contratos de domínio, IDs, snapshots, comandos, diferenças, seleção e persistência.
- Ensaio comparativo do visualizador (incluindo picking por GPU e latência edição→3D).
- Barra por segmentos e arcos, distribuição de estribos, dois diâmetros por bitola.
- Cortes, comprimento, cena documental mínima, folha, PDF/DXF.
- IFC mínimo verificado em ferramenta independente.

### P1 — R1 e R2
- Colisão básica (G03A).
- Importação documentada do TQS (G04T), generalizando o CalcPunc e o Nokkentved.
- Integração do motor de vigas (FNSvigas) e do detalhamento de pilares (pranchas do escritório, D-231).
- Catálogo de consistência e critérios como objeto, com "Por quê?" e memorial por elemento.
- Modelador de pavimento com 3D simultâneo, capturas e replicação.
- Planta de formas e pranchas de armação; montagem automática de folhas.
- [v0.13] Lajes maciças: faixas, dimensionamento e detalhamento com esforços importados do TQS (11.6, G10L, D-130).
- Federação IFC, medições e vistas salvas.
- [v0.19] Importação de edifício detalhado do TQS (13.8, G11T, ROADMAP fase T), depois da edição e da emissão.
- [futuro, 24/11/2026] Caminho inverso: exportar para o TQS um edifício montado no Estructo (no mínimo pavimentos e
  elementos lançados no Modelador Estrutural do TQS), pela ponte Python com o TQS do Eng. Rodrigo (ROADMAP T.11).
  Pausado por ele em 24/11/2026; nada implementado. Ao retomar: estudo de viabilidade com o código da ponte; gravar na
  pasta do TQS só com liberação explícita dele.
- [v0.10] Servidor MCP de leitura e modelagem (10.1), depois do G05A e do ADR.
- [v0.11] Objetos de volumetria (15.4): sólidos, transformações e objetos paramétricos; booleanas depois do kernel
  geométrico e IFC depois do perfil IFC (G03).

### P1 — R3 e R4
- Solver linear com diagnóstico; gerador analítico; vento, combinações e envoltórias.
- IV e VI com relatórios de paridade; gama-z e P-Delta com métodos separados.
- Dimensionamento integrado, editor de barras e reconciliação.
- [v0.13] Lajes com esforços próprios; lisas, nervuradas e treliçadas (11.6, G10L).
- Visualizador em escala.

### P2 — R5
- Incremental, reologia e protensão; dinâmica, SSI e capacidades especiais.
- Conversão assistida de referências IFC em objetos nativos.
- Revisões avançadas e otimização de grandes projetos; instalador e licenciamento.

## 19. Validação contra o TQS

### 19.1 Referência absoluta como protocolo reproduzível
O TQS é o **baseline principal de aceitação de análise e dimensionamento**, não uma comparação opcional no fim. Cada capacidade é construída com casos TQS desde o início, sem declarar paridade antes da execução e revisão. Soluções analíticas e testes independentes localizam erros de formulação e integração, mas não substituem o aceite comparativo.

Cada baseline registra versão/revisão do TQS, módulos usados, edição normativa, critérios, materiais, seções, vínculos, offsets, rigidezes, discretização, ações, combinações, etapas e opções do solver. A execução é feita no ambiente licenciado do usuário. Resultados vêm de exportações documentadas, relatórios ou transcrição conferida, nunca de decifrar arquivos proprietários; capturas apoiam inspeção mas não são fonte de milhares de valores. Fontes e extrações têm revisão, hash e conferência. [v0.5] O extrator reaproveita os leitores existentes (GREANA01.LST, esforços exportados, DXF de formas) e é testado ele mesmo, com listagens reais anonimizadas.

| Nível | O que precisa ser equivalente antes de comparar | Evidência |
|---|---|---|
| VAL-00 Configuração | Versão, modelo IV/VI, critérios, domínio | Manifesto e checklist |
| VAL-01 Geometria | Eixos, cotas, seções, offsets, vínculos, discretização | Mapas físico–analítico e diferenças |
| VAL-02 Ações | Pesos, resultantes, padrões, vento, combinações | Balanços por corpo/pavimento |
| VAL-03 Solver | Rigidez, casos/combinações, etapas | Reações, deslocamentos, esforços, convergência |
| VAL-04 Estabilidade | Método, cargas, rigidez, efeitos incorporados | Indicadores e respostas de segunda ordem |
| VAL-05 Dimensionamento | Estados simultâneos, seções, regras, efeitos locais | Aço requerido e verificações governantes |
| VAL-06 Detalhamento | Convenção de barras, emendas, dobras, marcação | Armadura adotada, comprimentos, listas |
| VAL-07 Documentação | Escalas e convenções do perfil de desenho | Geometria, referências, cotas, emissão |

Modelos não compatibilizados são classificados como comparação de idealizações, não aprovação ou reprovação do solver. Parâmetro TQS indisponível fica registrado como limitação e mantém o gate pendente quando afetar a conclusão.

### 19.1A Duas edições da NBR 6118 [v0.5]
As versões do TQS disponíveis (V22, V23 e V25) implementam a NBR 6118:2014. O Estructo adota a NBR 6118:2023 com a emenda de 2026 como padrão (decisão de 05/11/2026, edição corrigida na v0.7). Comparar diretamente misturaria diferença de norma com erro de cálculo. Por isso:

- **As regras normativas são versionadas por edição** (já previsto em ENT-06). O Estructo terá um **perfil NBR 6118:2014** usado só para validação contra o TQS, e o perfil **NBR 6118:2026** como padrão dos projetos.
- O perfil 2014 implementa **apenas os dispositivos que mudaram** entre as edições e que afetam grandezas comparadas: rigidez e redutores, estabilidade, dimensionamento e detalhamento. O resto é comum aos dois perfis.
- **A paridade com o TQS é provada no perfil 2014.** Os casos CT e CT-C rodam nesse perfil e seguem as tolerâncias da 19.2.
- **O perfil 2026 é validado por oráculos independentes:** cálculo manual documentado, exemplos resolvidos e comentários da norma. Para cada dispositivo alterado há um caso "delta 2014→2026" que roda o mesmo modelo nos dois perfis e explica a diferença item a item.
- A análise estrutural pura (VAL-01 a VAL-03: geometria, ações e solver) é em grande parte independente da edição, e a comparação vale para os dois perfis. O G00 levanta a lista de dispositivos alterados entre 2014 e 2026, com o item de cada edição, e ela fica em `docs/normas/delta-6118-2014-2026.md`, sem reproduzir o texto da norma.
- Projetos novos usam o perfil 2026. O perfil 2014 fica disponível para o usuário só como "modo de validação", identificado como tal na memória e nas pranchas.

### 19.2 Tolerâncias e divergências
O comparador normaliza unidades, eixos, sinais, orientação, estações e localização eixo/face. Malhas diferentes são comparadas por regiões e estações físicas compatíveis. Picos junto a singularidades exigem regra de extração e estudo de malha.

Métrica geral **|E − T| ≤ atol + rtol × escala**, com escala e tolerâncias por grandeza, caso e domínio; deslocamentos, forças, momentos, frequências, indicadores, áreas de aço e comprimentos não compartilham tolerância. [v0.5] Proposta de partida, **a aprovar pelo Eng. Rodrigo antes do primeiro caso** e sem valor de aceite até lá: definir atol e rtol para reações globais e somatórios (as mais rígidas), deslocamentos, esforços em barras, esforços em lajes por faixa, indicadores de estabilidade, área de aço requerida e comprimentos de barra, nesta ordem de exigência.

O relatório mostra diferença absoluta e relativa, valores Estructo/TQS, posição, combinação/etapa, critério e origem; vetores concomitantes preservados; armadura requerida comparada separada da adotada. Divergências classificadas em entrada, transformação, geração, carga, solver, extração, dimensionamento, detalhamento, versão/regras ou referência incompleta, cada uma com caso mínimo, diagnóstico, responsável e estado. Diferença acima do aceite bloqueia o gate até correção ou justificativa revisada e aceita pelo usuário. Mudar tolerância depois de ver a falha exige justificativa registrada e não apaga o histórico.

Baselines são imutáveis (entrada e saídas TQS, configuração, extração, entrada Estructo, build, resultado, relatório). Nova versão do TQS cria nova família de baseline, comparada com a anterior.

### 19.3 Bateria de casos
| Caso | Escopo | Comparações |
|---|---|---|
| CT-01 | Barra axial, flexão em dois planos e torção | Rigidez, deslocamentos, recuperação |
| CT-02 | Elemento girado, offsets, carga excêntrica | Invariância, equilíbrio, eixo/face |
| CT-03 | Pórtico plano e espacial pequeno | Reações, esforços simultâneos, deformada |
| CT-04 | Diafragma, liberações, apoio elástico | Restrições, mecanismos, forças de vínculo |
| CT-05 | Laje regular, abertura, apoios flexíveis | Malha, resultantes, convergência |
| CT-06 | Edifício regular Modelo IV | Transferência grelha–pórtico sem dupla carga |
| CT-07 | Mesmo edifício Modelo VI | Contribuição das lajes, resposta vertical/lateral |
| CT-08 | Transição, desnível, pilar nascendo | Caminho de carga, recuperação local |
| CT-09 | Vento ortogonal/oblíquo e torção | Resultantes por altura e combinação |
| CT-10 | Cargas alternadas, casos enumeráveis | Cobertura, exclusões, concomitância |
| CT-11 | Gama-z e pórtico com P-Delta | Aplicabilidade, segunda ordem, convergência |
| CT-12 | Sequência de dois/três pavimentos | Ativação, idade, histórico |
| CT-13 | Fluência, retração, escoramento | Deformações e incrementos no tempo |
| CT-14 | Pilares e vigas com estados governantes distintos | Aço requerido, local/global, verificações |
| CT-15 | Fundação com molas/contato e recalque | Compatibilidade e balanço |
| CT-16 | Protensão, modos, vento dinâmico | Casos próprios por capacidade |
| CT-17 | Edifício-exemplo padrão do TQS (decisão de 05/11/2026); modelo e saídas ficam no repositório privado | Pipeline completo e ocorrências |
| CT-17b [v0.5, proposta] | Um edifício real do escritório, anonimizado, depois do CT-17 | Situações que o exemplo do TQS não cobre: transições, desníveis e congestionamento real de armaduras |
| CT-18 | Edição e emissão após alteração | Invalidação, reconciliação, revisão |
| CT-19 [v0.5] | Pavimento tipo replicado e editado | Sincronia planta/3D/árvore, latência |
| CT-20 a CT-23 [v0.5] | Colisões (seção 12.6) | Detecção com oráculo, sem falso positivo |
| CT-24 [v0.5] | Planta de formas e prancha de armação de pavimento real | Cotas, etiquetas, sem sobreposição, tabela de aço confere com o modelo |
| CT-25 [v0.13] | Lajes de um pavimento: maciças contínuas, balanço, borda livre, furo, rebaixo e espessuras diferentes; depois lisa com punção, nervurada e treliçada | Momentos por faixa, As por faixa, posições, comprimentos e massa por bitola contra o TQS |

Além disso: testes analíticos, patch tests de superfícies, equilíbrio e invariância, para não atribuir ao programa de referência um erro de unidades ou transformação. Casos de falha obrigatórios: mecanismo, não convergência, referência órfã, combinação excluída, operação cancelada.

### 19.4 Casos calibradores CT-C [v0.5]
Antes de comparar edifícios (CT-06 em diante), modelos mínimos no TQS que isolam **um parâmetro de calibração por vez** (seção 6.1): viga–pilar com e sem flexibilização da ligação; pilar com MULAXI padrão e 1,0; grelha com divisor de torção variado; laje apoiada em pilar com as opções de apoio; redutores ELU/ELS. Cada CT-C documenta o efeito do parâmetro no TQS e a reprodução no Estructo. Sem isso, diferenças em edifícios ficam indistinguíveis entre erro e idealização.

### 19.5 Validação independente do TQS [v0.20, aprovado em 26/11/2026]
Pedido do Eng. Rodrigo (26/11/2026): o programa não pode ficar "viciado" nos critérios e hipóteses do TQS. A comparação com o TQS prova a concordância com aqueles critérios, não a regra geral. O TQS continua sendo o baseline de aceite (19.1), mas nenhuma verificação do Estructo fica com um oráculo só. O plano completo está em `docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md` e propõe:

- **Princípios:** cada verificação validada concorda com pelo menos duas naturezas de oráculo (norma à mão, matemática exata, bibliografia/ensaio, programa independente, propriedade, projeto executado), uma delas norma, solução fechada ou bibliografia; regra que só se justifica pelo TQS vira critério configurável, não regra do motor; oráculo commitado antes de rodar o código; motor portado de app da família e fontes ligadas ao TQS (Kimura, manuais) não contam como independentes.
- **Camadas C1 a C10:** norma com testes de fronteira; soluções analíticas; exemplos publicados com classes de fonte A/B/C/P (as notas de aula do Bastos, hoje oráculo em cerca de 15 testes, passam a classe C e ganham fonte A ao lado); outros programas (FTOOL, OpenSees, CAST, GEO5, SAP2000 se houver); varredura pairwise dos critérios de modelagem e dimensionamento, com 3-wise nos grupos que interagem e o mesmo conjunto rodado no TQS; testes de propriedade (Hypothesis) e relações metamórficas; testes de mutação; verificação formal seletiva em Lean 4 (piloto de 5 a 10 lemas); rastreabilidade de cada resultado ao item e ao critério; edifícios reais executados, olhando as divergências.
- **Matriz de casos por elemento** (análise, vigas, pilares, lajes e punção, sapatas, blocos e estacas, muros), invariantes por elemento, níveis de maturidade N0 a N4 e o gate **G-VI**: elemento só entra em versão para projeto com tudo em N3 e o ELU em N4.
- Maior lacuna levantada em 26/11: pilares sem exemplo de livro de flexo-compressão normal e oblíqua.
- Fase VI do ROADMAP; o item VI.0 é ponto de validação do Eng. Rodrigo.

## 20. Riscos e decisões pendentes

### 20.1 Riscos
| Risco | Tratamento / próxima evidência |
|---|---|
| R1 Escopo amplo demais para a capacidade de desenvolvimento | Versões R0–R5 com valor próprio; estimar após G00/G02 |
| R2 Calibrações internas do TQS não publicadas | Casos CT-C; mapa de parâmetros; comparação de idealizações declarada |
| R3 Motor de desenho 2D subestimado | Gate G03 com ADR por protótipo; G11A com métrica |
| R4 Colisão tratada como subproduto | Gate G03A e casos CT-20 a CT-23 |
| R5 Gargalos de Python em solver, colisão e render | Fronteiras compiláveis declaradas na seção 10; contratos com arrays |
| R6 Licenças de terceiros, DWG e EULA do TQS (inclusive a licença estudante V23) | Registro de licença por dependência; baselines TQS e projetos reais em repositório privado; revisão antes de publicar comparações |
| R11 Manter duas edições da NBR 6118 | Perfil 2014 restrito aos dispositivos alterados e usado só em validação; lista delta no G00 |
| R10 Código aberto expondo segredos dos apps da família | Abrir os motores foi autorizado (P12). Antes de copiar cada módulo, varrer o código atrás de chaves, URLs privadas, dados de clientes e do controle de acesso do site |
| R7 Deriva documental | Este documento único; decisões em registro D-xx/ADR; histórico curto |
| R8 Agentes alterando oráculos ou acumulando dívida sem revisão | Regras invioláveis e pontos de validação da seção 2.1; revisão por lote; integração contínua |
| R12 [v0.13] Detalhamento de lajes subestimado (sem motor na família, muitas situações e centenas de posições por planta) | Frente própria com gate G10L (11.6); peças comuns na Fase P; solução de barras quebrada por situação; casos CT-25 contra o TQS |
| R13 [v0.19] Ferro do DXF do TQS é só linha e texto: a associação chamada ↔ barra é heurística | Conferência obrigatória contra a tabela de ferros e o resumo do próprio desenho; posição sem conferência não vira ferro; reserva como desenho, marcada |
| R14 [v0.19] DXF diferente por versão do TQS, critério de desenho e `LAYERST.DAT` (camadas renomeadas, textos e blocos explodidos, escalas) | Perfis de leitura por versão e por arquivo de camadas; testes com DXFs sintéticos de cada perfil; casos reais em `privado/` |
| R15 [v0.19] Armadura importada desligada da geometria: fôrma editada depois deixa a armadura errada | Trava de cálculo e estado «desatualizado» ao mudar a fôrma; confirmação antes de emitir; nunca recálculo automático |
| R16 [v0.19] Responsabilidade técnica: prancha emitida pelo Estructo com armadura que ele não verificou | Origem «importado do TQS» no elemento, na tabela, na prancha e no memorial; sem selo de verificação do Estructo |
| R9 Execução manual dos casos no TQS como gargalo | Casos preparados em lotes pelos agentes; extratores automáticos das listagens |
| Fluidez com muitas armaduras | Benchmark do visualizador e estratégias |
| Diferenças entre versões dos motores | Inventário e casos de referência |
| Unidades e convenções incompatíveis | ADR no G00, contratos e testes dos adaptadores |
| Realismo consumindo memória | Instanciamento e LOD medidos |
| IFC diferente em cada destinatário | Matriz de compatibilidade com arquivos pequenos |
| Edição de malha perdendo significado | Geometria paramétrica como fonte de verdade |
| Explosão combinatória | Redução testada contra enumeração completa |
| Singularidades locais | Regra de extração e estudo de malha |
| Falso sucesso de convergência | Critérios dimensionais, bloqueio do dimensionamento |
| Perda de edição manual | Reconciliação B/U/N |
| Emissão de revisões misturadas | Pacote de emissão com hashes |

### 20.2 Decisões de produto pendentes
| ID | Decisão | Recomendação |
|---|---|---|
| D-01 | Começar como complemento do TQS ou substituí-lo desde o início | **Decidido em 05/11/2026: complemento primeiro (R1); análise própria a partir do R3** |
| D-02 | Público | **Revisto em 22/11/2026: uso interno do escritório**, mantidas as regras de licença de dependências para não fechar a porta a uma venda (antes: uso comercial, 07/11/2026; uso próprio e depois código aberto, 05/11/2026) |
| D-07 | Licença | **Revisto em 07/11/2026: proprietária, uso comercial** (arquivo `LICENSE`); a GPL-3.0 de 05/11/2026 foi abandonada, e com ela o LibreDWG |
| D-03 | Resolução de colisão automática ou assistida | **Decidido em 05/11/2026: assistida, com menu de avisos e proposta automática por situação (12.4)** |
| D-04 | Formatos de saída | **Decidido em 05/11/2026: DWG, DXF, PDF e IFC obrigatórios**; biblioteca DWG por ADR no G03. **Revisto em 14/11/2026 (Eng. Rodrigo, ADR-0013): exportação só em DXF e PDF; sem DWG** |
| D-05 | Plataforma | **Decidido em 05/11/2026: só Windows** (o hardware de referência é Windows 11) |
| D-08 [v0.10] | Controle por IA via MCP | **Decidido em 10/11/2026: o Estructo nasce preparado (10.1); princípios já; servidor MCP de leitura e modelagem depois do G05A, por ADR; documentação depois do G11A; processamento depois do G04** |
| D-10 [v0.19] | Importar edifício detalhado do TQS (fôrmas e armaduras) antes da análise própria | **Decidido em 16/11/2026 (Eng. Rodrigo): sim, depois da edição, do detalhamento e da emissão; fôrmas remontadas e detalhadas pelo Estructo; armaduras como ferros do Estructo, com reserva como desenho (13.8, G11T, fase T)** |
| D-09 [v0.11] | Classe IFC padrão dos objetos de volumetria (15.4) | **[proposta]** `IfcBuildingElementProxy`, com escolha por objeto entre as classes não estruturais; nunca classe estrutural |
| D-06 | Versão do TQS usada como baseline | **Decisão do Eng. Rodrigo em 13/11/2026: a referência oficial de paridade passa a ser o TQS V26.8.42** (os casos CT-D1 e CT-D3 já foram rodados nela); as baselines V22 que existem ficam como família anterior. Antes: **Decidido em 05/11/2026: V22 plena é o baseline principal de aceite; V23 estudante é usada só como validação complementar** (conferência cruzada e diferenças entre versões), nunca como única evidência de um gate. **Em revisão (P13):** se a V25 for de uso contínuo e implementar a edição de norma adotada, ela passa a ser a candidata natural a baseline principal, porque o Python permite automatizar a extração dos resultados |

### 20.3 Decisões de arquitetura pendentes (ADR)
Unidades canônicas (G00, aprovada), toolkit de interface (G00, aprovada), [v0.6] acesso às ferramentas (ADR-0003, G00, aprovada), formato de projeto (G01), renderer (G02), motor vetorial 2D e kernel geométrico (G03), perfil IFC (G03), backend de solver (G04), caminho Trimble (recomendado: só verificador externo).

## 21. Perguntas abertas ao Eng. Rodrigo [v0.5]
- ~~P1. Substituir ou complementar o TQS no início (D-01)?~~ Respondida em 05/11/2026: complementar primeiro.
- ~~P2. Quem desenvolve?~~ Respondida: agentes de IA trabalhando continuamente, com o Eng. Rodrigo validando e coordenando (2.1).
- ~~P3. Para quem é o Estructo?~~ Respondida: uso próprio no início, depois código aberto (D-02).
- ~~P12. Motores dos apps pagos~~ Respondida em 05/11/2026: **sim, tudo aberto**. Os motores entram no Estructo sob GPL-3.0, pelo processo de adaptação da seção 9.
- P4. ~~Versão do TQS e Python~~ Respondida: V22 plena e V23 estudante, **nenhuma com integração Python**; há acesso a uma **V25 com Python**. ~~Módulos da V22 e CT-17~~ Respondida em 05/11/2026: a V22 tem Modelo VI, vento dinâmico, efeito incremental e protensão. O CT-17 será o **edifício-exemplo padrão fornecido pelo próprio TQS**.
- P13. Que tipo de acesso é o da V25 (licença plena e de uso contínuo, ou eventual)? ~~Edição da NBR 6118 por versão~~ Respondida em 05/11/2026: as três versões do TQS usam a **NBR 6118:2014**; o Estructo segue a **NBR 6118:2026** (ver 19.5).
- ~~P5. Hardware~~ Respondida (14.4). Falta só a resolução do monitor usado nos ensaios.
- ~~P6. DWG e padrão de camadas~~ Respondida: DWG, DXF, PDF e IFC; camadas e penas seguem o padrão do TQS, com a conversão do `LAYERST.DAT` do escritório na exportação (13.5).
- ~~P7. Escopo da primeira versão útil~~ Respondida em 05/11/2026: **vigas, pilares e lajes maciças**. Nervuradas, treliçadas, protendidas e paredes de concreto serão encaixadas depois, em refinamentos do roadmap.
- ~~P8. Plataforma~~ Respondida em 05/11/2026: só Windows.
- ~~P9. Colisão~~ Respondida: assistida, com proposta automática por situação (12.4).
- ~~P10. Repositório~~ Aprovado em 05/11/2026: repositório GitHub `estructo` para código e planejamento.
- ~~P11. Licença V23~~ Resolvida por D-06: a V23 não é baseline de aceite, só validação complementar.

## 22. Normas e referências

### 22.1 Normas (edições a confirmar no texto e fixar por projeto)
NBR 6118:2023 com a emenda de 2026 (concreto); NBR 6120 (ações); NBR 6123:2023 (vento, decidido em 08/11/2026); NBR 8681 (ações e segurança); NBR 6122:2022 (fundações); NBR 15200 (incêndio) [v0.5]; NBR 15421 (sismo) [v0.5]; NBR 7480 (aço para armaduras: bitolas, massas) [v0.5]; NBR 7191 (desenho de armaduras) [v0.5]; NBR 14931 (execução) [v0.5]; NBR 10068 e NBR 8403 (folhas e linhas) [v0.5]; NBR 11682 (contenções, para integração do MuroCalc).

### 22.2 TQS
- [Fluxograma do sistema](https://docs.tqs.com.br/Docs/Details?id=1380207916&language=pt-BR)
- [Modelos de cálculo](https://docs.tqs.com.br/Docs/Details?id=922905205&language=pt-BR)
- [Análise estrutural](https://docs.tqs.com.br/Docs/Details?id=707101606&language=pt-BR)
- [Transferência de esforços](https://docs.tqs.com.br/Docs/Details?id=3156&language=pt-BR)
- [Vento e edições](https://docs.tqs.com.br/Docs/Details?id=1875344659&language=pt-BR)
- [Estabilidade e segunda ordem](https://docs.tqs.com.br/Docs/Details?id=3155&language=pt-BR)
- [Efeito incremental](https://docs.tqs.com.br/Docs/Details?id=3154&language=pt-BR)
- [Envoltórias](https://docs.tqs.com.br/Docs/Details?id=3740&language=pt-BR)
- [Vento com resposta dinâmica](https://docs.tqs.com.br/Docs/Details?id=2043718140&language=pt-BR)
- [Ferro Inteligente](https://docs.tqs.com.br/Docs/Details?id=1919957188&language=pt-BR)
- [Comprimento das dobras](https://docs.tqs.com.br/Docs/Details?id=1732685434&language=es-AR)
- [AGC](https://docs.tqs.com.br/Docs/Details?id=3748&language=pt-br)
- [Editor Rápido](https://docs.tqs.com.br/Docs/Details?id=3763)

### 22.3 Revit
- [Modelo e anotações](https://help.autodesk.com/cloudhelp/2022/ENU/Revit-GetStarted/files/GUID-467CAA75-D380-48AB-B00F-0C47F21E15E7.htm)
- [View Range](https://help.autodesk.com/cloudhelp/2021/ENU/Revit-DocumentPresent/files/GUID-58711292-AB78-4C8F-BAA1-0855DDB518BF.htm)
- [Aplicar template](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-Customize/files/GUID-DA062846-32C9-4FFF-9BC1-BBB548868ACA.htm)
- [Dimensions](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-DocumentPresent/files/GUID-A7C5D9BD-BA91-4D94-9073-7C1C158A3910.htm)
- [Modificar vista na prancha](https://help.autodesk.com/cloudhelp/2020/ENU/Revit-DocumentPresent/files/GUID-845EF7F7-C374-40F3-A02D-072338F8819B.htm)

### 22.4 Trimble Connect
- [Navegação e câmera](https://help.trimble.com/doc/trimble-connect/trimble-connect/connect-for-windows/working-in-3d/navigation-and-camera-controls)
- [Vistas, perspectiva e ortogonal](https://help.trimble.com/doc/trimble-connect/trimble-connect/connect-for-browsers-3d-viewer/work-in-3d/adjust-the-3d-model-view)
- [Extensão do visualizador e Workspace API](https://help.trimble.com/doc/trimble-connect/trimble-connect/connect-for-browsers-3d-viewer/getting-started-in-the-3d-viewer/extend-the-3d-viewer)
- [Incorporação de componentes](https://developer.trimble.com/docs/connect/guides/embed)
- [Licenciamento](https://help.trimble.com/doc/trimble-connect/trimble-connect/welcome-to-trimble-connect/connect-licensing)

### 22.5 Formulação, IFC e bibliotecas
- [OpenSees — PDelta](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/geomTransf/PDelta.html), [rigidDiaphragm](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html), [Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html), [NormUnbalance](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormUnbalance.html) — referência de formulação, não dependência.
- [buildingSMART — IfcReinforcingBar](https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/lexical/IfcReinforcingBar.htm)
- [IfcOpenShell — validação](https://docs.ifcopenshell.org/autoapi/ifcopenshell/validate/index.html)
- [Qt — QUndoStack](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QUndoStack.html), [QSaveFile](https://doc.qt.io/qt-6/qsavefile.html)
- [ABNT Catálogo](https://abntcatalogo.com.br/default.aspx)

Fontes consultadas em 04/11/2026; regras e limites normativos dependem dos textos aplicáveis e da configuração versionada dos casos.

## 23. Histórico e manutenção
| Versão | Data | Alteração |
|---|---|---|
| 0.1 | 04/11/2026 | Direção inicial discutida no chat |
| 0.2 | 04/11/2026 | Planejamento salvo; Conceito A consolidado; armaduras/IFC antecipados; Trimble como referência do visualizador |
| 0.3 | 04/11/2026 | Referência Eberick no detalhamento de pilares |
| 0.4 | 04/11/2026 | TQS como referência absoluta e baseline; IV/VI; especificação aprofundada 1.0 em arquivo próprio; Revit para pranchas e TQS para armaduras |
| 0.5 | 05/11/2026 | Planejamento e especificação fundidos num documento único; fases e gates unificados; objetivos finais com métricas e gates (1.2); estratégia de versões R0–R5 (proposta); lançamento com 3D simultâneo (5, G05A); robustez e critérios transparentes (7); colisão de armaduras (12, G03A); planta de formas e pranchas de armação (13.4–13.7, G11A); importação TQS (G04T); casos CT-C e CT-19 a CT-24; D-01 decidida (complementar o TQS primeiro); D-02, D-03, D-04 e D-06 decididas; código aberto e regras do repositório público; D-07 e P12; repositório `estructo` aprovado; modo de desenvolvimento com agentes (2.1); hardware de referência; D-06 e P10–P11; inventário corrigido (protensão do FNSvigas, integração TQS do CalcPunc/Nokkentved, pilha Streamlit); licenças; normas complementares; perguntas abertas |
| 0.6 | 05/11/2026 | Inventário de menus, ferramentas, critérios e processamento do TQS V22 e proposta de acesso às ferramentas (fluxo + contexto + busca; SCIA, TQS e Revit) em `docs/interface/ACESSO-FERRAMENTAS.md` e ADR-0003; seções 3.2, 3.3 e 20.3 |
| 0.7 | 05/11/2026 | Edição da NBR 6118: 2023 com a emenda de 2026 (não há edição 2026); inventário da instalação do TQS V22 (`docs/inventario/TQSW.md`): perfis de norma, árvore de critérios, unidades, desenho, casos e combinações, edifícios de exemplo; biblioteca de cargas NBR 6120 no formato do TQS (4.4, `docs/cargas/TABELA-CARGAS.md`); padrão de desenho de armação a partir dos DXFs de exemplo do TQS em `docs/desenho/PADRAO-DESENHO-ARMACAO.md` (seção 13.5); dois sistemas de numeração de camadas (elemento × prancha); pilar continua com a referência Eberick |
| 0.8 | 07/11/2026 | Pedidos do Eng. Rodrigo sobre modelador, vistas, documentação e emissão (`docs/interface/PEDIDOS-07-11-2026.md`): dados de pilar e viga no inspector, abas de lançamento, plano de cobertura e catálogo de reservatórios (4.4), janelas divididas (5.1), memorial editável (7.4), anotações e compatibilização (7.5), regras de processamento global e por pavimento (8.3), fluxo de emissão com lista, revisões e distribuição automática (13.6), 3D em janela própria (14.1), sobreposição BIM (15.2), etapas Geotecnia e Protensão (3.4), menu Ferramentas e tema escuro (3.2); ROADMAP D.2I a D.2P e fase G |
| 0.9 | 09/11/2026 | Meta de equivalência ao TQS Pleno em limitações e recursos (1.3), com a tabela de comparação em `docs/validacao/EQUIVALENCIA-TQS-PLENO.md`; princípios de engenharia passam a 1.4 |
| 0.10 | 10/11/2026 | Preparo para controle por IA via MCP (10.1, D-08, backlog P1): um caminho só pelos comandos, domínio sem interface, comandos descritos, mesmo crivo de consistência, rastro no desfazer e na auditoria, níveis de permissão, servidor local |
| 0.11 | 10/11/2026 | Objetos de volumetria, sólidos 3D sem caráter estrutural para o IFC e a compatibilização (15.4, D-09 em proposta, backlog P1, ROADMAP fase N), na referência da Modelagem 3D do EAG e do Editor de objetos paramétricos do TQS |
| 0.12 | 12/11/2026 | Editor gráfico e de armaduras (11.5, ADR-0007 proposto, ROADMAP fase P) |
| 0.13 | 12/11/2026 | Dimensionamento e detalhamento de lajes como frente própria (11.6, gate G10L, CT-25, risco R12, ROADMAP fase L, D-130 a D-133) |
| 0.14 | 12/11/2026 | Blocos sobre estacas como frente própria (11.7, gate G10B, ADR-0010 proposto, ROADMAP fase Q, D-200 a D-211) |
| 0.15 | 12/11/2026 | Motor de pilares como frente própria (11.8, gate G10P, ADR-0011 proposto, ROADMAP fase U, D-220 a D-234) |
| 0.16 | 13/11/2026 | Fluxo de edição de armaduras e emissão pedido por Rodrigo (13.6, DOC-15 a DOC-23, ROADMAP P.7g e P.7i a P.7l) |
| 0.17 | 13/11/2026 | Regra geral: tudo o que é configurável é critério, em categorias e grupos (7.2, ROADMAP P.8) |
| 0.18 | 13/11/2026 | Memorial único: resumo por elemento como padrão e detalhado por seleção, juntando os memoriais dos apps (7.4, ROADMAP P.9) |
| 0.19 | 16/11/2026 | Importação de edifício detalhado do TQS: entrega RT (2), seção 13.8, gate G11T, backlog, riscos R13 a R16, decisão D-10, ROADMAP fase T; título automático e cotagem automática (entre eixos de pilares e acumulada) das plantas de fôrmas e de locação (13.4, ROADMAP G.16 e G.17) |
| 0.20 | 26/11/2026 | Validação independente do TQS (19.5, `docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md`, ROADMAP fase VI, gate G-VI proposto): camadas C1 a C10, classes de fonte, pairwise de critérios, propriedades invariantes, mutação e piloto em Lean 4 |
| 0.21 | 05/12/2026 | Acréscimo de 05/12: automatizações das plantas de fôrmas (13.4): cotagem automática reforçada (ROADMAP G.17a a G.17c) e títulos de fôrma replicados em todos os pavimentos, apagáveis um a um (ROADMAP G.18) |
| 0.22 | 24/12/2026 | Edifício pré-moldado como frente própria, fora da meta de equivalência (1.3, `docs/analise/PRE-MOLDADO-ESCOPO.md`, ROADMAP fase PRE) |

Atualizar este arquivo quando houver decisão de produto, resultado de benchmark, conclusão de gate ou mudança de escopo. Registrar realizado e planejado separadamente; decisões detalhadas vão para o registro D-xx/ADR, não para este texto.
