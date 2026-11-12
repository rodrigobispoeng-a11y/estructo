# Meta de equivalência: TQS Pleno

**09/11/2026 • Pedido do Eng. Rodrigo • PLANEJAMENTO 1.3**

Decisão do Eng. Rodrigo em 09/11/2026: **o Estructo será equivalente ao TQS Pleno em limitações e
recursos disponíveis.** Esta tabela é a referência de comparação. Cada linha diz:

- o que o pacote Pleno oferece;
- o que o Estructo precisa ter para ser equivalente;
- em que gate isso entra;
- a situação hoje.

## Fonte e leitura

- **Fonte:** tabela pública "Pacotes dos Sistemas TQS — Versão 26", em
  `tqs.com.br/arquivos/RESTRIC_Pacotes.htm`, lida em 08/11/2026. A cópia em PDF enviada pelo Eng.
  Rodrigo fica na pasta privada do projeto (`/mnt/project-files/estructo/privado/TQS-PACOTES-V26.pdf`).
  A coluna usada é a do **TQS Pleno**. A do TQS Advanced aparece só quando é diferente.
- **Como a meta é lida:**
  - **Limite numérico** do Pleno (pavimentos, pilares, nós, etc.) é **capacidade mínima**. O Estructo
    tem de aguentar pelo menos esse tamanho, com o desempenho do PLANEJAMENTO 1.2, e não ganha um teto
    artificial.
  - **Recurso marcado ✓** no Pleno entra no escopo final.
  - **Recurso marcado ✗** no Pleno (só no Advanced ou em outro pacote) fica **além da meta**. Pode
    entrar depois, mas não bloqueia a equivalência.
  - **"Opcional"** é um módulo pago à parte no TQS. No Estructo vira funcionalidade opcional
    (`estructo.funcionalidades`, D.2B.6).
- **A versão de comparação continua a V22 plena** (baseline principal, decisão de 05/11/2026). Esta
  tabela é da V26. Onde um recurso não existir na V22, ele fica sem baseline numérica até haver outra
  fonte; isso não muda a meta.
- **Equivalência se demonstra caso a caso** (CLAUDE.md, PLANEJAMENTO 19). Nenhuma linha "✓ no Estructo"
  vale sem o caso de validação correspondente.

Legenda da coluna Situação:
- **feito:** existe e tem teste;
- **modelo:** o dado existe no modelo físico, mas o cálculo ainda não;
- **planejado:** tem gate;
- **novo:** entra no planejamento agora;
- **n/a:** não se aplica.

## 1. Geral e análise (pórtico, grelha, vento, combinações)

