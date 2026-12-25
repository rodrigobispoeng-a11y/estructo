# Perfis metálicos: levantamento de escopo (25/12/2026)

Base da frente MET (`docs/roadmap/52-met.md`). Pergunta do Eng. Rodrigo de 25/12/2026: «Dá pra implementar
o dimensionamento de perfis metálicos (dobrados e laminados)?».

**Resposta:** dá. O catálogo de perfis, as treliças, o solver de barras, o vento, as combinações e o molde das calculadoras já existem. O que
falta é o cálculo do aço em si: propriedades completas da seção, as resistências pelas duas normas, as ligações e o desenho. O pórtico do
edifício só conhece concreto, e por isso a barra metálica dentro do edifício é uma etapa própria, depois da calculadora.

**Decisão do Eng. Rodrigo (25/12/2026):** «Implemente o dimensionamento de perfis metálicos, ligações com análises por MEF igual ao idea
statica ou cype connect». Substitui a de 09/11/2026, que deixava os metálicos para depois do software implantado.

## 1. O que já existe e o que falta

| Tema | Na main hoje | Falta |
|---|---|---|
| Catálogo | `estructo/modelo/perfis_metalicos.py`: 351 perfis (88 W e HP, 12 U e 49 cantoneiras Gerdau; 117 U e 85 Ue dobrados). Só medidas, massa e área | Raios, inércias, módulos plásticos, torção, empenamento e centro de cisalhamento; soldados CS, CVS e VS; tubulares; Z e cartola |
| Treliças | `estructo/modelo/trelicas_cobertura.py`: 18 tipos com nós e barras, em perfis reais, no 3D e no IFC. É volumetria, sem cálculo | Cargas, esforços e verificação das barras |
| Análise de barras | Calculadora de elementos finitos (`estructo/mef/`): material aço, pórtico e treliça em 3D, P-Δ e modos, igual ao SAP2000 em 21 comparações (D-2651, D-2658) | Seção de barra só retangular, circular ou T; entram I, U, L, Z e tubo |
| Pórtico e grelha do edifício | Barras de seção qualquer, articulação por ponta, P-Δ e γz | O material é definido só pelo fck (`MaterialAnalitico`): não há aço |
| Vento | NBR 6123:2023 no edifício (arrasto por piso) | Coeficientes de cobertura, pressão interna e sucção local para telhas e terças |
| Cargas de cobertura | Carga por área com tipos de cobertura (D-464) | Área de influência das terças e carga por nó |
| Calculadoras | Janela com esquema em 3D, critérios, memória em PDF e DXF (P.12f) | A tela nova só precisa do conteúdo |
| Programas da família | Busca nos 7 repositórios em 25/12/2026: nenhum dimensiona perfil de aço. Só há perfil metálico como peça de contenção, no MuroCalc e no FundaCalc | Motor novo |

Duas entradas já preveem o assunto sem fazer nada: a etapa «Estruturas metálicas mistas» do processamento global
(`estructo/processamento.py`) e a funcionalidade «Mista aço-concreto» (`estructo/funcionalidades.py`).

## 2. Normas

| Norma | Cobre | Situação |
|---|---|---|
| NBR 8800:2024 | Laminados, soldados e tubulares; ligações; bases de pilar; mistos | Publicada em 02/10/2024, cancela a de 2008; versão corrigida em fevereiro de 2025 [1, 2]. O escritório tem a original, sem a correção (D-3040) |
| NBR 8800:2008 | O mesmo | Cancelada. Só como opção, para comparar com obras antigas e com exemplos de livros |
| NBR 14762:2010 | Perfis formados a frio, inclusive parafusos autoatarraxantes | O escritório tem. Fonte secundária: vigente e confirmada em 11/2023 [3] |
| NBR 6355:2012 | Séries e tolerâncias dos perfis dobrados | **O escritório não tem na pasta de normas** (D-3041) |
| NBR 6123:2023 | Vento | O escritório tem |
| NBR 14323 | Aço e mistos em incêndio (citada em 9.5 da NBR 8800) | Segunda entrega |

A NBR 8800 exclui os formados a frio e a situação de incêndio (item 1.3). São dois motores, com a mesma análise: a NBR 14762 manda usar o
procedimento de análise da NBR 8800 (8.1).

Pontos que mais pesam no cálculo:

- **Compressão (8800, 5.3):** flambagem por flexão, torção e flexo-torção (5.3.5) e largura efetiva dos elementos esbeltos (5.3.4).
- **Flexão (8800, 5.4 e Anexos D e E):** flambagem lateral com torção, da mesa e da alma. O perfil U só vale com a carga no centro de
  cisalhamento ou com a torção impedida (5.4.1.2): a tela tem de perguntar isso.
- **Análise (8800, 4.10):** classes de deslocabilidade em 1,10 e 1,40; força nocional de 0,3 %; 80 % da rigidez na média
  deslocabilidade. São regras diferentes das do γz do concreto e precisam de ADR para o edifício com as duas coisas.
