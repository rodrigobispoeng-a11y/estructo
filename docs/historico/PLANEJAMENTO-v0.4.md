# ESTRUCTO — Planejamento de implementação
Versão 0.4 • 04/11/2026 • Documento evolutivo

## 1. Direção do produto
O Estructo será um aplicativo desktop para modelagem, análise, dimensionamento e detalhamento de estruturas de concreto armado e protendido. O fluxo principal será o lançamento por pavimento, com planta e modelo tridimensional ativos e sincronizados.

Decisões confirmadas pelo usuário:
- Adotar o **TQS como referência absoluta de fluxo, análise e dimensionamento e como baseline principal de validação comparativa**. A equivalência será demonstrada por casos versionados, não presumida.
- Contemplar os **modelos IV e VI**, confirmados pelo usuário, com critérios e discretização compatibilizados na comparação TQS.
- Adotar o **Conceito A** como identidade comum das telas.
- Preservar coerência de navegação, ferramentas, seleção e propriedades em todos os módulos.
- Priorizar geometria física realista, sobretudo de armaduras, e interoperabilidade IFC.
- Usar o **Trimble Connect como referência de fluidez e qualidade do visualizador**.
- Usar o **detalhamento de pilares do Eberick como referência de organização dos desenhos**, conforme imagem fornecida pelo usuário.
- Usar a **mecânica do Revit para vistas, anotações e pranchas associativas**, dentro do fluxo principal TQS, permitindo acabamento diretamente no modelador.
- Usar a **mecânica de edição de armaduras do TQS** como referência para propriedades, grips, formas, distribuição, posições e tabelas, vinculadas à geometria 3D.
- Reaproveitar os componentes pertinentes dos projetos existentes em D:/OneDrive/PROJETOS/.PROGRAMAÇÃO.
- Refinar este roadmap à medida que protótipos e validações produzirem evidências.

Este documento planeja o trabalho. Não registra como implementados os recursos futuros nem certifica os motores existentes.

### 1.1 Especificação aprofundada de implementação
O [planejamento técnico de análise e produção estrutural](reports/Arquitetura%20integrada%20de%20análise%20estrutural.md) detalha a entrada de dados do edifício, a integração modelador–solver–dimensionamento–armaduras–desenhos, o núcleo numérico e a emissão de plantas. Essa especificação complementa e aprofunda as fases gerais deste arquivo. **Quando houver diferença de prioridade, dependência ou critério de aceite, prevalecem os gates G00–G15 e o backlog da especificação aprofundada.** As fases e prioridades gerais das versões 0.1–0.3 ficam preservadas como contexto e histórico; não constituem uma segunda sequência concorrente de implementação.

O fluxo de referência é: obra/edifício → dados e critérios → pavimentos/modelador → verificações → processamento global → resultados/dimensionamento → edição de armaduras → montagem e emissão. Revit orienta a mecânica documental; Eberick, a composição dos pilares; Trimble, a navegação 3D. Nenhuma dessas referências substitui o TQS no aceite de análise e dimensionamento.

## 2. Referências visuais aprovadas
![Conceito A — Modelagem](design/conceitos/estructo-modelagem-clara-v01.png)

![Conceito A — Armaduras e IFC](design/conceitos/estructo-armaduras-ifc-v01.png)

As imagens são estudos de composição e interação. Cotas, seções, identificadores, barras e ligações ilustrados não constituem desenhos verificados. A imagem escura da exploração inicial permanece no histórico, mas não orienta a identidade padrão.

## 3. Sistema de interface — Conceito A
### 3.1 Identidade
- Faixa superior azul-marinho, ribbon e painéis claros, fundos gráficos claros.
- Cor verde-petróleo para seleção e ações principais.
- Âmbar para avisos; vermelho para erros; estado também identificado por texto e ícone.
- Ícones técnicos de uma mesma família, rótulos em português e unidades junto dos campos.
- Tipografia legível em monitores de alta densidade; tamanhos e espaçamentos definidos em tokens compartilhados.
- Temas futuros poderão alterar as cores das áreas gráficas sem mudar hierarquia ou comportamento.
- A paleta das imagens será consolidada em tokens após revisão visual; valores exatos ainda não são uma decisão de produto.