| Recurso | TQS Pleno | Meta do Estructo | Gate | Situação |
|---|---|---|---|---|
| Sistema operacional | Windows 11 (64 bits) | Windows 11 (64 bits) | — | feito (decisão D-05) |
| OpenGL mínimo | 3.3 | Definido pelo ADR-0005 (renderer) | G02 | planejado |
| Internet para instalar licença, processar esforços e gerar detalhamentos | Sim | Decisão comercial de licenciamento (fora da engenharia) | — | n/a |
| Norma de concreto moldado in loco | ABNT NBR 6118 | NBR 6118:2023 + Emenda 1:2026, perfil 2014 para validar | G00 | feito (perfis) |
| Análise, dimensionamento e desenho automático | ✓ | ✓ | G04–G11A | planejado |
| Máximo de pavimentos | 80 (Advanced: 200) | ≥ 80 | G01/G02 | novo: medir no H.5 e no G02 |
| Área em planta do pavimento e área total do edifício | sem limite | sem limite declarado | — | feito (não há limite no modelo) |
| Modelo VI | ✓ | ✓ | G08 | planejado |
| Modelo IV | ✓ | ✓ | G07 | planejado |
| fck máximo (vigas e lajes) | 500 kgf/cm² (≈ 49,0 MPa) | ≥ 49,0 MPa | G10 | novo |
| fck máximo dos pilares | 900 kgf/cm² (≈ 88,3 MPa) | ≥ 88,3 MPa (NBR 6118, grupo II até C90) | G10 | novo |
| Geração e cálculo (grelha) | MIX/TQS | Gerador próprio (MODELO-ANALITICO, K.2–K.4) e solver do ADR do G04 | G04/G05 | planejado |
| Limite de nós (grelha) | 32 000 | ≥ 32 000 | G04/G05 | novo: caso de desempenho |
| Flecha por grelha não linear | ✓ | ✓ | G05/G09 | planejado (flechas) |
| Análise dinâmica (modos e frequências), na grelha e no pórtico | ✓ | ✓ | G14 | planejado |
| Geração e cálculo (pórtico) | MIX/TQS | idem | G04/G05 | planejado |
| Limite de nós (pórtico) | 32 000 | ≥ 32 000 | G04 | novo: caso de desempenho |
| Análise linear e γz | ✓ | ✓ | G09 | planejado |
| Não linear geométrica (P-Δ) | ✓ | ✓ | G09 | planejado |
| Análise de conforto | ✓ | ✓ (ELS de vibração) | G14 | novo |
| Pórtico não linear físico e geométrico (NLFG) | ✓ | ✓ | G09/G13 | planejado |
| Análise sísmica | Opcional | Funcionalidade opcional | G14 | planejado |
| Dinâmica com vento sintético | ✓ | ✓ | G14 | planejado |
| Efeito incremental de cargas | ✓ | ✓ | G12 | planejado |
| Fluência e retração na análise | ✗ (só Advanced) | além da meta | G13 | planejado, não bloqueia |
| Discretização dos pilares em malha (pilar-parede) | ✓ | ✓ (`Pilar.pilar_parede` "Discretizado") | G05/G08 | modelo |
| Definição de cargas | ✓ | ✓ | G05 (K.4) | planejado |
| Carregamentos adicionais e empuxo | ✓ | ✓ | G05 | novo (empuxo) |
| Carregamentos de temperatura e retração | ✓ | ✓ (`Viga.temperatura`, `Viga.retracao`) | G05 | modelo |
| Geração automática de combinações | ✓ | ✓ | G06 | planejado |
| Editar regras de combinações | ✓ | ✓ | G06 | planejado |
| Incêndio: método tabular e analítico de pilares | ✓ | ✓ (NBR 15200) | G10 | planejado (dados de incêndio já no projeto) |
| Forças de túnel de vento | ✓ | ✓ (importação, PLANEJAMENTO 6.4) | G05 | planejado |

## 2. Fundações, pilares, vigas e lajes