- **Dobrados (14762, 8.4):** três métodos: largura efetiva, seção efetiva e resistência direta (Anexo C). O terceiro pede a força crítica
  local, distorcional e global da seção, que se obtém por faixas finitas.
- **Terças (14762, Anexo F):** telha presa na mesa tracionada, caso da sucção do vento.

## 3. Como os outros programas tratam

| Programa | Laminado e soldado | Formado a frio | Como mostra |
|---|---|---|---|
| TQS MetalCheck | NBR 8800:2008 ou 2024, à escolha no critério «Norma» da instalação do escritório; viga, viga mista, pilar e pilar misto [4] | Não achei na documentação nem nos catálogos: só I, H e U laminado | Calculadora de barra isolada, ou ligado ao edifício com os esforços do pórtico. Barra de aproveitamento por verificação, conta aberta ao clicar, pré-dimensionamento e relatório |
| TQS Steel (antigo, com o Mix) | Projeto de revisão da NBR 8800, de 2006 | NBR 14762:2001 | Importava o modelo, calculava e devolvia o perfil trocado |
| Dlubal RFEM e RSTAB | NBR 8800:2008 no módulo RF-STEEL NBR [5]; no RFEM 6 a página consultada não cita a norma brasileira [6] | EN 1993-1-3 e AISI S100-16 [6]; NBR 14762 não citada | Aproveitamento desenhado sobre as barras, tabela por estado-limite e fórmulas com o item da norma |
| SCIA Engineer | NBR 8800, com ligações e incêndio, sem mistos para a NBR [7, 8] | NBR 14762, com incêndio [7] | Aproveitamento em cores no modelo, otimização da seção, relatório resumido ou detalhado [9] |
| CYPE 3D | A edição da NBR 8800 não foi confirmada | NBR 14762:2010 [10] | Referência escolhida pelo Eng. Rodrigo; as telas serão estudadas em cada etapa |

Páginas de fabricante, sem abrir os programas. A do SCIA não informa a edição da NBR 8800.

**Onde queremos chegar:** a verificação e a apresentação desse tipo de programa (aproveitamento em cores, barra por verificação, conta
aberta com o item da norma, escolha do perfil mais leve), ligadas ao edifício de concreto do Estructo, com as ligações por elementos finitos
da seção 3.1. **Onde não queremos chegar agora:** um programa geral de aço com qualquer norma do mundo.

### 3.1 Ligações por elementos finitos

É o que fazem o IDEA StatiCa [13] e o CYPE Connect [14]. O segundo usa o motor OpenSees, faz análise de tensões, rigidez à rotação e flambagem, e
monta a ligação com barras do nó, chapas, cortes, parafusos, soldas e chumbadores [15]. O caminho aqui, item a item:

| Peça | Como o IDEA StatiCa modela [13] | No Estructo |
|---|---|---|
| Chapas | Casca de quatro nós, escoamento de von Mises em cinco camadas, patamar com inclinação E/1000 | A casca elástica já existe em `estructo/mef/`; falta a parte plástica |
| Critério | Deformação plástica até 5 % | O mesmo |
| Parafuso | Mola não linear na tração; no corte, comprime o furo; tração e corte juntos | Novo |
| Solda | Ligação rígida entre bordas, conservadora, ou elemento equivalente com redistribuição | Novo; começa pelo segundo, que dá a força por comprimento |
| Contato | Penalidade | Novo |
| Chumbador e concreto | Bloco como apoio só à compressão | O apoio elástico existe; falta soltar na tração |
| Flambagem | Autovalor; multiplicador de 15 para as chapas que unem as barras e cerca de 3 para as de rigidez | A matriz geométrica das áreas existe (P-Δ) |
| Rigidez | Curva momento × rotação menos a das barras | Alimenta a articulação por ponta do pórtico |

A análise dá as forças; quem aprova parafuso, solda e chapa é a NBR 8800. Na página consultada do IDEA StatiCa a norma brasileira não aparece
entre as verificações, e aqui ela é o padrão. O OpenSees não entra: a licença dele não foi conferida para uso comercial, e o solver próprio cobre o que falta.

### 3.2 Edifício metálico

Pedido do Eng. Rodrigo (25/12/2026): ao marcar nos Dados do edifício que a estrutura é metálica, só as ferramentas de estrutura metálica ficam
habilitadas, com pilares, vigas e as demais em perfis de aço. A referência de uso é o CYPE 3D, e a das ligações, o CYPE Connect. O campo «Tipo
de estrutura» já existe (`Edificio.tipo_estrutura`, feito para o pré-moldado) e ganha a opção «Metálica».

Leitura adotada: ficam ligados o lançamento de barras em perfil, a cobertura, as ligações, as cargas, o vento, os eixos e as fundações, porque o
prédio metálico também se apoia em bloco ou sapata de concreto. Saem vigas, pilares e escadas de concreto e a armadura deles. As lajes ficam só
para receber e distribuir carga até a laje mista chegar.