### 3.2 Estrutura permanente
| Região | Responsabilidade |
|---|---|
| Barra superior | Projeto ativo, salvar, desfazer/refazer e pesquisa de comandos |
| Ribbon | Comandos organizados por disciplina e contexto |
| Árvore esquerda | Obras, edifícios, pavimentos, elementos, armaduras, referências e saídas |
| Área central | Planta, cortes, elevações, detalhamento, tabelas e 3D |
| Inspector direito | Propriedades do objeto ou da seleção múltipla |
| Área inferior | Comandos, ocorrências, processamento e tabelas |
| Barra de estado | Unidades, coordenadas, capturas, contexto e validade dos resultados |

Abas de referência: Projeto, Modelagem, Vigas, Pilares, Lajes, Fundações, Protensão, Análise, Detalhamento e BIM. A ordem será única; abas adicionais só entram por necessidade comprovada.

### 3.3 Contrato de interação
1. Seleção sincronizada entre árvore, desenho, 3D, propriedades e tabelas.
2. Mudança de módulo preserva pavimento, seleção e contexto aplicável.
3. Câmeras 2D e 3D independentes; sincronizar seleção não obriga sincronizar zoom.
4. Edição validada, com indicação inequívoca de aplicar, cancelar e dados inválidos.
5. Desfazer/refazer por comando, inclusive para edições em lote.
6. Mesma semântica para ocultar, isolar, selecionar semelhantes e localizar.
7. Painéis acopláveis, redimensionáveis e com restauração do layout padrão.
8. Atalhos documentados e configuráveis, com um padrão consistente.
9. Valores mistos na seleção múltipla explicitados; nenhuma sobrescrita silenciosa.
10. Alterações geométricas atualizam as vistas e invalidam apenas os resultados dependentes.

## 4. Mapa inicial de telas
| Ambiente | Vista principal | Vista complementar | Inspector |
|---|---|---|---|
| Projeto | Edifícios, pavimentos e referências | Prévia geral | Dados, materiais e critérios |
| Modelagem | Planta de lançamento | Estrutura 3D | Elemento, seção, nível e vínculos |
| Vigas / Pilares / Lajes | Geometria e resultados do elemento | Elemento no edifício | Entradas e verificações |
| Fundações | Planta e sondagens | Fundações e terreno | Geometria, solo e vínculos |
| Armaduras | Elevação, cortes e forma das barras | Gaiola com concreto transparente | Barra, conjunto e hospedeiro |
| Protensão | Traçado em planta e perfil | Cabos e ancoragens em 3D | Tendão, sistema e etapas |
| Análise | Modelo analítico e resultados | Diagramas ou mapas | Caso, combinação e parâmetros |
| Detalhamento | Desenhos e pranchas | Origem geométrica do detalhe | Escala, marcas e apresentação |
| BIM | Modelos federados | Cortes e propriedades IFC | Classe, identificação e atributos |

Os módulos compartilham o mesmo shell. A área central se adapta ao trabalho sem criar aplicações com identidades independentes.

### 4.1 Detalhamento de pilares — referência Eberick
![Referência fornecida pelo usuário — detalhamento de pilar no Eberick](design/referencias/eberick-detalhamento-pilar-referencia-v01.png)

A referência aprovada orienta a composição do desenho: identificação do pilar; seção transversal; duas vistas longitudinais ortogonais; níveis dos pavimentos; cotas; formas das armaduras; marcas, quantidades, diâmetros e comprimentos. Não implica adotar as dimensões, armaduras ou critérios de cálculo do exemplo.

