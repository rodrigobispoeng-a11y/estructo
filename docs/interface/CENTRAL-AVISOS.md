# Central de avisos e erros — contrato para as frentes (P.13)

Regra do Eng. Rodrigo (13/11/2026 14h22, Cuiabá), para o app todo:

- **Erro grave** bloqueia o processamento global. São os erros de consistência do modelo, como laje sem viga de
  apoio (C-03), viga solta no espaço (C-04), pilar sem apoio (C-05) e escada não apoiada (C-09 a C-11). O elemento fica
  lançado, com marcador na planta.
- **Erro** e **aviso** aparecem depois do processamento, numa lista única, a Central, que aponta o que mudar no
  projeto. Use erro quando o resultado não serve como está (viga não dimensionada, taxa de armadura elevada) e aviso
  quando serve mas pede atenção (escada fora do conforto).

## Formato (`estructo/avisos.py`, sem Qt)

```python
from estructo import avisos as av

av.Aviso(
    codigo="VIG-01",          # estável, prefixo da frente (VIG-, PIL-, LAJ-, BLO-, ESC-, MUR-, ANA-, ENC-; C- é da consistência)
    gravidade=av.ERRO,        # av.ERRO_GRAVE, av.ERRO ou av.AVISO
    mensagem="V12 (Tipo): armadura de flexão acima da taxa máxima (4 % de Ac).",   # frase pronta para o usuário
    elemento_id=viga.id,      # o link: clicar na Central seleciona o elemento e leva a ele; None = aviso do edifício
    origem=av.VIGAS,          # a frente ou etapa: "consistência", "análise", "lajes", "vigas", "pilares", "fundações",
                              # "escadas", "muros" (ou o nome da frente nova)
    pavimento_id=pav.id,      # opcional: planta do marcador
    ponto=(x, y),             # opcional: ponto do marcador na planta (m)
)
```

- A mensagem já sai pronta, em português, com vírgula decimal e o nome do elemento. Ela cita o item da norma quando
  houver, sem reproduzir o texto da norma.
- `Aviso.chave` (origem:código:elemento:planta) é a identidade estável, usada para lembrar o que o usuário já marcou
  como ciente.
- `para_dicionario` e `de_dicionario` gravam a Central no registro do processamento.

## Como cada frente entrega

```python
central.registrar(av.VIGAS, lista_de_avisos)   # troca a lista anterior dessa origem (reprocessar não acumula)
```

- Cada frente expõe uma função pura `avisos_de_<frente>(projeto, edificio, resultados) -> list[Aviso]`, sem Qt e com
  teste de oráculo. Exemplos prontos: `avisos_de_consistencia(edificio)`, que converte as regras C-01 a C-11 em erro
  grave ou aviso, e `avisos_das_escadas(projeto, edificio)`, que gera o ESC-01 de conforto pelos critérios.
  `modelo.enchimentos.avisos_de_enchimentos(projeto, edificio, resultados)` gera os ENC-01 a ENC-05 (faixa maciça
  das aberturas, peça fora da laje, sobreposta, corte abaixo do mínimo, laje com fôrma sem enchimentos).
  `pilares.avisos.avisos_de_pilares(projeto, edificio, resultados)` gera os PIL-01 a PIL-04, PIL-06 e PIL-09, com
  `resultados` = {(id do pilar, lance): ResultadoPilar ou a exceção do dimensionamento}, com o lance = id da planta, ou
  "planta#n" no pavimento tipo; quem produz é `pilares.dimensionamento.processar_pilares(projeto, edificio, snap,
  resultados, combinações)` (U.10b2j).
- `bloqueia_processamento(avisos)` ou `Central.bloqueia_processamento()` diz se há erro grave. O Processar consulta
  isso antes de rodar o global.
- Classifiquem os erros de cada frente em erro grave, erro ou aviso. Só a consistência do modelo é erro grave. Um erro
  que só aparece com o resultado (dimensionamento, flecha, estabilidade) é erro ou aviso.

## Como o Processar monta a Central (P.13c)

`avisos.montar_central(projeto, edificio, resultados=None, central=None)` refaz a Central do edifício:

- As frentes do modelo entram sempre: consistência (`avisos_de_consistencia`), conforto das escadas
  (`avisos_das_escadas`), enchimentos (`estructo.modelo.enchimentos.avisos_de_enchimentos`) e a conferência dos
  detalhes (`estructo.aplicacoes.conferencia_armadura.avisos_de_detalhes`, origem `av.DETALHES`): um erro ARM-01 por
  posição de detalhe com a armadura adotada abaixo da calculada (22/11/2026).
- Também do modelo: a armadura importada do TQS contra a tabela de ferros do próprio TQS
  (`estructo.tqs.conferencia.avisos_da_tabela`, origem `av.TQS`): um erro TQS-TAB por posição divergente dos detalhes
  gravados no edifício (T.6b, 28/11/2026).
- Também do modelo: os chumbadores contra a armadura nos detalhes de sapata e de bloco (`estructo.colisao.chumbadores.avisos_da_central`, origem
  `av.DETALHES`): um aviso CHB-01 por detalhe em que eles batem nas barras ou passam do cobrimento embaixo (D-3553).
