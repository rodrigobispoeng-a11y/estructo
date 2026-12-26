# Formato de dados entre a tela e o cálculo, por elemento (fatia 1: viga biapoiada, 17/11/2026)

Ordem do Eng. Rodrigo (17/11/2026): cada elemento sai de ponta a ponta (lançar → analisar → dimensionar → detalhar →
editar → verificar → prancha → emissão) antes de o escopo crescer. Este arquivo fixa por onde os dados passam, para que
pilares, sapatas e blocos, muro e lajes sigam o mesmo caminho. Nada aqui é Qt: `estructo/` só; a tela lê e escreve
pelos comandos de domínio (desfazer, MCP).

## As cinco etapas e o tipo que passa de uma para a outra

| Etapa | Entrada | Saída | Onde |
|---|---|---|---|
| 1. Modelo | cliques e barra de opções | `Pilar`, `Viga` (+ `CargaAplicada`), no pavimento | `modelo.elementos`, comandos `criar` / `alterar` |
| 2. Análise | `Projeto`, `Edificio`, `pavimento_id` | `AnalysisSnapshot` + resultados por caso + `CombinacaoAnalise` | `vigas.processamento.resolver_grelha` (grelha do pavimento) |
| 3. Esforços do elemento | snapshot, resultados, combinações, `viga_id` | `EsforcoViga` (diagramas M, V, T por combinação, origem SOLVER) | `vigas.leitura.esforco_do_solver` |
| 4. Dimensionamento | `EntradaViga` + `EsforcoViga` + `ParametrosViga` | `ResultadoViga` (flexão, cortante, flechas) e `ArmacaoViga` (barras, estribos) | `vigas.dimensionamento`, `vigas.armacao`, `vigas.servico` |
| 5. Detalhe | `ResultadoViga`, `ArmacaoViga`, nome | `DocumentoDesenho` tipo `armadura_viga` | `aplicacoes.viga_desenho.documento` |

O pacote de um pavimento é `ProcessamentoGrelha` (snapshot, resultados, combinações e `VigaProcessada` por viga); cada
`VigaProcessada` carrega a entrada, o esforço, o dimensionamento, a armação, as flechas, o erro e os avisos, e sabe se
transformar em `ResultadoVigaEdificio` para a Central (`resultado_central`).

## Regras que valem para os próximos elementos

1. **Unidades internas** kN, m, rad (ADR-0001). A tela converte na borda (`unidades.de_interna`), no perfil do
   projeto (tf no perfil TQS).
2. **Sinais** da grelha (convenção das vigas): M = −My (positivo traciona embaixo), V = −Vz, T = Mx, w = −uz.
3. **Origem do esforço** sempre gravada (`DIGITADO`, `IMPORTADO_TQS`, `SOLVER`). Desde a D-401 o SOLVER dimensiona.
4. **Sem armadura fictícia**: o detalhe só existe com a armação calculada; o elemento que não fecha vira aviso com o
   nome dele (Central, origem da frente).
5. **O detalhe é um `DocumentoDesenho`** com `aplicacao = {"tipo", "formato", "escala", "<elemento>_id", "posicoes",
   "objetos"}`; o `aplicacoes.detalhar` compara pela chave (tipo, aplicação, pavimento, nome) e nunca sobrescreve o
   detalhe editado ou verificado (marca «desatualizado»).
6. **Níveis do desenho** pelo nome, que vira a camada do escritório em `saida_folha.categoria_do_nivel` (ferro,
   «na seção», indicação, título, textos de armação, traço-ponto, tracejada TQS).
7. **Ciclo do detalhe**: Gerada → Editada (editor) → Verificada (cadeado) → folha (puxar, `arvore_detalhes`) →
   emissão (`desenho.emitir`, DXF e PDF, revisão na lista).

## Pilares (fatia de 19/11/2026)