Proposta para o Estructo:
- Organizar cada detalhe por pilar e lance, com identificação do pavimento e dos níveis inferior e superior.
- Mostrar seção com distribuição das barras, estribos e grampos; indicar a correspondência entre seção e vistas longitudinais.
- Apresentar duas vistas longitudinais complementares, com dimensões, arranques, continuidade, emendas e ancoragens conforme a geometria efetiva.
- Identificar trechos de distribuição de estribos e transições de espaçamento, quando existentes.
- Posicionar as formas das barras junto ao detalhe, com marca, quantidade, diâmetro, dimensões de fabricação e comprimento desenvolvido.
- Distinguir cotas geométricas, cotas das formas de fabricação e comprimento pelo eixo; explicitar convenções e escalas de cada vista.
- Usar hierarquia de linhas, textos e preenchimentos legíveis na impressão; cores de edição e seleção não serão a única forma de distinguir informações.
- Permitir ajustes de apresentação, posição de textos e escalas sem alterar silenciosamente a geometria de engenharia.
- Manter o detalhe 2D na área central do Conceito A e o pilar armado em 3D ao lado; selecionar uma marca deverá localizar suas ocorrências nas duas representações.
- Gerar desenho, quantitativos e IFC a partir das mesmas barras paramétricas; atualizar as saídas quando a geometria mudar.

Casos de aceitação a desenvolver: lance simples, continuidade entre lances, mudança de seção, emendas, distribuição variável de estribos e seção não retangular. Conferir correspondência de barras entre as vistas, comprimentos, marcas e ausência de sobreposição de textos em diferentes escalas.

Esta referência entra no desenho do módulo desde a especificação; sua implementação completa permanece na expansão de pilares. O primeiro marco viga–pilar deve permitir conferir seção e vistas do trecho de pilar, sem presumir dimensionamento completo de pilares.

## 5. Visualizador — referência Trimble Connect
### 5.1 Objetivo de experiência
Buscar fluidez, clareza espacial e precisão de inspeção comparáveis à referência. A igualdade de desempenho não é pressuposta: depende do motor, hardware e composição dos modelos e será medida.

Recursos prioritários:
- Órbita com pivô previsível, pan, zoom em direção ao cursor e enquadramento da seleção.
- Vistas ortogonais e perspectiva, transições curtas e opção de reduzir animações.
- Cubo de orientação, eixos e retorno à vista anterior.
- Ocultar, isolar, transparência, filtros por pavimento e tipo de objeto.
- Planos de corte e caixa de seção, com manipulação direta.
- Seleção de barras pequenas e sobrepostas, inclusive após cortes.
- Medições com capturas geométricas; distinguir medição visual de geometria exata.
- Vistas salvas com câmera, cortes e visibilidade.
- Referências IFC com origem e transformação controladas.
- Fundo claro, arestas legíveis e sombreamento discreto; qualidade visual não dependerá de sombras pesadas.

### 5.2 Estratégia de desempenho a comprovar
- Renderização na GPU e cálculos/importações fora da thread de interação.
- Atualizações incrementais; alterar uma barra não reconstrói o edifício inteiro.
- Instanciamento e agrupamento de geometria repetida sem perder a identificação individual.
- Índice espacial para seleção e descarte de objetos fora da vista.
- Níveis de detalhe para barras e elementos distantes.
- Qualidade adaptativa durante a navegação, restaurada quando a câmera para.
- Importação progressiva, cache versionado e possibilidade de cancelar operações longas.
- Separar dados exatos de engenharia das malhas usadas para desenhar.

Não decidir o motor apenas por uma imagem bonita ou por um exemplo pequeno.

### 5.3 Caminhos técnicos
**Hipótese preferencial:** visualizador próprio integrado ao modelo do Estructo, usando biblioteca gráfica avaliada por protótipo. Permite projetar edição paramétrica, funcionamento local e sincronização com o CAD.

**Alternativa a avaliar:** incorporar o visualizador oficial Trimble Connect. A documentação oferece integração e comunicação por API. Antes de escolhê-la, verificar licença aplicável, autenticação, rede, hospedagem dos modelos, capacidade de atualização geométrica e seleção de barras, além da integração desktop. Não presumir que incorporar um visualizador oferece um editor de armaduras.

A seleção entre solução nativa, solução web embutida ou integração externa ficará registrada em uma decisão de arquitetura após o ensaio comparativo.

