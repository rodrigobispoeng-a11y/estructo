# Estructo integra análise e produção estrutural

**Especificação de implementação • versão 1.0 • 04/11/2026**

O **TQS será a referência absoluta de fluxo, análise e dimensionamento do Estructo e a base principal de sua validação comparativa**, conforme decisão do usuário. Isso define a ordem de trabalho, as capacidades a alcançar e a evidência necessária para aceitar cada entrega. O Estructo terá identidade própria pelo Conceito A, lançamento por pavimento com planta e 3D simultâneos, geometria realista de armaduras e IFC. A mecânica do Revit orientará vistas, anotações e pranchas associativas dentro do fluxo estrutural do TQS; a referência Eberick continuará orientando a composição dos desenhos de pilares, e Trimble Connect orientará a experiência do visualizador. A arquitetura proposta mantém um modelo físico comum e gera idealizações analíticas, resultados, barras e documentos com identidade e revisão rastreáveis. O objetivo não é apenas obter diagramas: é preservar a coerência entre o que foi lançado, calculado, dimensionado, editado e emitido. Este documento define a implementação e seus critérios de aceite; ainda não houve execução de solver ou comparação numérica com TQS nesta etapa.

O escopo reúne edifícios de concreto armado e protendido, incluindo pórtico espacial, estratégias equivalentes conceituais aos modelos IV e VI, grelhas, elementos de superfície, vento, combinações, envoltórias, estabilidade, segunda ordem e construção incremental. A cobertura será liberada por capacidade validada. Recursos avançados e seus limites aparecerão explicitamente, sem um comando genérico de “análise completa” que ignore fenômenos não implementados.

| Como ler este documento | Conteúdo |
|---|---|
| 1. Fluxo e entrada | Experiência de uso, edifício, geometria, critérios e cargas |
| 2. Análise | Idealizações, elementos, ações, solver, resultados e dimensionamento |
| 3. Integração | Contratos, revisões, dependências e reaproveitamento |
| 4. Produção | Armaduras TQS, acabamento Revit, desenhos, IFC e emissão |
| 5. Validação e entregas | Comparação TQS, casos, tolerâncias, gates e decisões |

## 1. O fluxo TQS organiza o edifício inteiro

### 1.1 Uma sequência estrutural contínua no Conceito A