## 4. Como validar

| Parte | Oráculo |
|---|---|
| Propriedades da seção | Tabelas do TQS (107 Gerdau, 68 Arcelor, 122 CS, 132 CVS e 174 VS, com área, inércias e módulos) e dos fabricantes; seção fechada à mão. O rótulo «mm» do raio de giração nesses arquivos está errado: o valor é em cm |
| Laminados e soldados | MetalCheck, nas edições 2008 e 2024, no notebook, mais exemplos de livro |
| Dobrados | Sem oráculo no TQS (D-3042): exemplo de livro ou manual, conta à mão e, para a força crítica, os casos publicados do CUFSM |
| Esforços | Solver já conferido com o SAP2000 |
| Ligações | Exemplo de livro e conta à mão pelos itens 6 e 5.7 da NBR 8800; casos publicados de verificação do IDEA StatiCa |

Pela regra 21 o padrão é o do TQS onde ele existe. Nos dobrados não há TQS para copiar, e as escolhas vão ao Eng. Rodrigo.

Dependências: nenhuma nova é necessária. As faixas finitas cabem em numpy e scipy. O pacote `pycufsm` (AFL-3.0) está em fase alfa [11] e o
`sectionproperties` é MIT [12]; se úteis, só como conferência nos testes, com registro em `docs/inventario/LICENCAS.md`.

## 5. O que se ganha em cada etapa

1. **Calculadora de laminados e soldados:** barra isolada (viga, pilar, tirante, terça), aproveitamento por verificação, perfil mais leve que
   passa e memória em PDF.
2. **Dobrados na mesma janela:** U, Ue, Z e cartola, com terça sob telha e sucção.
3. **Ligações por elementos finitos:** tensões e deformação plástica nas chapas, força em cada parafuso e solda, rigidez da ligação e
   flambagem das chapas; modelos prontos de chapa de topo, cantoneira de alma, nó de treliça e placa de base com chumbador.
4. **Cobertura:** a treliça que hoje é só desenho passa a ter cargas, vento, esforços e verificação, e entrega a reação aos pilares de concreto.
5. **Edifício metálico:** tipo de estrutura «Metálica», com viga e pilar em perfil no modelador, no pórtico e no processamento global.
6. **Pranchas:** planta da estrutura metálica, detalhes e lista de material em kg.
7. **Segunda entrega:** viga, pilar e laje mistos, incêndio, vibração de piso e fadiga.

As etapas 1 a 3 não tocam no edifício e podem andar em paralelo.

## 6. Riscos

- **Exemplos resolvidos pela edição de 2024 são raros.** O MetalCheck cobre viga e pilar I; U, cantoneira e tubo pedem conta à mão.
- **Estabilidade do edifício misto** (concreto com cobertura ou pavimento metálico): duas normas com critérios diferentes. Por isso o ADR
  antes da etapa 5.
- **Catálogo:** as mesas inclinadas do U laminado e os raios de dobra mudam as propriedades. O valor publicado prevalece sobre o calculado,
  como já é com a massa (D-3043).

## 7. Referências (consultadas em 25/12/2026)

1. ABECE, https://site.abece.com.br/em-vigor-a-nova-nbr-8800/
2. ABECE, https://site.abece.com.br/nbr-8800-tem-versao-corrigida-publicada/
3. https://buscadorsinapi.com.br/normas/nbr-14762-dimensionamento-de-estruturas-de-aco-constituidas-por-perfis-formados-a-frio
4. TQS Docs, MetalCheck, https://docs.tqs.com.br/Docs/PrintAllReport/990689351?language=pt-BR (a página cita só a edição de 2008); critério
   «Norma» lido em `SUPORTE\NGE\MAPAS\METALCHECK.XML` da instalação do escritório
5. https://www.dlubal.com/en/products/rfem-and-rstab-add-on-modules/steel-and-aluminum-structures/rf-steel-nbr
6. https://www.dlubal.com/en/products/add-ons-for-rfem-6-and-rstab-9/design/steel-design/steel-design-features
7. https://www.scia.net/node/8073
8. https://www.scia.net/en/scia-engineer/fact-sheets/design-codes/nbr-code-scia-engineer
9. https://www.scia.net/en/scia-engineer/fact-sheets/steel-design/sciadsteel-steel-design
10. https://info.cype.com/en/new-feature/code-implementation-abnt-nbr-147622010-brazil/
11. https://pypi.org/project/pycufsm/0.1.1/
12. https://pypi.org/project/sectionproperties/
13. IDEA StatiCa, https://www.ideastatica.com/support-center/general-theoretical-background
14. CYPE Connect, https://info.cype.com/en/product/cype-connect/
15. CYPE Connect, aba Modelo, https://info.cype.com/en/product/cype-connect-model-tab/
16. NBR 8800:2024 e NBR 14762:2010, exemplares do escritório, fora do repositório: aqui só números de item e resumos