### 5.4 Ensaios e metas provisórias
Conjuntos de ensaio: ligação isolada; pavimento; edifício; modelos federados. Criar cargas sintéticas com aproximadamente 1 mil, 10 mil e 100 mil barras, registrando segmentos, triângulos, objetos e transparências. Quantidade de barras isoladamente não descreve a complexidade.

Medir na mesma máquina e resolução:
- Tempo até primeira imagem e até interação.
- Tempo de quadro mediano e percentis 95/99 durante um percurso repetível.
- Latência de seleção, corte e atualização de uma barra.
- Memória RAM/VRAM e comportamento ao carregar e descarregar modelos.
- Qualidade geométrica em aproximações e estabilidade em coordenadas grandes.

Meta inicial de investigação: navegação próxima de 60 quadros/s no conjunto intermediário e resposta visual à seleção próxima de 100 ms. Esses números são objetivos provisórios, dependentes da definição do hardware de referência. Registrar quedas e travamentos; não usar só a média de FPS.

A comparação com Trimble será feita quando houver o mesmo modelo acessível nos dois ambientes e acesso autorizado ao produto. Não há benchmark realizado nesta etapa.

## 6. Modelo geométrico único
### 6.1 Elementos estruturais
Representar edifícios, níveis, eixos, materiais, seções, vigas, pilares, lajes, aberturas, fundações e vínculos com identificadores persistentes.

O modelo físico representa a construção. O modelo analítico representa idealizações de cálculo. Ambos se relacionam explicitamente, mas não compartilham obrigatoriamente os mesmos eixos, nós e discretização.

### 6.2 Barras de armadura
Cada ocorrência de barra terá:
- Identificador, marca, material, diâmetro nominal e elemento hospedeiro.
- Curva espacial por segmentos retos e arcos, com orientação e continuidade.
- Raios, ângulos e convenção explícita para raio interno ou raio do eixo.
- Ganchos, dobras, emendas, ancoragens e eventuais conectores.
- Posição, cobrimento e relações de espaçamento.
- Grupo paramétrico de distribuição, mantendo acesso às ocorrências individuais.
- Comprimento desenvolvido derivado da curva exata e massa segundo critérios documentados.

A malha cilíndrica de exibição deriva dessa geometria. Comprimentos e quantitativos não serão extraídos de uma malha simplificada.

### 6.3 Coerência e verificações geométricas
- Cortes e elevações derivados dos mesmos objetos do 3D.
- Atualização de marcas, tabelas e desenhos após edição.
- Identificação de autointerseções, trechos inválidos, barras fora do hospedeiro e interferências.
- Checagem de cobrimento e espaçamento com critérios explícitos e tolerâncias documentadas.
- Separação entre geometria válida, regra construtiva atendida e dimensionamento aprovado.
- Regras normativas versionadas por projeto; limites não serão inferidos das imagens.
- Protensão terá objetos próprios para tendões, bainhas e ancoragens; não será tratada como simples barra passiva.

## 7. Interoperabilidade IFC
### 7.1 Escopo inicial
- Exportar um conjunto pequeno de concreto e armaduras com semântica adequada.
- Preservar pavimento, material, identificação e vínculo com os elementos de origem.
- Usar entidades específicas como IfcReinforcingBar quando suportadas pelo esquema escolhido.
- Definir o esquema e perfil de troca por compatibilidade comprovada, sem prometer todas as versões IFC.
- Controlar unidades, posicionamento local/global e georreferenciamento.
- Validar esquema, geometria e propriedades em etapas distintas.

### 7.2 Importação e federação
Começar por referências IFC para inspeção, alinhamento e compatibilização. Converter IFC em elementos nativos editáveis será uma capacidade posterior, com mapeamento e relatório das limitações. Não prometer ida e volta sem perdas.

Objetos externos mantêm sua origem identificada. Mudanças em uma referência devem gerar comparação de revisão, sem substituir silenciosamente elementos do projeto.