O ponto de partida será a árvore de obras e edifícios. O usuário selecionará um edifício, definirá dados e critérios, cadastrará seus pavimentos e entrará no modelador. Verificações do lançamento antecederão o processamento global. Depois, o usuário examinará resultados e ocorrências, revisará dimensionamentos, editará armaduras e montará as plantas. Essa sequência segue o encadeamento documentado do TQS entre dados do edifício, Modelador, Processamento Global, subsistemas de dimensionamento/detalhamento e Plotagem. A documentação associativa será acrescentada dentro dessa sequência. ([TQS — fluxograma do sistema](https://docs.tqs.com.br/Docs/Details?id=1380207916&language=pt-BR))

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

O ribbon manterá Projeto, Modelagem, Vigas, Pilares, Lajes, Fundações, Protensão, Análise, Detalhamento e BIM. A árvore, a seleção, o pavimento e o inspector de propriedades permanecerão estáveis ao trocar de ambiente. O comando Processar abrirá um painel de escopo: gerar modelos, verificar, calcular grelhas/pórtico, calcular estabilidade, dimensionar, gerar armaduras e atualizar documentos. Dependências determinarão quais tarefas precisam ser refeitas. Uma execução composta poderá encadear etapas, mas apresentará progresso e diagnóstico de cada uma.

O retorno de um aviso ao modelador localizará o objeto e o problema, sem exigir que o engenheiro procure um número de nó transitório. O retorno de um resultado ao detalhamento mostrará a combinação, seção e revisão usadas. A opção “somente atualizar desenhos” ficará disponível quando as dependências de engenharia estiverem válidas; não será atalho para apresentar armadura antiga como atual.

### 1.2 O cadastro do edifício fornece contexto verificável

O assistente inicial será curto e editável posteriormente. Dados obrigatórios serão exigidos na etapa em que se tornarem necessários; um estudo poderá ser salvo incompleto, identificado como tal. Exemplos de demonstração nunca preencherão silenciosamente um projeto real.

| Requisito | Dados e comportamento de entrada | Critério de aceite |
|---|---|---|
| ENT-01 Projeto | Identificação, local, autores, unidades de apresentação, norte, origem e referencial altimétrico | Transformação local/global e unidades ficam explícitas |
| ENT-02 Edifício | Uso, corpos estruturais, juntas, sistema resistente e critérios ambientais | Corpos e pavimentos independentes não são unidos por mera coincidência de nível |
| ENT-03 Pavimentos | Cotas estruturais, alturas, níveis intermediários, tipo e ocorrências | Alterar um tipo informa quais instâncias mudarão |
| ENT-04 Materiais | Concreto, aço passivo/ativo, resistências, módulos, densidades, idades e parâmetros diferidos | Cada valor tem origem, revisão e domínio |
| ENT-05 Seções | Forma paramétrica, área, inércias, torção, áreas de cisalhamento e eixos locais | Propriedades calculadas e overrides identificados |
| ENT-06 Regras | Norma/edição, situações de projeto, limites e critérios de análise/dimensionamento | Projeto fixa versões; atualizar biblioteca não altera cálculo antigo |
| ENT-07 Apoios | Restrições, molas, recalques e condições da fundação | Condição estrutural independe da aparência de contato |
| ENT-08 Estratégia | IV, VI e outras capacidades explicitamente suportadas | Geração analítica e limitações são inspecionáveis |

Haverá bibliotecas de escritório e valores específicos do edifício. O projeto armazenará uma cópia versionada dos critérios efetivamente adotados, com diferenças em relação à biblioteca. A interface oferecerá comparação “antes/depois” quando um conjunto de critérios mudar, incluindo quais resultados serão invalidados.

O catálogo ABNT consultado anuncia a NBR 6118:2026; isso confirma a edição localizada, mas não substitui a consulta a seu texto. Edições e dispositivos aplicáveis de cargas, vento, combinações, fundações e sismo precisam ser conferidos nos documentos correspondentes e fixados no projeto. Não serão inferidos dos comentários do código ou de manuais de versões antigas. ([ABNT Catálogo](https://abntcatalogo.com.br/default.aspx))

### 1.3 O lançamento trabalha em geometria real e relações estáveis

Vigas e pilares serão lançados por eixo ou face, com prévia de seção, orientação, nível e excentricidade. Lajes e paredes serão superfícies com contornos, furos, espessuras e relações de apoio. Capturas apontarão para eixos, faces e pontos paramétricos dos objetos; a referência persistente acompanhará a intenção do lançamento. Uma coordenada próxima não bastará para criar vínculo estrutural.

O modelador deverá cobrir elementos inclinados, mudanças de seção, pilares que nascem ou terminam, vigas de transição, apoios indiretos, desníveis, juntas, aberturas e diferentes regiões de espessura. Referências IFC/DXF serão vinculadas com transformação conhecida. Convertê-las em objetos nativos exigirá comando e mapeamento explícitos.

O comando Verificar exibirá duplicidades, comprimentos quase nulos, superfícies inválidas, aberturas fora do domínio, nós quase coincidentes, elementos órfãos e caminhos de carga interrompidos. A união automática de objetos dentro de tolerância terá prévia e relatório. Estar visualmente encostado não significará estar conectado; objetos coincidentes poderão estar separados por junta ou liberação deliberada.

A geometria ficará em precisão adequada ao cálculo e ao CAD. O renderer poderá trabalhar com origem local para não perder qualidade em coordenadas grandes. Essa origem será apenas uma transformação de exibição, reversível e independente das coordenadas usadas no cálculo e na exportação.

### 1.4 Cargas, acabamentos e aparência têm efeitos diferentes

A interface distinguirá **acabamento gráfico**, **camada física** e **aparência visual**. Textos, hachuras, cotas e símbolos modificam a documentação. Contrapiso, enchimento e revestimento físico podem gerar massa e carga quando configurados. Cor, textura e transparência não alteram módulo, resistência, densidade ou peso.

| Requisito | Objeto de entrada | Efeito controlado |
|---|---|---|
| CAR-01 | Peso próprio automático | Gerado uma única vez por domínio/objeto e situação |
| CAR-02 | Permanente adicional, parede e equipamento | Carga por área, linha ou ponto, com origem física |
| CAR-03 | Variável por uso e região | Categoria, padrões de alternância, reduções e exclusões |
| CAR-04 | Temperatura, retração, recalque e deformação inicial | Ação imposta com interpretação de engenharia |
| CAR-05 | Vento, imperfeição e ação horizontal | Direção, corpo, altura, excentricidade e distribuição |
| CAR-06 | Construção e protensão | Etapa, idade e parcela aplicada/removida |
| CAR-07 | Ação importada | Unidades, eixo, ponto de aplicação, origem e natureza característica/de cálculo |

O sistema manterá balanço de volumes, densidades, pesos e resultantes por pavimento e corpo. Uma parede poderá ser referência, geradora de carga ou elemento resistente; o papel ficará visível. A substituição manual de uma carga automática será uma operação própria, preservando sua origem. Isso evitará somar simultaneamente peso de laje física, peso de barras equivalentes e a mesma reação transferida.

## 2. A análise parte de idealizações explícitas

### 2.1 IV e VI serão estratégias distintas, comparadas ao TQS correspondente

A documentação TQS distingue o Modelo IV, com grelhas dos pavimentos e pórtico de vigas/pilares, do Modelo VI, no qual lajes, vigas e pilares participam do modelo global. O usuário confirmou que deseja ambos. O Estructo usará esses nomes acompanhados da descrição do comportamento e buscará paridade comparativa em cada estratégia, com critérios e discretização compatibilizados. ([TQS — modelos de cálculo](https://docs.tqs.com.br/Docs/Details?id=922905205&language=pt-BR))

| Requisito | Estratégia Estructo | Transferência e verificação |
|---|---|---|
| ANA-01 | Pavimento isolado | Grelha/placa, apoios e cargas auditáveis |
| ANA-02 | IV — grelhas e pórtico | Transferir ações das lajes ao pórtico sem duplicar peso ou rigidez |
| ANA-03 | VI — lajes integradas ao global | Verificar contribuição vertical/lateral e recuperação nos elementos |
| ANA-04 | Placas/cascas | Capacidade adicional com gate próprio, sem rotular como reprodução automática do VI |
| ANA-05 | Submodelo local | Contornos transferidos, domínio e realimentação declarados |

A documentação consultada descreve malhas de barras para as lajes, modelos com rigidezes distintas em ELU/ELS e tratamento de ligações e excentricidades. Portanto, implementar shells não produzirá por si só equivalência ao Modelo VI do TQS. O gerador precisará registrar largura equivalente, rigidez, torção, discretização e regras de transferência adotadas. ([TQS — análise estrutural](https://docs.tqs.com.br/Docs/Details?id=707101606&language=pt-BR))

Na estratégia IV, reações das lajes deverão ser transportadas para posições corretas no pórtico, com forças e momentos conservados. No VI, a contribuição da laje à resposta horizontal deverá integrar a formulação. Os esforços enviados aos dimensionadores precisam corresponder ao processamento atual. ([TQS — transferência de esforços](https://docs.tqs.com.br/Docs/Details?id=3156&language=pt-BR))

IV e VI não serão testados pela igualdade entre si: representam idealizações diferentes. Cada um será comparado ao respectivo modelo TQS; diferenças entre IV e VI serão analisadas por equilíbrio, distribuição e comportamento esperado.

### 2.2 Elementos, conectividade e excentricidades compõem o pré-processador

O nó espacial terá translações e rotações com graus de liberdade ativos declarados. A barra de pórtico incluirá esforço axial, flexão biaxial, torção e, conforme a formulação, deformação de cisalhamento. O catálogo diferenciará Euler–Bernoulli de Timoshenko. A grelha terá seus graus de liberdade próprios mapeados corretamente ao sistema espacial. Placas/cascas exigirão verificações de membrana, flexão, modos espúrios e bloqueio numérico antes de uso no edifício.

Seções possuirão área, inércias, constante de torção, áreas de cisalhamento, centroide e origem. Não se adotará automaticamente a soma das inércias como constante de torção para seções gerais. Orientação local, face superior/inferior e sinal dos esforços estarão disponíveis no inspector e nos diagramas.

Offsets terão vetor, base de coordenadas, ponto físico, nó analítico e motivo de geração. Um offset rígido implica cinemática e transporte de forças, inclusive momentos por excentricidade; não é apenas um sólido alongado. O sistema distinguirá offset, trecho rígido, região de rigidez aumentada, rótula, mola e deslocamento gráfico. Esforços poderão ser consultados no eixo e na face de dimensionamento, com transformação explícita e sem duplicar o braço.

A documentação de transformação PDelta do OpenSees oferece um exemplo público de orientação local e offsets de extremidade; será referência técnica de contrato e benchmark, sem determinar o backend final do Estructo. ([OpenSees — PDelta transformation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/geomTransf/PDelta.html))

Diafragma rígido vinculará somente os graus previstos pela hipótese, não a flexão vertical inteira do pavimento. Juntas e corpos independentes terão grupos distintos; grandes aberturas e transições poderão demandar representação semirrígida. O programa mostrará as restrições e impedirá vínculos redundantes ou mestres que unam torres indevidamente. A formulação pública rigidDiaphragm também explicita hipótese de pequenas rotações, que precisa ser compatível com a análise escolhida. ([OpenSees — rigidDiaphragm](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html))

### 2.3 Grelhas e superfícies conservarão cargas e terão recuperação rastreável

O gerador de grelha trabalhará com bordos, aberturas, nervuras, maciços, capitéis, mudanças de espessura e refinamento local. Cada barra equivalente terá largura tributária e propriedades coerentes. Cargas distribuídas serão convertidas preservando resultantes e momentos. Apoios de pilares nas grelhas deverão refletir a hipótese adotada e ser calibráveis, sem engaste implícito.

No global integrado, será necessário compatibilizar nós e graus de liberdade entre lajes, vigas, pilares, paredes e núcleos. A visualização analítica permitirá desligar o sólido físico e mostrar a malha, o eixo, os vínculos e os carregamentos. Uma malha aparentemente limpa ainda passará por checagem de conectividade e mecanismos.

Para shells, o resultado armazenará esforços de membrana, momentos, torção de placa, cortantes, normais e sistemas locais. O dimensionamento usará integrações por corte/faixas e critérios documentados. Uma cor de contorno ou máximo pontual próximo a um apoio não se converterá diretamente em armadura. Singularidades e suavização serão tratadas explicitamente, com estudo de malha e preservação do campo bruto.

### 2.4 Ações e combinações terão origem e aplicabilidade registradas

A ação física, o padrão de distribuição e o caso de cálculo serão objetos distintos. A combinação referenciará casos, fatores, categoria, ação principal, acompanhamentos, exclusões e situação. O programa registrará a natureza característica ou de cálculo dos esforços recebidos, evitando dupla majoração ao integrar dimensionadores existentes.

O assistente de vento receberá localização/referencial, dados climáticos e fonte, edição normativa, terreno, topografia, dimensões por altura, faces e corpos, direção, sinal e hipóteses de vizinhança. Mostrará o caminho vento de referência → fatores/perfis → pressões → coeficientes/áreas → resultantes por altura → forças equivalentes → casos e combinações. Direções oblíquas e torção serão vetoriais, não adaptações informais de quatro casos fixos.

Ações globais, pressões locais e resposta dinâmica terão escopos diferentes. Casos mutuamente exclusivos não serão somados. Ações de túnel de vento poderão ser importadas mediante formato, coordenadas, unidades e correlações documentados. Para torres com embasamento, regiões de incidência do vento não serão confundidas com grupos de diafragma.

A página TQS consultada sobre normas de vento contém referências inconsistentes a 6123:2023 e 6123:2024. Essa ocorrência ficará registrada no catálogo de fontes e não definirá a edição do projeto; a versão aplicável precisa ser confirmada no documento normativo adotado e no baseline TQS. ([TQS — vento e edições](https://docs.tqs.com.br/Docs/Details?id=1875344659&language=pt-BR))

O motor de combinações suportará ELU e ELS nas situações pertinentes, ações de construção, protensão e ações excepcionais quando implementadas. Padrões de alternância por região serão explícitos. Regras de redução do conjunto combinatório serão testadas contra enumeração completa em problemas pequenos. Combinações personalizadas terão justificativa, estado de revisão e identidade estável.

**A superposição será autorizada somente quando a formulação permitir.** Com rigidez linear invariável, casos podem compartilhar fatoração e formar combinações. Mudanças ELU/ELS, contato, fissuração dependente do estado, P-Delta e história construtiva poderão exigir resolução de cada combinação completa. Não será aceito multiplicar uma envoltória final para imitar uma análise não linear.

### 2.5 Estabilidade, segunda ordem e construção terão métodos separados

A primeira ordem e as hipóteses de rigidez precederão a avaliação de estabilidade. O usuário verá módulos, redutores, trechos, estado ELU/ELS e origem dos valores. Rigidez efetiva fixa será identificada como aproximação; não será apresentada como simulação completa da fissuração.

O relatório de estabilidade incluirá gamma-z e outros indicadores implementados por corpo, direção e situação aplicável. A relação conceitual gamma-z = 1/(1 − ΔM/M1) exige definir os momentos, as ações verticais e os deslocamentos usados. Denominador inadequado, momento de referência quase nulo ou hipótese fora do domínio resultarão em “não aplicável”, com diagnóstico. Limites normativos e fatores não serão codificados a partir deste relatório.

O TQS documenta indicadores e procedimentos aproximados de segunda ordem separadamente da análise geométrica não linear, incluindo FAVt e critérios de convergência. O Estructo mapeará a capacidade correspondente de cada versão do TQS para os casos de comparação. ([TQS — estabilidade e segunda ordem](https://docs.tqs.com.br/Docs/Details?id=3155&language=pt-BR))

P-Δ global, ligado ao deslocamento dos nós, e P-δ local, ligado à curvatura entre nós, terão cobertura declarada. Uma transformação com P-Delta não garante toda a segunda ordem local de pilares nem efeitos localizados de pilares-parede. A formulação e a discretização definirão o que já está incorporado, e o dimensionador verificará o restante. Não haverá aplicação automática de gamma-z sobre esforços já tratados por P-Delta.

Incremento numérico de carga e etapa construtiva serão conceitos distintos. A etapa física especificará ativação/remoção de elementos, apoios e escoramentos, aplicação/retirada de cargas, idade do concreto, protensão e eventuais compensações. A ativação declarará se o elemento é construído na posição de projeto ou sobre a geometria deformada existente.

A documentação TQS do efeito incremental associa o procedimento ao Modelo VI, descreve sequência, idades e parcelas de carga e informa a desativação de MULAXI nesse contexto. O Estructo terá uma política explícita para evitar sobrepor correções artificiais de encurtamento axial à história já representada. ([TQS — efeito incremental](https://docs.tqs.com.br/Docs/Details?id=3154&language=pt-BR))

A progressão de implementação será sequência elástica com ativação → módulo dependente da idade → fluência/retração → escoramento/reescoramento → protensão e perdas → acoplamento não linear. Estados materiais serão preservados entre etapas. Resultados distinguirão deslocamento total, flecha após retirada de escoramento e incremento após uma referência como execução de alvenaria. Superposição de incrementos só será usada na formulação em que for válida.

### 2.6 O solver publicará diagnóstico junto com a solução

O backend receberá um contrato neutro, sem objetos Qt ou dependência do renderer. O núcleo trabalhará com matrizes esparsas, restrições consistentes, escalonamento e fatoração adequada ao sistema. Não inverterá a matriz global explicitamente. A escolha entre solver próprio e externo será tomada por domínio, precisão, escala, licenciamento e evidências de comparação TQS.

A montagem identificará mecanismos, restrições contraditórias, nós soltos e condicionamento problemático, relacionando os diagnósticos aos objetos físicos. Molas artificiais, se oferecidas para investigação, serão explícitas e não poderão transformar silenciosamente um mecanismo em resultado liberado para dimensionamento. Reações de vínculos e forças recuperadas participarão dos balanços.

Na não linearidade, a execução tratará estado de tentativa, resíduo, tangente, incremento e commit/rollback separadamente. Redução de passo e line search poderão auxiliar a convergência, mas não alterarão ocultamente o modelo de engenharia. O algoritmo Newton e sua documentação pública oferecem uma referência da separação entre equilíbrio e procedimento iterativo. ([OpenSees — Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html))

Critérios de convergência incluirão resíduo e incremento, com normalização e interpretação dimensional; energia poderá ser critério complementar. Forças e momentos não compartilharão uma tolerância sem escala. A advertência pública sobre forças de penalidade contaminando uma norma reforça a necessidade de testar o sistema de restrições e não apenas ajustar um número até convergir. ([OpenSees — NormUnbalance](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormUnbalance.html))

“Não convergiu” bloqueará a transferência daquela solução para dimensionamento executivo. O último estado convergido poderá ser investigado como parcial. A execução registrará parcela de carga alcançada, iterações, tolerâncias, rollback e causa da falha. Convergência numérica não será confundida com estabilidade física ou atendimento das verificações.

### 2.7 Resultados alimentam dimensionamento por estados concomitantes

A consulta de esforços retornará N, Vy, Vz, T, My e Mz, com estação, eixo, combinação e etapa. Envoltórias guardarão o extremo e seu vetor concomitante. A documentação TQS destaca a importância dos esforços concomitantes quando máximos independentes não representam uma situação física adequada. ([TQS — envoltórias](https://docs.tqs.com.br/Docs/Details?id=3740&language=pt-BR))

O dimensionador receberá seções, materiais, critérios, efeitos já cobertos e conjuntos de ações simultâneas. Flecha, fissuração, flexão composta, cortante, torção, punção e estabilidade local terão rotinas e domínios próprios. Esforço bruto, integração por faixa, eventual redistribuição e esforço final usado serão armazenados separadamente.

| Requisito | Módulo | Entradas e saídas a rastrear |
|---|---|---|
| DIM-01 | Vigas | Flexão, cortante/torção, serviço, ancoragem, emendas e proposta de barras |
| DIM-02 | Pilares | N/My/Mz simultâneos, esbeltez, segunda ordem local, interação e arranjo |
| DIM-03 | Lajes | Faixas/regiões, momentos, cortantes, punção, flechas e malhas |
| DIM-04 | Fundações | Reações simultâneas, solo, contato, grupo e verificações estruturais |
| DIM-05 | Paredes/núcleos | Integração dos campos, regiões críticas e verificações específicas |
| DIM-06 | Protensão | Traçado, etapas, perdas, efeitos hiperestáticos, estados e armaduras complementares |

Armadura requerida, armadura adotada e geometria detalhada não serão um único número. O programa explicará qual combinação governa cada requisito e qual arranjo satisfaz o conjunto de estados. Repetir a geometria de um pavimento não autorizará repetir seus esforços sem análise; agrupamentos de pavimentos tipo considerarão as ocorrências e a origem governante.

Massas, amortecimento, modos e participação modal comporão capacidade própria para dinâmica. O TQS documenta vento dinâmico por método discreto e ação estática equivalente; isso será um item específico de paridade, não uma promessa de análise temporal genérica. Sismo, resposta espectral e estudos especiais terão gates próprios de aplicabilidade. ([TQS — vento com resposta dinâmica](https://docs.tqs.com.br/Docs/Details?id=2043718140&language=pt-BR))

Interação solo–estrutura admitirá apoios fixos, molas, matriz acoplada e recalques impostos conforme capacidade. Contato sem tração e rigidez dependente da carga demandarão estado não linear e critérios de convergência. A transferência fundação–superestrutura conservará referencial, forças e momentos; não será fechada por uma mola escalar arbitrária.

## 3. Contratos e revisões unem modelador e processamento

### 3.1 Cinco modelos ligados substituem cópias desconectadas

A fonte comum será semântica: objetos físicos e relações persistentes. O modelo analítico representará idealizações; a malha representará discretização; as barras representarão a solução construtiva; as vistas representarão documentos. Malhas de exibição serão derivadas e poderão mudar de detalhe sem alterar cálculo ou comprimento de fabricação.

```mermaid
flowchart TD
    P[Modelo físico e critérios] --> A[Modelo analítico e malha]
    A --> S[Snapshot do solver]
    S --> R[Resultados com procedência]
    R --> D[Requisitos de dimensionamento]
    D --> B[Barras e conjuntos]
    P --> V[Vistas derivadas]
    B --> V
    V --> N[Anotações e folhas]
    N --> E[Pacote de emissão]
    P --> I[IFC]
    B --> I
```

Identificador não será rótulo: renomear V12 não quebrará uma cota. A associação físico–analítico será muitos-para-muitos, com orientação e intervalos ao longo da peça. Resultados não dependerão exclusivamente do número do nó ou elemento da malha. Referências documentais apontarão a faces, eixos e pontos paramétricos estáveis.

| Contrato proposto | Campos mínimos |
|---|---|
| ProjectManifest | versão de esquema, projeto, revisão física, critérios, unidades e referencial |
| PhysicalElement | ID, revisão, tipo, pavimento, geometria, material, seção e relações |
| AnalysisSnapshot | revisão de origem, gerador, nós/elementos/restrições, ações, combinações, etapas e hash |
| SolverJob | snapshot, backend/versão, capacidades, opções, estado e diagnósticos |
| ResultManifest | job, unidades/sinais, arrays, cobertura, convergência, casos excluídos e hashes |
| ResultStation | peça, elemento analítico, estação, eixo, combinação, etapa e vetor concomitante |
| DesignInput | resultado, geometria, materiais, regras, estados simultâneos e efeitos cobertos |
| RebarOccurrence | ID, hospedeiro, curva exata, bitola, aço, marca, origem e comprimentos |
| DrawingView | fonte, orientação/faixa, escala, template, referências e overlays |
| PublicationManifest | revisões de modelo/resultados/barras/vistas, arquivos, hashes e estado de emissão |

O sistema canônico de unidades será decidido por registro de arquitetura. A apresentação em cm, MPa, kN ou tf não alterará a interpretação dos contratos. Conversões ficarão nas bordas, com testes dimensionais. Dados geométricos e analíticos preservarão precisão; arquivos grandes de resultados usarão armazenamento adequado a arrays com metadados, em vez de milhões de valores dispersos em um JSON de interface.

### 3.2 A invalidação acompanhará a dependência real

Uma execução usará snapshot imutável. O usuário poderá continuar trabalhando; se o cálculo de r42 terminar quando o modelo já estiver em r43, o resultado será identificado como r42. Publicá-lo como atual dependerá da equivalência das dependências, nunca apenas da conclusão do processo.

| Alteração | Invalidação esperada |
|---|---|
| Cor/textura | Aparência e buffers |
| Posição de texto ou viewport | Vista/folha |
| Faixa de vista ou escala | Representação e anotações afetadas |
| Carga ou fator | Solver, dimensionamento e derivados dependentes |
| Seção, vínculo, offset ou material mecânico | Analítico, solver e derivados |
| Dobra, bitola, emenda ou disposição | Geometria da barra, verificações, quantitativos, vistas e IFC |
| Camada física com peso | Cargas/massa e dependentes |
| Atualização de referência externa | Comparação de revisão e vínculos afetados |

Se a rigidez adotada depender das armaduras, a mudança de barras participará de um laço externo declarado, com limite e critério de convergência. Fora desse caso, ajustar uma dobra não obrigará a recalcular o pórtico. O mesmo princípio impedirá que mover um texto dispare o solver.

Jobs apresentarão fila, validação, geração, solução e pós-processamento, seguidos de concluído, alerta, falhou ou cancelado. Artefatos parciais não serão promovidos a resultados atuais. Cache dependerá de conteúdo, versões e opções; fatoração será reutilizada somente quando matematicamente compatível. Cancelamento e falha preservarão o último projeto consistente.

Comandos de edição serão transacionais, com validação e rollback; arrastar continuamente formará um único desfazer. Persistência terá gravação atômica, recuperação e migrações testadas. O arquivo transportável será um pacote consistente; caches de execução ficarão em armazenamento de trabalho local. Recursos como QUndoStack e QSaveFile oferecem mecanismos úteis para comandos e gravação segura, mas não substituem o projeto de domínio. ([Qt — QUndoStack](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QUndoStack.html), [Qt — QSaveFile](https://doc.qt.io/qt-6/qsavefile.html))

### 3.3 O reuso exige adaptar domínio, unidades e convenções

A inspeção estática encontrou bases úteis, mas não demonstrou um solver global de edifícios pronto. As origens abaixo são condições de investigação e adaptação, não módulos automaticamente aceitos.

| Origem inspecionada | Achado e condição de integração |
|---|---|
| [FNSvigas/viga.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/FNSvigas_v1.0.1/viga.py:1) | Entradas cm/MPa/tf/tf·m e cálculo kN/cm; conversão explícita |
| [FNSvigas/esforcos.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/FNSvigas_v1.0.1/esforcos.py:1) | Viga contínua com EI constante; não promover a pórtico espacial |
| [FNSvigas/armacao.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/FNSvigas_v1.0.1/armacao.py:63) | Comprimento por medidas externas/arredondamento; distinguir desenvolvimento pelo eixo |
| [BlocoCalc/schemas.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/BlocoCalc/src/blococalc/schemas.py:1) | N/mm/MPa, contratos imutáveis, versão efetiva 8; reconciliar comentário de versão |
| [BlocoCalc/fem/ccx.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/BlocoCalc/src/blococalc/fem/ccx.py:1) | Adapter CalculiX para bloco elástico linear; reaproveitar padrão de integração |
| [SapCalc/project.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/SapCalc_v1.0.1/sapcalc/project.py:526) | Validação, migração e fingerprint; adaptar a revisões de edifício |
| [MuroCalc/ifc.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/MuroCalc_v0.1.0/murocalc/ifc.py:338) | Barras e sólidos IFC; revisar origem global, precisão e identificação |
| [Nokkentved/nokkentved.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/Nokkentved_v1.0.1/nokkentved.py:80) | Esforços, leitores e reações; preservar simultaneidade e convenções |
| [CalcPunc/exportar_dxf.py](D:/OneDrive/PROJETOS/.PROGRAMAÇÃO/CalcPunc_v1.0.1/exportar_dxf.py:11) | Exportador separado; integrar à cena documental comum |

Cada extração terá origem e versão, casos legados reproduzíveis, contrato sem estado de UI, unidades/sinais, capacidades e limites. Imports genéricos serão substituídos por namespaces inequívocos. Defaults de exemplo serão removidos da fronteira de integração. Migração não corrigirá silenciosamente um projeto já emitido.

Para barras, serão testadas formas retas, dobras de diferentes ângulos, ganchos e estribos, distinguindo comprimento geométrico, cotado e de fabricação. Para IFC, serão verificados unidades, pavimentos, hospedeiros, IDs e coordenadas grandes. Para solvers externos, erro, cancelamento e não convergência precisarão voltar corretamente ao aplicativo.

ProCalc contém referências DXF/PDF na inspeção realizada; isso não demonstra um motor de protensão. A pasta BlocoCalc_v1.0.1 não será confundida com BlocoCalc: o inventário direcionado viu plano e diretórios de referências, sem provar conteúdo executivo dos subdiretórios. FundaCalc, SapCalc e MuroCalc serão integrados por seus domínios, após auditoria; não formarão automaticamente um laço solo–estrutura completo.

## 4. Armaduras, vistas e folhas permanecem associativas

### 4.1 O editor de armaduras seguirá a produtividade do TQS

A referência TQS será traduzida em operações verificáveis: entidade de armadura com propriedades, grips, formas, distribuição, posições e tabelas; inspeção da origem dos esforços; revisão e regeneração por elemento. A documentação do Ferro Inteligente apresenta armaduras longitudinais, estribos, grampos e formas genéricas como entidades com atributos. ([TQS — Ferro Inteligente](https://docs.tqs.com.br/Docs/Details?id=1919957188&language=pt-BR))

O Estructo separará requisito de dimensionamento, solução de barras e representação gráfica. A curva central exata conterá retas e arcos, raios, ângulos e orientação. Conjuntos terão regras de distribuição e ocorrências individuais. Ancoragens, emendas e conectores possuirão objetos e verificações próprios. Não se deduzirá uma ancoragem resistente apenas porque uma barra foi desenhada comprida.

O editor permitirá criar/copiar/espelhar barras, alterar pontas e dobras, editar estribos e grampos, distribuir por faixas, variar espaçamento, excluir ocorrências, ajustar emendas e conferir interferências. A prévia 2D/3D mostrará o efeito físico antes da confirmação. Deslocar a forma rebatida ou seu texto alterará somente o desenho.

As convenções de cotagem e dobra serão campos de projeto/barra. O TQS documenta diferenças entre medidas externas, desenvolvimento no eixo e trecho simples; portanto, a comparação com seus quantitativos dependerá da mesma convenção. Comprimento exato, cotado, arredondado para fabricação e comercial terão valores distintos quando necessário. ([TQS — comprimento das dobras](https://docs.tqs.com.br/Docs/Details?id=1732685434&language=es-AR))

Marcas N1/N2 serão independentes dos IDs. Agrupamento exigirá aço, diâmetro, forma, raios e condições de fabricação compatíveis, não apenas comprimento total. Renumeração terá escopo e prévia; uma emissão poderá congelar marcas. Barras variáveis terão tabela por ocorrência; exclusões e repetições de pavimentos não poderão ser contadas duas vezes.

A edição não significará verificação automática de resistência. A documentação AGC distingue essas responsabilidades; no Estructo, o usuário verá geometria válida, fabricação, resistência/serviço e aprovação como estados separados. ([TQS — AGC](https://docs.tqs.com.br/Docs/Details?id=3748&language=pt-br))

### 4.2 Um novo cálculo preservará ajustes por reconciliação

O ciclo será gerada → editada → necessita verificação → verificada → aprovada. Verificada exigirá as verificações previstas sobre aquela revisão; aprovada será um ato de revisão registrado. Alterar uma revisão aprovada revogará sua aprovação nos itens afetados.

O Editor Rápido TQS trabalha com geometria e localização de armaduras e regenera desenhos; sua documentação também registra riscos de perda de alterações gráficas em certas regenerações. A proposta Estructo manterá o fluxo produtivo e tratará a preservação explicitamente. ([TQS — Editor Rápido](https://docs.tqs.com.br/Docs/Details?id=3763))

A reconciliação terá três estados: **B**, base automática usada na edição; **U**, solução atual do usuário; **N**, nova proposta automática. Alterações independentes poderão ser incorporadas; conflitos de diâmetro, forma, posição, requisito ou supressão serão apresentados. A correspondência usará hospedeiro, região, papel e identidade, não apenas proximidade. Uma barra bloqueada pelo usuário que ficou insuficiente permanecerá visível e pendente, sem receber aprovação automática.

Anotações serão preservadas por âncoras semânticas. Se uma barra ou face desaparecer, a referência ficará órfã e poderá ser reassociada. Não haverá recolocação silenciosa “no objeto mais próximo”. O engenheiro poderá comparar massas, marcas, novas peças e suprimidas antes de aceitar a reconciliação.

### 4.3 O acabamento de plantas seguirá a mecânica Revit dentro do modelador

A referência Revit será a distinção entre elementos do modelo e anotações/detalhes específicos de vista, com produção documental vinculada. Essa separação é documentada pela Autodesk e será refletida em três escopos visíveis no Estructo: Modelo, Vista e Folha. ([Autodesk — modelo e anotações](https://help.autodesk.com/cloudhelp/2022/ENU/Revit-GetStarted/files/GUID-467CAA75-D380-48AB-B00F-0C47F21E15E7.htm))

O motor de vistas selecionará objetos por nível/fase/filtro, aplicará plano de corte e profundidade, extrairá curvas e regiões, resolverá ocultação, aplicará estilos e acrescentará overlays. A saída será uma cena vetorial usada por tela e impressão. Fontes, textos e espessuras terão dimensões em papel; a geometria continuará em escala real.

Plantas de forma, cortes, elevações, chamadas, detalhes e vistas de armadura terão orientação e convenções documentadas. Faixas de vista permitirão distinguir corte, projeção e profundidade, seguindo a mecânica útil da referência. ([Autodesk — View Range](https://help.autodesk.com/cloudhelp/2021/ENU/Revit-DocumentPresent/files/GUID-58711292-AB78-4C8F-BAA1-0855DDB518BF.htm))

Templates atribuídos manterão as vistas ligadas ao padrão; aplicar propriedades uma vez será outra operação. Propriedades controladas ficarão identificadas. Uma consulta “por que está oculto?” mostrará a regra responsável. A precedência proposta será padrão global → categoria → template → filtros → exceção por vista/objeto → inspeção temporária. ([Autodesk — aplicar template](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-Customize/files/GUID-DA062846-32C9-4FFF-9BC1-BBB548868ACA.htm))

Cotas permanentes e etiquetas consultarão referências geométricas e propriedades. Alterar a seção atualizará o rótulo; cotas medirão as faces/eixos associados. Cota que dirige geometria será comando de modelagem, com efeito no cálculo. Cota documental será overlay. Textos complementares e exceções serão rastreáveis, sem ocultar divergência com a geometria real. ([Autodesk — Dimensions](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-DocumentPresent/files/GUID-A7C5D9BD-BA91-4D94-9073-7C1C158A3910.htm))

Para pilares, mantém-se a referência visual fornecida do Eberick: identificação, seção, duas vistas longitudinais, níveis, estribos e formas das barras com marcas e comprimentos. Ela será uma composição do mesmo catálogo de barras editáveis TQS, não um sistema separado. As dimensões do exemplo não serão usadas como critério de cálculo.

### 4.4 Pranchas e emissão congelarão um estado coerente

Arrastar uma vista para uma prancha criará viewport vivo. O usuário poderá ativá-lo, cotar, anotar e ajustar o recorte no contexto do papel, retornando à composição da folha. Essa operação corresponde à mecânica documentada de edição de vista em folha do Revit. ([Autodesk — modificar vista na prancha](https://help.autodesk.com/cloudhelp/2020/ENU/Revit-DocumentPresent/files/GUID-845EF7F7-C374-40F3-A02D-072338F8819B.htm))

Carimbos consultarão dados da obra, número, título, revisão e escalas. Folhas multiescala não mostrarão escala global falsa. Tabelas de aço e índice serão consultas do modelo e da revisão de barras. Chamadas entre folhas, regiões dependentes e quebras terão referências atualizáveis. A montagem assistida respeitará margens e posições bloqueadas pelo usuário.

Estados documentais serão em elaboração, desatualizado, revisado e emitido. Um pacote conterá revisões de modelo, critérios, resultados, dimensionamento, barras, vistas, templates, fontes e exportadores; arquivos, hashes e relatório de pendências acompanharão a emissão. Alterações posteriores não modificarão esse pacote. Estudo, revisão e executivo terão perfis de bloqueio próprios, definidos explicitamente.

PDF vetorial e DXF serão saídas do mesmo motor documental; IFC sairá do modelo físico e das barras. Intercâmbio nativo RVT, DWG ou arquivos internos TQS não será presumido. Formatos suportados terão versão e matriz de teste. Acabamento feito em cópia externa não retornará automaticamente ao modelo.

### 4.5 IFC e visualização compartilharão objetos, não malhas de fabricação

Barras IFC serão derivadas das curvas exatas e de suas ocorrências, com materiais, hospedeiros, pavimentos e identificação. Malhas simplificadas de exibição não determinarão comprimentos. Exportação será verificada por esquema, semântica, posição, forma, quantidade e propriedades, além da inspeção visual independente.

A meta do visualizador será a fluidez e leitura espacial apreciadas no Trimble: órbita previsível, zoom, seleção precisa, transparência, isolamento e cortes. A incorporação oficial de componentes Trimble possui integração documentada por tokens e Workspace API, mas isso não demonstra suporte a toda edição paramétrica necessária. As opções de viewer próprio e incorporado serão avaliadas no protótipo, preservando o modelo Estructo como fonte. ([Trimble — incorporação](https://developer.trimble.com/docs/connect/guides/embed))

Os ensaios usarão ligação, pavimento, edifício e federação, incluindo mil, dez mil e cem mil barras sintéticas, com segmentos, triângulos e transparências registrados. Medirão latência de seleção, tempo até interação, quadros p95/p99 e memória na máquina de referência. Metas iniciais de cerca de 60 quadros/s e seleção perto de 100 ms no cenário intermediário são objetivos a medir, não capacidade já alcançada. Precisão da barra e inspeção após corte terão prioridade sobre uma média de FPS isolada.

## 5. A comparação com TQS governa a liberação

### 5.1 A referência absoluta se transforma em protocolo reproduzível

O TQS será o **baseline principal de aceitação de análise e dimensionamento**, não uma comparação opcional no fim. Cada capacidade será construída com casos TQS desde o início, sem declarar paridade antes da execução e revisão. Soluções analíticas e testes independentes ajudarão a localizar erros de formulação e integração; não substituirão o aceite comparativo escolhido pelo usuário.

Cada baseline registrará versão/revisão do TQS, recursos/módulos usados, edição normativa, critérios, materiais, seções, vínculos, offsets, rigidezes, discretização, ações, combinações, etapas e opções do solver. A instalação ou licença disponível não foi inspecionada nesta pesquisa. A execução dos casos será feita no ambiente autorizado do usuário quando a fase de validação começar.

Resultados serão obtidos por exportações documentadas, relatórios ou transcrição conferida, conforme capacidade disponível. A integração não dependerá de decifrar arquivos proprietários. Capturas poderão apoiar inspeção, mas não serão a única fonte de milhares de valores. Fontes e extrações terão revisão, hash e conferência.

| Nível | O que deve ser equivalente antes de comparar | Evidência de paridade |
|---|---|---|
| VAL-00 Configuração | Versão, modelo IV/VI, critérios e domínio | Manifesto e checklist conferidos |
| VAL-01 Geometria | Eixos, cotas, seções, offsets, vínculos e discretização | Mapas físico–analítico e diferenças |
| VAL-02 Ações | Pesos, resultantes, padrões, vento e combinações | Balanços por corpo/pavimento |
| VAL-03 Solver | Rigidez, casos/combinações e etapas compatíveis | Reações, deslocamentos, esforços e convergência |
| VAL-04 Estabilidade | Método, cargas, rigidez e efeitos já incorporados | Indicadores e respostas de segunda ordem |
| VAL-05 Dimensionamento | Mesmos estados simultâneos, seções, regras e efeitos locais | Requisitos de aço e verificações governantes |
| VAL-06 Detalhamento | Mesma convenção de barras, emendas, dobras e marcação | Armadura adotada, comprimentos e listas |
| VAL-07 Documentação | Escalas e convenções do perfil de desenho | Geometria, referências, cotas e emissão coerentes |

Resultados de modelos não compatibilizados serão classificados como comparação de idealizações, não usados como aprovação ou reprovação numérica do solver. Se um parâmetro TQS não estiver disponível, a limitação ficará no caso, e seu gate permanecerá pendente quando afetar a conclusão.

### 5.2 Tolerâncias e divergências serão específicas por grandeza

O comparador normalizará unidades, eixos, sinais, orientação, estações e localização eixo/face. Arrays de malhas diferentes serão comparados por regiões e estações físicas compatíveis. Picos junto a singularidades precisarão de regra de extração e estudo de malha; interpolação ou suavização não poderão esconder diferenças.

Uma métrica geral será **|E − T| ≤ atol + rtol × escala**, com escala e tolerâncias por grandeza, caso e domínio. Próximo de zero, a parcela absoluta evitará erro relativo sem significado. Deslocamentos, forças, momentos, frequências, indicadores, áreas de aço e comprimentos não compartilharão uma tolerância única. Os valores finais serão definidos e aprovados a partir de referências e ensaios; esta especificação não inventa limites de aceite.

O relatório mostrará diferença absoluta, relativa quando significativa, valor Estructo/TQS, posição, combinação/etapa, critério de aprovação e origem. Serão preservados vetores concomitantes; não se confrontará apenas a envoltória visual de uma grandeza. Armadura requerida será comparada separadamente da adotada, pois escolhas discretas de bitola, distribuição e regras de detalhamento podem alterar o arranjo.

Divergências serão classificadas em entrada, transformação, geração, carga, solver, extração, dimensionamento, detalhamento, versão/regras ou referência incompleta. Cada uma terá caso mínimo, diagnóstico, responsável e estado. Uma diferença acima do aceite bloqueará o gate até correção ou justificativa tecnicamente revisada e aceita pelo usuário para aquele escopo. Alterar a tolerância depois de ver a falha exigirá justificativa registrada; não apagará o histórico.

Baselines serão imutáveis: entrada TQS, saídas, configuração, extração, entrada Estructo, build, resultado e relatório. A atualização de versão TQS criará uma nova família de baseline e comparação com a anterior. O conjunto canônico incluirá exemplos controlados e edifícios reais escolhidos pelo usuário; nenhum será alegado como validado antes de executado.

### 5.3 A bateria cresce do elemento ao edifício real

| Caso | Escopo controlado | Principais comparações |
|---|---|---|
| CT-01 | Barra axial, flexão em dois planos e torção | Rigidez, deslocamentos e recuperação |
| CT-02 | Elemento girado, offsets e carga excêntrica | Invariância, equilíbrio e eixo/face |
| CT-03 | Pórtico plano e espacial pequeno | Reações, esforços simultâneos e deformada |
| CT-04 | Diafragma, liberações e apoio elástico | Restrições, mecanismos e forças de vínculo |
| CT-05 | Laje regular, abertura e apoios flexíveis | Malha, resultantes e convergência |
| CT-06 | Edifício regular Modelo IV | Transferência grelha–pórtico e ausência de dupla carga |
| CT-07 | Mesmo edifício Modelo VI | Contribuição de lajes e resposta vertical/lateral |
| CT-08 | Transição, desnível e pilar nascendo | Caminho de carga e recuperação local |
| CT-09 | Vento ortogonal/oblíquo e torção | Resultantes por altura e combinação |
| CT-10 | Cargas alternadas e casos pequenos enumeráveis | Cobertura, exclusões e concomitância |
| CT-11 | Gamma-z e pórtico com P-Delta | Aplicabilidade, segunda ordem e convergência |
| CT-12 | Sequência de dois/três pavimentos | Ativação, idade e histórico de esforços |
| CT-13 | Fluência, retração e escoramento | Deformações e incrementos no tempo |
| CT-14 | Pilares e vigas com estados governantes distintos | Aço requerido, local/global e verificações |
| CT-15 | Fundação com molas/contato e recalque | Compatibilidade e balanço |
| CT-16 | Protensão, modos e vento dinâmico | Casos próprios por capacidade liberada |
| CT-17 | Edifício real canônico do usuário | Pipeline completo e ocorrências |
| CT-18 | Edição e emissão após alteração do modelo | Invalidação, reconciliação e revisão |

Além da comparação TQS, elementos e formulações terão testes analíticos, patch tests de superfícies, equilíbrio e invariância. Esses testes reduzem a chance de atribuir a diferença ao programa de referência quando o erro está em unidades ou transformação. Casos de falha são obrigatórios: mecanismo, não convergência, referência órfã, combinação excluída e operação cancelada.

### 5.4 As entregas têm dependências e gates explícitos

O primeiro marco visual já acordado, ligação viga–pilar com armaduras e IFC, permanece. A nova frente numérica começa em paralelo e converge para o mesmo domínio de dados. O protótipo visual não será apresentado como análise validada; o kernel numérico não será integrado a desenhos sem rastreabilidade.

| Gate | Entrega verificável | Dependência e evidência de aceite |
|---|---|---|
| G00 | Inventário e protocolo TQS | Origens, unidades, casos e formato de baseline definidos |
| G01 | Domínio, revisões e comandos | IDs, snapshots e testes de invalidação |
| G02 | Shell A e prova de visualização | Seleção/cortes, qualidade e desempenho medidos |
| G03 | Geometria e documentação mínima | Ligação, barras, corte, cota/tag, tabela, folha e IFC |
| G04 | Kernel linear de barras espaciais | CT-01 a CT-04 e primeira comparação TQS |
| G05 | Gerador analítico e ações | Conectividade, offsets, pesos e vento auditáveis |
| G06 | Combinações e envoltórias | CT-09/10, casos simultâneos e regras rastreáveis |
| G07 | Estratégia IV | CT-05/06, transferências e baseline TQS IV |
| G08 | Estratégia VI | CT-07/08 e baseline TQS VI |
| G09 | Estabilidade e P-Delta | CT-11, efeitos cobertos e convergência |
| G10 | Dimensionamento integrado | CT-14, paridade de requisitos e armaduras propostas |
| G11 | Edição inteligente e produção | Reconciliação, pranchas e CT-18 |
| G12 | Construção incremental | CT-12, ativação e idade; depois CT-13 |
| G13 | Ampliação física e temporal | Reologia, protensão, contato e SSI conforme casos |
| G14 | Dinâmica e estudos especiais | Modos, vento dinâmico/sismo e domínios específicos |
| G15 | Edifícios canônicos e liberação | CT-17, cobertura declarada e pacote reproduzível |

A prioridade imediata é G00/G01 e a definição dos contratos geométricos, enquanto G02/G03 comprovam experiência e associação documental. G04–G09 constroem a capacidade de análise. Dimensionadores legados podem ser adaptados e testados isoladamente antes de G10, mas não receberão esforços globais sem os gates correspondentes. A sequência construtiva elástica precederá seu acoplamento com reologia e não linearidade. Shells terão um gate próprio, independentemente do avanço de grelhas.

Não há prazo artificial fechado. Estimativas serão produzidas após o inventário, a escolha do backend e a execução dos primeiros casos, registrando esforço, risco e paralelismo possível. A conclusão de um gate autoriza apenas seu domínio; expansão do catálogo exigirá novos casos.

### 5.5 O backlog transforma a especificação em trabalho revisável

| Prioridade | Pacote de implementação | Saída concreta |
|---|---|---|
| P0 | Catálogo TQS e manifestos | Casos versionados e mapa de critérios |
| P0 | Unidades, sinais, IDs e contratos | Adaptadores e testes dimensionais |
| P0 | Modelo físico/analítico inspecionável | Gerador com relatório de decisões automáticas |
| P0 | Solver linear e diagnóstico | Resultados reproduzíveis e mecanismos localizados |
| P0 | Barra exata e cena documental | Mesmo objeto em 2D, 3D, tabela e IFC |
| P1 | Vento, combinações e envoltórias | Regras e valores concomitantes auditáveis |
| P1 | IV e VI | Relatórios de paridade por estratégia |
| P1 | Gamma-z/P-Delta | Métodos separados e cobertura dos efeitos |
| P1 | Dimensionamento e editor de barras | Requisitos, solução, verificação e reconciliação |
| P1 | Vistas e pranchas associativas | Acabamento no modelador e emissão consistente |
| P2 | Incremental/reologia/protensão | Estados físicos e histórico validados |
| P2 | Dinâmica, SSI e capacidades especiais | Casos específicos e limites publicados |

Decisões de arquitetura pendentes incluem sistema canônico de unidades, backend de solver, kernel geométrico, motor vetorial, renderer, formato de projeto e perfil IFC. Cada decisão terá problema, alternativas, evidências, restrições, escolha e condição de revisão. Backend escolhido precisará declarar capacidades; parâmetro não suportado bloqueará a execução em vez de ser ignorado.

Riscos prioritários são incompatibilidade das versões legadas, calibrações não publicadas da referência, explosão combinatória, singularidades locais, falso sucesso de convergência, perda de edição manual e emissão de revisões misturadas. O tratamento será por contratos, diagnóstico, casos e bloqueios explícitos, não por mensagens genéricas ao fim. O desempenho será medido tanto em navegação quanto em geração, fatoração, múltiplos vetores de carga e armazenamento.

A principal consequência de adotar o TQS como referência absoluta é fazer da comparação um produto permanente: **cada recurso terá sua prova de correspondência**, vinculada à versão e aos critérios usados. A mesma rastreabilidade deverá chegar ao desenho emitido. Assim, quando houver diferença, será possível saber se nasceu no lançamento, na idealização, no solver, na regra de dimensionamento ou na edição — e corrigir a etapa certa.

### Estado desta entrega

Foram realizadas pesquisa de documentação primária e inspeção estática direcionada dos projetos existentes. Este relatório não implementa o software, não executa validações normativas, não demonstra equivalência ao TQS e não registra benchmarks como concluídos. A implementação seguirá os gates acima e produzirá essas evidências. As fontes foram consultadas na sessão em 04/11/2026; regras e limites normativos dependem dos textos aplicáveis e da configuração versionada dos casos.

As referências visuais permanecem acessíveis no projeto: [Conceito A — modelagem](../design/conceitos/estructo-modelagem-clara-v01.png), [Conceito A — armaduras e IFC](../design/conceitos/estructo-armaduras-ifc-v01.png) e [composição de pilar Eberick fornecida pelo usuário](../design/referencias/eberick-detalhamento-pilar-referencia-v01.png). O planejamento geral aponta para esta especificação; as notas de pesquisa preservam o vínculo entre fontes, achados e propostas.

## Galeria do Conceito A

As telas abaixo são estudos visuais de interface, não capturas de software implementado nem resultados de cálculo validado. Mantêm a identidade comum: faixa azul-marinho, ribbon e painéis claros, seleção verde-petróleo, árvore à esquerda, inspector à direita e vistas centrais simultâneas. Valores, diagramas, malhas e barras são ilustrativos.

### Modelagem física
![Conceito A — lançamento em planta com estrutura 3D sincronizada](../design/conceitos/estructo-modelagem-clara-v01.png)
O lançamento por pavimento mantém planta e estrutura espacial lado a lado, com propriedades do elemento no mesmo contexto.

### Armaduras e IFC
![Conceito A — edição de armaduras com geometria espacial e propriedades IFC](../design/conceitos/estructo-armaduras-ifc-v01.png)
Barras, formas, marcas e inspector devem apontar para as mesmas ocorrências geométricas usadas no 3D e no IFC.

### Modelo analítico
![Conceito A — inspeção do modelo analítico](../design/conceitos/estructo-modelo-analitico-conceito-a-v01.png)
A inspeção deve permitir entender a relação entre geometria física, malha, vínculos, eixos locais e hipóteses da análise antes de processar.

### Ações e combinações
![Conceito A — ações e combinações do edifício](../design/conceitos/estructo-acoes-combinacoes-conceito-a-v01.png)
O cadastro e a revisão das ações devem mostrar origem, distribuição, direção e participação nas combinações, mantendo o edifício visível.

### Resultados
![Conceito A — inspeção dos resultados estruturais](../design/conceitos/estructo-resultados-conceito-a-v02.png)
Diagramas e deformada devem conservar a identificação do caso, da combinação, da revisão e dos elementos, com acesso à origem de cada resultado.

### Plantas e pranchas
![Conceito A — acabamento e composição de plantas e pranchas](../design/conceitos/estructo-plantas-pranchas-conceito-a-v01.png)
Vistas e anotações associativas permitem concluir o acabamento no modelador e compor folhas sem explodir os vínculos com geometria e armaduras.

Os prompts completos das quatro novas telas e da correção da tela de resultados estão em [prompts de análise e detalhamento](../design/conceitos/prompts-analise-detalhamento-v01.json). As imagens foram produzidas com a ferramenta nativa de geração de imagens. A tela de resultados usa um baseline JSON ilustrativo; não representa importação de formato proprietário TQS implementada.