| Recurso | TQS Pleno | Meta do Estructo | Gate | Situação |
|---|---|---|---|---|
| Máximo de elementos de fundação | 600 | ≥ 600 | G10/G13 | novo |
| Estacas por bloco | sem limite | sem limite | G10 | planejado (motor do Nokkentved) |
| Bloco poligonal e estacas em qualquer posição | ✓ | ✓ | G10 | planejado |
| Sapata com geometria poligonal em planta | ✓ | ✓ | G10 | planejado (motor do SapCalc) |
| Solicitação vertical máxima nas fundações | sem limite | sem limite | — | — |
| Radier estaqueado (sem detalhamento automático) | ✓ | ✓, sem detalhamento | G13 | novo |
| Máximo de pilares por edifício | 600 (Advanced: 1000) | ≥ 600 | G02 | novo: medir no G02 |
| Máximo de lances por pilar | 80 | ≥ 80 (= pavimentos) | G01 | modelo (`Pilar.lances` sem limite) |
| Seção poligonal qualquer | ✓ | ✓ | G05/G10 | modelo: falta a geometria da seção (MODELO-ANALITICO 11) |
| Seção retangular, L, U e circular | ✓ | ✓ | G05/G10 | modelo: retangular pronta; L, U e circular precisam do campo novo |
| Pontos de armadura longitudinal | sem limite | sem limite | G10A | planejado |
| Processamento e desenho do arranque em separado | ✓ | ✓ | G10A | novo |
| Pilar nascendo em pilar ou fundação | ✓ | ✓ | G01 | feito (modelo, `nasce_em`) |
| Pilar nascendo em laje (restrito ao Modelo VI) | ✓ | ✓ no Modelo VI; no IV é carga na grelha com aviso (MODELO-ANALITICO, Q5) | G07/G08 | modelo |
| Efeito localizado em pilar-parede | ✓ | ✓ | G10 | planejado |
| 2ª ordem local, λ1 ≤ λ ≤ 90: curvatura e rigidez κ aproximadas | ✓ | ✓ (NBR 6118, 15.8.3.3.2 e 15.8.3.3.3) | G10 | planejado |
| 2ª ordem local, 90 < λ ≤ 140: pilar-padrão acoplado ao diagrama M, N, 1/r | ✓ | ✓ (15.8.3.3.4) | G10 | planejado |
| 2ª ordem local, 140 < λ ≤ 200: método geral | ✓ | ✓ (15.8.3.2) | G10 | planejado |
| Curva de interação | ✓ | ✓ | G10 | planejado |
| Máximo de vigas por pavimento | 600 | ≥ 600 | G02/G05A | novo: medir |
| Máximo de apoios por viga | 21 | ≥ 21 | G01 | modelo (`Viga.apoios` sem limite) |
| Variação de seção no mesmo vão | ✓ | ✓ | G05/G10 | novo (o modelo tem uma seção por viga) |
| Altura máxima de viga | sem limite | sem limite | — | — |
| Viga em flexão composta | ✓ | ✓ | G10 | planejado (P13) |
| Lajes e vigas protendidas | Opcional | Funcionalidade opcional (`protensao`) | G13 | planejado (motor do FNSvigas) |
| Máximo de lajes por pavimento | 1000 | ≥ 1000 | G02/G05A | novo: medir |
| Detalhamento de armaduras com alternância | ✓ | ✓ | G10A | planejado |
| Lajes planas sem vigas (cogumelo) | ✓ | ✓ (punção: motor do CalcPunc) | G07/G10L | planejado |
| Lajes maciças: esforços por faixa, dimensionamento e detalhamento de positivos e negativos | ✓ | ✓ (PLANEJAMENTO 11.6) | G10L | planejado (fase L) |
| Só edição de desenho de lajes protendidas | Opcional | (dentro da funcionalidade de protensão) | G13 | planejado |
| Lajes treliçadas: dimensionamento e desenho | ✓ | ✓ (`TIPOS_LAJE` já tem "Treliçada") | G10L | modelo |
| Laje em flexão composta | ✓ | ✓ | G10 | planejado |

## 3. Elementos especiais, desenho e compatibilidade

| Recurso | TQS Pleno | Meta do Estructo | Gate | Situação |
|---|---|---|---|---|
| Escada integrada ao edifício: dimensionamento, detalhamento e desenho | ✓ | ✓ | G10A | novo |
| Elementos inclinados | ✓ | ✓ (`Pilar.inclinado`; viga em rampa) | G05 | modelo (pilar) |
| Reservatórios: dimensionamento e detalhamento | ✓ | ✓ (catálogo de reservatórios, PLANEJAMENTO 4.4) | G10A | planejado |
| Blocos de transição | ✓ | ✓ | G10A | novo |
| Perfis metálicos e mistos | ✓ | Atualização futura, depois do software implantado (decisão de 09/11/2026), junto com estruturas de madeira | — | além da meta da primeira versão |
| Modelos BIM e 3D | ✓ | ✓ (IFC4, 3D) | G02/G03/G15 | planejado |
| Limite de tamanho de DWG e tarja de versão acadêmica | — | — | — | n/a |
| Grava DXF | ✓ | ✓ (DXF e DWG, D-04) | G03 | planejado |
| Cortes com profundidade | ✓ | ✓ | G03/G11A | planejado |
| Limite de posições de ferro por planta e por desenho | sem limite | sem limite | G10A | planejado |
| Calculadoras isoladas para moldados in loco | ✓ | ✓ (apps da família como módulos, PLANEJAMENTO 9) | G10 | planejado |
| Editor gráfico de armação genérica | ✓ | ✓ (editor de armaduras, PLANEJAMENTO 11) | G03/G10A | planejado |
| AGC&DP (desenho paramétrico) e telas soldadas | ✓ | ✓ | G10A | novo (telas soldadas) |
| Menus simplificados e edição simplificada de critérios | não (o Pleno tem tudo completo) | Interface completa; o modo simplificado não é meta | — | n/a |
| Compatibilidade de arquivos entre pacotes TQS | — | Importação documentada do TQS (G04T) | G04T | planejado |