### 7.3 Critérios de aceite
- Arquivo abre em visualizador independente.
- Contagem de elementos e barras confere com o modelo de origem.
- Posições, diâmetros, curvas, identificação e unidades são comparados automaticamente dentro de tolerâncias definidas.
- Comparar comprimentos e propriedades, além da aparência.
- Relatar representações convertidas, propriedades omitidas e objetos sem suporte.
- Manter arquivos de referência e relatórios de exportação como regressão.
- Usar o Trimble Connect como um dos verificadores visuais quando disponível; manter também validação automatizada independente.

## 8. Reaproveitamento dos projetos existentes
Levantamento preliminar baseado na inspeção da sessão; ainda sem auditoria funcional integral.

| Projeto | Componentes candidatos |
|---|---|
| FNSvigas / VigaCalc | Análise de vigas, dimensionamento, detalhamento e DXF |
| SapCalc / SapataCalc | Sapatas, contato, recalques, armaduras, importação e memoriais |
| FundaCalc | Estacas, sondagens e verificações geotécnicas |
| Nokkentved | Leitura de esforços, reações e processamento em lote |
| BlocoCalc e variantes | Blocos, contratos de dados e experiência desktop/3D |
| CalcPunc | Punção, geometria, detalhamento e exportadores |
| MuroCalc | Contenções, edição geométrica, 3D e IFC |
| ProCalc | Conteúdo e maturidade ainda precisam de inventário |

Para cada componente: registrar origem, versão, dependências, domínio de validade, convenções de sinais e unidades, testes e divergências entre cópias. Não escolher automaticamente a pasta com nome de versão mais recente.

Priorizar adaptação dos motores existentes por contratos explícitos. Reescrever apenas o necessário para integração, correção ou desempenho demonstrado. Preservar os programas de origem e seus casos de referência.

## 9. Arquitetura proposta
Organização lógica, sem fixar ainda a estrutura definitiva de pastas:

- **Modelo de domínio:** objetos, materiais, unidades, identificadores e revisões.
- **Geometria:** curvas, sólidos, transformações e consultas espaciais.
- **Aplicação:** comandos, transações, seleção e desfazer/refazer.
- **Motores:** análise, dimensionamento e regras de engenharia.
- **Adaptadores:** reaproveitamento dos projetos existentes e solvers externos.
- **Apresentação:** shell Conceito A, vistas 2D e visualizador 3D.
- **Interoperabilidade:** IFC, DXF e demais formatos com escopo documentado.
- **Persistência:** arquivo versionado, recuperação e migrações.
- **Processamento:** tarefas em segundo plano, progresso, cancelamento e resultados vinculados à revisão de entrada.

Python/PySide6 é uma hipótese inicial apoiada pelo código existente. O backend de renderização será escolhido após a prova de desempenho. Componentes compilados serão considerados para gargalos medidos, preservando contratos e testes.

Salvar geometria, critérios e resultados com versões identificadas. Alterações relevantes tornam os resultados dependentes obsoletos; uma vista 3D atualizada não implica cálculo atualizado.

## 10. Roadmap por entregas verificáveis
As fases abaixo são o mapa geral. Os gates G00–G15 da especificação aprofundada decompõem a frente de análise e documentação em entregas verificáveis, com comparações TQS desde os primeiros casos.