| Etapa | Entrada | Saída | Onde |
|---|---|---|---|
| 1. Modelo | `Pilar` com os lances (`sincronizar_lances`), vigas e cargas | — | modelador, comandos `criar` / `alterar` |
| 2. Análise | `Projeto`, `Edificio` | pórtico espacial carregado, casos e combinações do projeto | `analitico.portico`, `cargas`, `transferencia`, `combinacoes` |
| 3. Esforços do elemento | snapshot, resultados, combinações de ELU | `EsforcoPilar` por lance, estação (base, topo) e combinação; N > 0 compressão, kN | `combinacoes.esforcos_de_pilares` |
| 4. Dimensionamento | `EsforcoPilar` + critérios (`opcoes_dos_criterios`) | `{(pilar, lance): ResultadoPilar ou exceção}`, uniformizado entre lances (D-228) | `pilares.processamento.processar` (→ `pilares_do_modelo.dimensionar`) |
| 5. Detalhe | resultados, esforços, critérios do detalhamento | `DocumentoDesenho` «armadura_pilar» no modelo DET-PILARES | `aplicacoes.detalhar(..., pilares=proc)` → `pilares_do_modelo.documentos` |

O pacote é `ProcessamentoPilares` (resultados, esforços, avisos e `PilarProcessado` com um `LanceProcessado` por lance);
a tela guarda um por edifício (`JanelaPrincipal.processamentos_pilares`) e o «Detalhar elementos» usa o dele. Sem o
processamento, o pilar sai com a armação de partida (D-353). Avisos PIL- na Central (`pilares.avisos`).

## Blocos sobre estacas (fatia de 21/11/2026)

| Etapa | Entrada | Saída | Onde |
|---|---|---|---|
| 1. Modelo | `BlocoEstacas` sob os pilares (`modelo.blocos.bloco_sob_pilares`), estacas `contrato.Estaca` | — | modelador, Fundações › Bloco |
| 2. Análise | `Projeto`, `Edificio` | pórtico espacial, casos e combinações (`pilares_do_modelo.portico_resolvido`) | `analitico` |
| 3. Esforços do elemento | snapshot, resultados, combinações ELU e característica | `blocos.cargas.Combinacao` por bloco, esforços girados ao sistema do bloco, pilar pelo nome; N > 0 compressão, kN | `acoes_na_fundacao` → `blocos.processamento.combinacoes_do_bloco` |
| 4. Dimensionamento | `contrato.Bloco` + combinações + critérios efetivos do bloco | `calculo.ResultadoBloco` (reações, G1/G3, treliça B3, nós, ancoragens com a bitola detalhada) e `ArmacaoBloco` | `blocos.processamento.processar` |
| 5. Detalhe | a armação dimensionada | `DocumentoDesenho` «armadura_fundacao» (bloco) no modelo do escritório | `aplicacoes.detalhar(..., blocos=proc)` → `blocos_do_modelo.documentos(proc=)` |

O pacote é `ProcessamentoBlocos` (`BlocoProcessado` por bloco); a tela guarda um por edifício
(`JanelaPrincipal.processamentos_blocos`; Dimensionamento › Fundações › Dimensionar processa sapatas e blocos). Bloco
que não fecha sai com a armação de partida e o aviso diz por quê. Situação pelos avisos BLO- da Central
(`blocos.central.avisos_de_bloco`).

## Testes da fatia

`tests/test_fatia_viga_grelha.py`: esforços contra a conta à mão (viga com molas G7 nas pontas), combinações, armação,
visualizador, janela principal e o fluxo inteiro até a emissão.
`tests/test_fatia_pilar.py`: equilíbrio do pórtico, 2ª ordem local e seção (diagrama retangular) à mão, tabela de
resultados, janela principal e o fluxo do pilar até a emissão.
`tests/test_fatia_bloco.py`: cargas do pórtico no bloco, reações do bloco rígido e ancoragem do tirante à mão, tabela,
janela de resultados e o fluxo do bloco até a emissão.