## 4. Interação solo-estrutura simplificada (SISEs), coluna Pleno

| Recurso | TQS Pleno | Meta do Estructo | Gate | Situação |
|---|---|---|---|---|
| Sapata isolada | ✓ | ✓ | G13 | novo (SSI) |
| Capacidade de carga e critério CRV da sapata isolada | SPT; VP-EP | SPT; valores padronizados ou ensaio de placa | G13 | novo |
| Área máxima da base da sapata isolada | 12 m² | ≥ 12 m² | G13 | novo |
| Sapata associada | ✓, ≤ 10 SRCR; base ≤ 30 m² | ✓, ≥ 10 SRCR; ≥ 30 m² | G13 | novo |
| Radier e radier estaqueado na interação | ✗ | além da meta | — | não bloqueia |
| Estacas no radier estaqueado | 50 | (sem SISE no Pleno) | — | — |
| Tubulão isolado | ✓, fuste Ø ≤ 80 cm, base Ø ≤ 120 cm; SPT; CRV VP-EP; CRH SPTm | ✓, com os mesmos domínios como mínimo | G13 | novo |
| Estaca circular ou quadrada | ✓, Aoki-Velloso (capacidade e CRV); CRH SPTm | ✓ | G13 | novo |
| Dimensões das estacas | pequeno diâmetro Ø ≤ 60 cm; demais Ø e Q ≤ 60 cm | ≥ esses domínios | G13 | novo |
| Carga máxima na estaca | 50 tf | ≥ 50 tf (490 kN) | G13 | novo |
| Estaca inclinada | ✗ | além da meta | — | não bloqueia |
| Estaca barrete | ✗ | além da meta | — | não bloqueia |
| Viga entre elementos e viga nos elementos | ✓ | ✓ | G13 | novo |

Legenda do TQS:
- **SRCR:** sapata retangular, região contígua retangular;
- **VP-EP:** valores padronizados ou ensaio de placa;
- **CRV e CRH:** coeficientes de reação vertical e horizontal;
- **SPTm:** SPT com coeficiente "m" de proporcionalidade.

## 5. Fora do Pleno (outros pacotes TQS)

Estes pacotes são vendidos à parte e **não fazem parte da meta**:
- Alvest (alvenaria estrutural);
- Paredes de Concreto;
- PREO (pré-moldados);
- Edificação Gráfica e os pacotes educacionais.

A coluna Pleno só registra que o Pleno é compatível com o Alvest.

## Consequências no planejamento

- **Escopo final:** esta tabela substitui a lista solta de recursos como critério de "completo". O
  escopo inicial (vigas, pilares e lajes maciças, decisão de 05/11/2026) não muda. É o primeiro passo
  em direção a ela.
- **Capacidade:** os limites de tamanho (80 pavimentos, 600 pilares, 600 vigas e 1000 lajes por
  pavimento, 32 000 nós) entram como casos de desempenho no G02 (visualização), no G05A (modelador)
  e no G04/G05 (solver e gerador). O edifício sintético do H.5 (10 pavimentos) é o primeiro passo.
- **Recursos novos para o planejamento**, que antes não tinham gate:
  - análise de conforto;
  - empuxo;
  - variação de seção no vão;
  - arranque em separado;
  - escada;
  - blocos de transição;
  - telas soldadas;
  - radier estaqueado sem detalhamento;
  - interação solo-estrutura simplificada (SISEs).
- **Além da meta:** pilares e vigas metálicos e pilares mistos (decisão de 09/11/2026: atualização futura, depois do software implantado, junto com estruturas de madeira), fluência e retração na análise (Advanced), estaca inclinada, estaca barrete e radier
  na interação solo-estrutura continuam possíveis, mas não bloqueiam a equivalência.