| Fase | Escopo | Aceite principal |
|---|---|---|
| 0 — Inventário | Origens dos motores, cópias, unidades, testes e dados | Mapa de reaproveitamento com riscos e lacunas |
| 1 — Shell Conceito A | Ribbon, árvore, propriedades, layouts e comandos | Mesma interação em modelagem, armaduras e BIM |
| 2 — Prova do visualizador | Navegação, seleção, cortes, transparência e modelos de ensaio | Relatório de qualidade, latência, memória e escolha do motor |
| 3 — Núcleo geométrico | Níveis, elementos, barras, curvas e persistência | Geometria salva/reaberta e quantitativos reproduzíveis |
| 4 — Primeiro marco integrado | Ligação viga–pilar, 2D/3D, barras e IFC | Edição sincronizada e IFC conferido externamente |
| 5 — Modelagem de pavimento | Capturas, lançamento, replicação e referências | Pavimento completo editável sem divergência entre vistas |
| 6 — Vigas integradas | Adaptar motor existente e gerar armaduras rastreáveis | Fluxo geometria → esforços → dimensionamento → detalhe |
| 7 — Análise global | Modelo analítico, cargas, combinações e solver | Casos de referência e rastreabilidade dos resultados |
| 8 — Expansão | Pilares, lajes, fundações e contenções | Validação por módulo e integração entre disciplinas |
| 9 — Protensão | Tendões, etapas, perdas, análise e detalhamento | Casos específicos e compatibilidade com armaduras passivas |
| 10 — Produção | Pranchas, revisões, memoriais, instalador e escala | Fluxos completos, recuperação e regressão de desempenho |

Dependências: 1 e 2 orientam a integração visual; 3 e 2 convergem no marco 4; o modelo analítico deve ser especificado desde 3, mesmo que o solver global venha depois. Auditoria, IFC e desempenho continuam ao longo das fases.

Não há prazo fechado nesta versão. Estimar esforço após o inventário e a prova do visualizador, com capacidade de desenvolvimento e escopo definidos. O produto completo será construído incrementalmente; o primeiro marco não equivale à cobertura dos programas de referência.

## 11. Primeiro marco funcional
**Uma ligação viga–pilar armada, no shell Conceito A, editável em 2D/3D e exportável em IFC.**

Cenário de demonstração:
1. Criar projeto, edifício e pavimento.
2. Inserir pilares e uma viga.
3. Definir concreto, seção e cobrimento.
4. Inserir barras longitudinais e estribos por parâmetros.
5. Editar uma dobra e verificar mudança no 3D, corte, forma e comprimento.
6. Selecionar, ocultar, isolar e cortar a ligação.
7. Desfazer/refazer as alterações.
8. Salvar e reabrir com identificadores e geometria preservados.
9. Exportar IFC, validar e comparar no visualizador independente.
10. Repetir a navegação no modelo de ensaio com muitas ocorrências.

Aceite: nenhuma divergência geométrica conhecida entre as representações; erros de entrada explicados; resultados de cálculo não disponíveis identificados como tal; desempenho medido, com limitações registradas.

## 12. Backlog inicial priorizado
### P0 — Necessário para o primeiro marco
- Inventariar motores e dados de referência.
- Consolidar tokens, ícones e componentes do Conceito A.
- Especificar contratos geométricos e unidades.
- Construir o ensaio comparativo do visualizador.
- Implementar comandos, seleção e persistência básica.
- Implementar barra por segmentos e arcos e distribuição de estribos.
- Gerar cortes, comprimento e visualização da mesma geometria.
- Exportar o IFC mínimo e verificar em ferramenta independente.

### P1 — Após comprovar o marco
- Detalhamento de pilares com seção, duas vistas, níveis e formas de barras, seguindo a referência Eberick dentro do Conceito A.
- Modelagem de pavimento com capturas e replicação.
- Federação IFC, medições e vistas salvas.
- Integração do motor de vigas.
- Detecção geométrica de interferências e relatórios.
- Tabelas e detalhamentos derivados.

### P2 — Expansão
- Análise global, módulos adicionais e protensão.
- Conversão assistida de referências IFC em objetos nativos.
- Pranchas completas, revisões e otimizações de grandes projetos.

## 13. Estratégia de validação
- **Referência principal TQS:** baselines imutáveis por versão, modelo IV/VI, critérios, materiais, rigidezes, malha, cargas, combinações, etapas e opções; comparar geometria, ações, reações, deslocamentos, esforços concomitantes, estabilidade, dimensionamento e detalhamento.
- **Critérios comparativos:** tolerâncias absolutas/relativas por grandeza e tratamento próximo de zero; diferenças acima do aceite bloqueiam o gate até correção ou justificativa revisada e aceita pelo usuário para o escopo. Não há tolerâncias finais nem equivalência já demonstrada nesta etapa.
- **Geometria:** continuidade, arcos, transformações, comprimentos e persistência.
- **Interface:** executar os cenários de trabalho, incluindo desfazer/refazer e seleção entre vistas.
- **Engenharia:** reaproveitar referências verificadas, comparar caminhos independentes e documentar hipóteses.
- **IFC:** esquema, semântica, propriedades, geometria e abertura em terceiros.
- **Desempenho:** repetir percursos e cargas de ensaio no hardware registrado.
- **Regressão:** conservar projetos pequenos reproduzíveis para cada defeito corrigido.