- Também do modelo: a conferência do projeto pelos checklists de desenho de referência (`estructo.conferencia.
  avisos_da_conferencia`, origem `av.CONFERENCIA`, FR.1, D-1060): um aviso FR-PIL-nn por pilar com alerta (lances e
  seção do detalhe × fôrma, armadura que cresce para cima, arranjo do pilar quadrado, arranque na fundação, cobrimento
  no reservatório) e FR-LAJ-nn por laje (fora das plantas positiva/negativa, positivo numa direção só, negativo
  faltando numa continuidade; barra acima de 12 m sem elemento) e FR-CON-nn (detalhe sem elemento na fôrma, elemento
  sem detalhe, relação de ferros divergente, carimbo incompleto). Só aviso; a tabela completa, com OK e NÃO VERIFICÁVEL, sai no anexo do memorial (05/12/2026).
- Também do modelo: a conferência do modelo de aço (`estructo.aco.conferencia_modelo.avisos_da_central`, origem
  `av.CONFERENCIA_DO_ACO`, AS.1b): um aviso ACO-10 com a contagem dos casos que ninguém ignorou, sem os encontros por ligar.
- Também do modelo: os cabos das lajes protendidas contra a passiva gravada do pavimento
  (`estructo.lajes.colisao_passiva.avisos_de_colisao`, origem `av.LAJES_PROTENDIDAS`, LP.8b, D-1270): um erro LP-COL-01
  por cabo × posição passiva que se chocam (positivo, negativo, barra sobre o pilar ou punção), na laje e no ponto do
  pior choque, com a correção proposta (abaixar, levantar, passar do outro lado ou desviar em planta). Só nos
  pavimentos com cabos gerados e plantas de armação gravadas (07/12/2026).
- As frentes de cálculo entram com `resultados[origem]`, cada uma no seu formato:

| Origem | Função | `resultados[origem]` |
| --- | --- | --- |
| `av.VIGAS` | `estructo.vigas.central.avisos_de_vigas` | lista de `ResultadoVigaEdificio` |
| `av.PILARES` | `estructo.pilares.avisos.avisos_de_pilares` | {(id do pilar, lance): `ResultadoPilar` ou a exceção}, de `pilares.dimensionamento.processar_pilares` |
| `av.FUNDACOES` | `estructo.fundacoes.blocos.central.avisos_de_blocos` | {id do bloco: `ResultadoBloco`} |
| `av.SAPATAS` | `estructo.fundacoes.sapatas.central.avisos_de_sapatas` | {id da sapata: `ResultadoSapata`} |
| `av.BROCAS` | `estructo.fundacoes.estacas.broca_carga.avisos_de_brocas` | {id da broca: `VerificacaoBroca`} (`broca_carga.processar`, BR.3, D-1404); BR-01 a BR-05 |
| `av.INCENDIO` | `estructo.incendio.relatorio.avisos_de_incendio` | `incendio.verificacao.ResultadoIncendio` (INC.3); INC-01 (não atende o TRRF, erro) e INC-02 (não verificado, aviso) |
| `av.RECALQUES` | `estructo.fundacoes.interacao.central.avisos_de_recalques` | `ModeloConjunto` (SE.10); REC-01 distorção angular, REC-02 recalque diferencial, REC-03 recalque total, REC-04 fundação fora da bacia, REC-05 radier junto de outras fundações com parte do efeito mútuo fora da conta (sem sondagem que sirva para o solo dele, D-2862) |
| `av.MUROS` | `estructo.fundacoes.muros.central.avisos_de_muros` | {id do muro: `ResultadoMuro`} (`calcular_muros`); MUR-01 a MUR-10. Nenhum processamento o passa ainda (como as sapatas: entra com o G05) |
| `av.ANALISE` | `estructo.analitico.central.avisos_de_analise` | sequência de snapshots, `Diagnostico`, `Bloqueado` ou `Mecanismo`; o processamento global passa só os avisos da grelha e do pórtico contra a segurança (`central.DO_GLOBAL`: carga ou apoio do lançamento que ficou fora da análise) |

- Sem o resultado de uma frente, a lista anterior dela fica, porque é a do último processamento. Exceção: os erros graves da
  análise (ANA-, mecanismo e consistência achada ao montar o modelo analítico) são do processamento anterior. O
  Processar tira só esses graves da origem (os avisos ficam) antes de consultar o bloqueio, e a análise refeita os
  recalcula; senão, um grave já corrigido travaria o Processar para sempre. Uma frente que
  ainda não existe na versão fica de fora.
- A frente nova se inscreve em `avisos.FRENTES_DO_MODELO` ou em `avisos.FRENTES_COM_RESULTADO`.

A Central vai para o registro do processamento do edifício (`RegistroProcessamento.avisos`, salvo com o projeto) por
`avisos.gravar_no_registro` e volta por `avisos.central_do_registro`.

O Processar refaz as frentes do modelo e recusa enquanto houver erro grave. A gravação das listas de cálculo entra com
a execução do global (G05).

Na tela (P.13b), o painel «Central de avisos» fica embaixo e tem um botão no grupo Consistência. Depois de um comando,
a lista fica marcada como desatualizada até ser refeita.