A implementação das regras normativas exige consultar as referências aplicáveis e registrar sua edição. Os READMEs dos projetos existentes não bastam para confirmar conformidade normativa.

## 14. Riscos e decisões pendentes
| Questão | Próxima evidência necessária |
|---|---|
| Fluidez com muitas armaduras | Benchmark do visualizador e comparação de estratégias |
| Diferenças entre versões dos motores | Inventário e execução dos casos de referência |
| Unidades e convenções incompatíveis | Contratos e testes dos adaptadores |
| Realismo consumindo memória excessiva | Medição de instanciamento e níveis de detalhe |
| IFC diferente em cada destinatário | Matriz de compatibilidade com arquivos pequenos |
| Edição de malha perdendo significado | Manter geometria paramétrica como fonte de verdade |
| Escopo muito amplo antes do primeiro resultado | Usar o marco viga–pilar como condição para expansão |

Decisões abertas: backend gráfico, motor CAD 2D, formato de projeto, hardware de referência, esquema IFC inicial e caminho de integração com Trimble. A opção de incorporar Trimble depende de avaliação técnica e das condições de uso aplicáveis.

## 15. Referências técnicas
Fontes consultadas na sessão em 04/11/2026:
- Imagem de detalhamento de pilar no Eberick fornecida pelo usuário, preservada em design/referencias/eberick-detalhamento-pilar-referencia-v01.png; referência visual de organização dos desenhos.
- [Trimble — navegação e controles de câmera](https://help.trimble.com/doc/trimble-connect/trimble-connect/connect-for-windows/working-in-3d/navigation-and-camera-controls)
- [Trimble — vistas, perspectiva e ortogonal](https://help.trimble.com/doc/trimble-connect/trimble-connect/connect-for-browsers-3d-viewer/work-in-3d/adjust-the-3d-model-view)
- [Trimble — extensão do visualizador e Workspace API](https://help.trimble.com/doc/trimble-connect/trimble-connect/connect-for-browsers-3d-viewer/getting-started-in-the-3d-viewer/extend-the-3d-viewer)
- [Trimble — incorporação de componentes](https://developer.trimble.com/docs/connect/guides/embed)
- [Trimble — licenciamento](https://help.trimble.com/doc/trimble-connect/trimble-connect/welcome-to-trimble-connect/connect-licensing)
- [buildingSMART — IfcReinforcingBar](https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/lexical/IfcReinforcingBar.htm)
- [IfcOpenShell — validação](https://docs.ifcopenshell.org/autoapi/ifcopenshell/validate/index.html)

## 16. Histórico e manutenção
| Versão | Data | Alteração |
|---|---|---|
| 0.1 | 04/11/2026 | Direção inicial discutida no chat |
| 0.2 | 04/11/2026 | Planejamento salvo; Conceito A consolidado; armaduras/IFC antecipados; Trimble adotado como referência do visualizador |
| 0.3 | 04/11/2026 | Referência Eberick incorporada ao detalhamento de pilares, com composição das vistas, vínculo 2D/3D e critérios de aceitação |
| 0.4 | 04/11/2026 | TQS definido como referência absoluta e baseline de validação; IV/VI confirmados; análise global/incremental e integração documental aprofundadas em especificação própria; mecânica Revit para plantas e TQS para armaduras |

Atualizar este arquivo quando houver decisão de produto, resultado de benchmark, conclusão de fase ou mudança de escopo. Registrar realizado e planejado separadamente; revisar prioridades a partir das evidências.

